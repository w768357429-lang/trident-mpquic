# ns-3 排序级外部验证方案（第 5 项）

目标：把当前“现象级 consistency check”升级为**基线排序级**外部验证；不把
ns-3 结果冒充 TRIDENT 增益验证。分三层，按成本/可辩护性递增。

## Execution log（2026-12-04，Tier 1 smoke）

已在 `trident_rtt.cc` 实现单连接双 stream 方案：request 走 stream 1，bulk 走
stream 2；服务端按 magic 解析，只回显 request、drain bulk。为排除“丢包触发”
假设，拓扑临时使用 10000p 深队列做隔离；深队列没有消除断言，说明不是队列
丢包单独触发（也意味着这些数字不是论文的 1.5-BDP 队列配置）。运行结果：

| 条件 | 结果 |
|---|---|
| clean, 8 / 10 / 15 / 20 Mb/s | 稳定；20 Mb/s sink goodput 19.997，两路径都承载 |
| clean, 22 / 24 / 25 Mb/s | `quic-subheader.cc:563` 断言（t≈1.05 s） |
| collapse, 5 Mb/s | 稳定：request miss 3.91%，p99 146.8 ms，unresolved 0 |
| collapse, 8 Mb/s | 稳定：request miss 4.98%，p99 198.1 ms，unresolved 0 |
| collapse, 9 Mb/s | 不稳定：71/281 requests unresolved，bulk goodput 6.59 |
| collapse, 20 Mb/s | 断言（t≈3.28 s） |

8 Mb/s 三调度器 pilot（seed 1000，`experiments/ns3_bulk_pilot.json`）：

| scheduler | clean miss / p99 | collapse miss / p99 | collapse unresolved | bulk goodput |
|---|---|---|---|---|
| RR | 0 / 30.8 ms | **4.98% / 198 ms** | 0 | 8.00 |
| minRTT | 0 / 23.4 ms | 32.74% / 137 ms | **86/281** | 5.53 |
| BLEST | 0 / 23.4 ms | 32.74% / 137 ms | **86/281** | 5.53 |

结论：**Tier 1 的 30 Mb/s 两分类负载在该模块上不可行**；8 Mb/s 又是低负载
regime，RR 因摊到两条路径反而优于 minRTT/BLEST，与论文的饱和 mmWave 排序
相反，不能用来验证排序。按本方案的红线，Tier 1 停在平台限制，不把 pilot
写成验证。

### A-smoke 结果（2026-12-04 23:5x，`ns3_bulk_a_smoke.json`）

按 0.267× 缩放（Wi-Fi 5.334 Mb/s / mmWave 16.002 Mb/s），8 Mb/s 负载 =
37.5% 负载率，seed 1000，collapse=1：

| scheduler | 结果 |
|---|---|
| RR | **不稳定**：88/281 requests unresolved，bulk 5.53/8，miss 34.52% |
| minRTT | `quic-subheader.cc:563` 断言，t≈10.08 s |
| BLEST | 同 minRTT，t≈10.08 s |

把队列从 100p 加深到 10000p，RR 的结果**逐位相同**，说明不是链路队列丢包，
而是模块在高负载/塌陷下的流控/重排路径。**A 不能绕过该缺陷，A 作为 gate
失败。**

## B 诊断结果（2026-12-05，部分修复未达标）

### 已修：assert 根因

`QuicStreamBase::SendDataFrame` 在发送失败时先 `RemoveHeader(sub)`，再调用
`QuicStreamTxBuffer::Rejected(frame)`；`Rejected()` 又对**已去掉 subheader 的
payload** 做 `PeekHeader`，把 payload 首字节（如 `BLK1` 的 0x42）当 frame type，
触发 `quic-subheader.cc:563`。

修复：`Rejected()` 不再 PeekHeader，只回插 payload、更新计数。
回归：**clean 22 / 25 / 30 Mb/s 全部稳定**，30 Mb/s sink goodput = 30.003，
两路径均承载。

### 未修：collapse 后永久停流

第一次塌陷（t≈3.28 s）后：

- socket `inflight ≈ cwnd`（1.36 MB），tx buffer 130 KB 永久满；
- TLP 只发探针，旧包仍留在 sent list，`inflight` 不下降；RTO 的
  `MarkAllAsLost/Retransmission` 只释放 socket 层，stream 层 `m_sentSize`
  仍不归零，`QuicStreamBase::SendPendingData` 的 `AvailableWindow()==0` 不再发；
- 20/30 Mb/s + collapse：`RESULT rx=0`、`BULK_RX=0`，进程不崩但完全停流；
- 尝试 TLP 时 `MarkAllAsLost` 也无恢复；说明需要重写 stream/socket 两层的
  lost/ACK 协调，不是单点补丁。

### B 后续：ACK/lost 协同桥接（2026-12-05）

按用户要求重写 stream tx buffer 与 socket tx buffer 的协同，已实现：

1. `QuicSocketBase::OnReceivedAckFrame` 把 `ackedPackets` 中的 STREAM frame
   解析出 `(streamId, offset, length)`，经 `QuicL5Protocol::OnStreamAcked`
   通知 `QuicStreamBase::OnAcked`；
2. `QuicStreamTxBuffer::OnAcked` 标记对应 stream offset 为 sacked，并从
   sent-list 头部连续释放、扣减 `m_sentSize`，使 `StreamWindow()` 重新打开；
3. stream/socket 的 `SendPendingData` 在窗口为 0 时 1 ms 自唤醒，避免
   ACK/loss 后无人再触发发送；
4. `QuicSocketTxBuffer::MarkAllAsLost` + `Retransmission` 在 RTO/TLP 释放
   socket in-flight。

结果：

| 场景 | 结果 |
|---|---|
| clean 30 Mb/s | 稳定，sink goodput 30.003、两路径承载 |
| collapse 20 Mb/s | **仍失败**：`rx=0`、281/281 unresolved；link 有 7.7k/10k packets，但 server 应用层收不到数据 |

说明 ACK 桥接是必要但不充分的：发送窗口已能重开，剩余卡点在**接收端
gap fill / retransmission 正确性**（丢失帧没有被正确补齐，后续有序数据被
stream rx buffer 挡住）。继续修需要重写 stream 接收状态机，超出本轮
lost/ACK 协同范围。

### B 后续 2：RTO 退避 / alarm 取消（2026-12-05）

又修了两处：

- `alarmDuration * (2 ^ rtoCount)` 的 `^` 是按位异或，`2^2=0` → 零时长
  RTO 无限自触发；改为 `1u << min(rtoCount,6)` 指数退避；
- `SetReTxTimeout()` 覆盖 `m_lossDetectionAlarm` 前不取消旧 event，导致同一
  时刻 RTO storm；改为先 `Cancel()` 再 schedule。

结果：collapse 20 Mb/s 的 link 层从 275/1190 packets 恢复到 **10k/14k**
packets，但 server 的 `QuicStreamBase::Recv` 在 t>3.2 后 **一个 STREAM 帧
都没有**（只有控制/ACK）。说明发送端 collapse 后不再产生 STREAM 数据帧，
接收端 gap fill 还没轮到。

### 阶段 1 诊断（2026-12-05）

collapse 后发送端日志：

```
[SPD] sent=0 app=1.6MB p0 cwnd=1.22MB infl=1.22MB avail=856
[SPD] sent=0 app=2.1MB p0 cwnd=1.22MB infl=1.22MB avail=856
[RETX] path=0 toRetx=1224435 schedApp=1355341 sentSize=4294863696
[RETX] path=1 toRetx=1544794 schedApp=1947016 sentSize=4294899214
```

结论：RTO 的 `MarkAllAsLost + Retransmission` 把该 path 上全部 outstanding
帧（1.2–1.5 MB）一次性重排，重新占满 cwnd；可用窗口只剩 856/1325 B，
小于 1200 B 帧，sender 永远发不出 STREAM。`sentSize` 已 uint32 溢出到
`4.29e9`，说明全量重排的记账也不成立。

**阶段 2 方向**：把 RTO 改成有界 probe（每次只重传 1–2 帧，而不是全量），
正确释放/重建 in-flight；恢复后再由正常 ACK/loss 检测补齐剩余帧。

### 阶段 2 进展（2026-12-05）

已实现：

- `RetransmissionOne()`：RTO/TLP 每次只重排 1 个 lost 帧，不再全量；
- `BytesInFlight()` 不计 `m_lost` 帧；
- `SendPendingData` 若选中 path 的可用窗口不足一个 segment，自动换到窗口足够的 path。

结果：collapse 后 cwnd/inflight 从 1.2 MB 降到 **~2920/1487 B**，
`avail≈1433/1446 B`（已大于 1200 B 帧），但 `SPD sent=0` 仍然存在；
link 只剩 246/362 packets。说明窗口已不是唯一卡点，下一层在
`SendPendingData` 的发送循环 / `NextSequence` / pacing。

**下一步**：在 `SendPendingData` 循环内打印 `NextSequence` 返回包大小、
`nPacketsSent`、pacing 状态，定位为什么 avail 足够却不发。

### 阶段 2 深挖（2026-12-05）

继续诊断后确认：`pacing=0`、`pdelay=-1`，不是 pacing；`NextSequence` 也不是空包。
真正卡点是 **in-flight 字节口径不一致**：

```
[SPD] cwnd=3301 infl=6283 avail=0
[SPD] cwnd=2920 infl=5884 avail=0
```

`BytesInFlight()` 累加的是 sent-list 中 **含 QuicSubheader 的帧大小**，而
`OnPacketSent`/`cwnd` 按 payload 记账；RTO 重传后差值达 1–3 KB，导致
`AvailableWindow()` 恒为 0 或只剩 531 B，Silly-Window 检查再把它挡住。
已试：partial frame、probe floor、lost 不计 in-flight，均只能改变数值，
不能恢复 STREAM 交付。

**结论**：需要统一 `BytesInFlight` / `OnPacketSent` / `OnPacketAcked` 的字节口径
（payload vs frame），这是发送侧记账重写；继续属于 Tier 3。

### 阶段 2 最终判定（2026-12-05）

已保留 clean 可用的修复：

- `Rejected()` 不再对 payload `PeekHeader`；
- ACK → stream tx buffer 的 `OnAcked` 桥；
- RTO 指数退避与重复 alarm 取消；
- clean 30 Mb/s：`unresolved=0`、sink goodput **30.003 Mb/s**。

collapse 仍失败：

- 20 Mb/s + collapse：`rx=0`、**281/281 unresolved**；
- link 有 3.1k/3.2k packets，但 server 无 STREAM 交付；
- 发送侧在 RTO 后仍卡在 in-flight/窗口/字节口径；
- 需要重写 `QuicSocketTxBuffer` 的 sent-list 记账与 `SendPendingData` 恢复路径。

**B 验收失败**：30 Mb/s clean ✅，collapse ❌。
该模块已出现 6+ 个级联缺陷；继续修属于完整协议栈重写，不建议在 Q2 投稿周期内做。

### B 独立重写尝试（2026-12-05，以 clean 快照为基线）

快照：`/home/mj/quic_before_sendrewrite.tar.gz`（165 KB）。

重写内容：

- `QuicSocketTxBuffer` 增加显式 `std::vector<uint32_t> m_inFlight`；
- `GetNewSegment` / `NextStream0Sequence` 发送时 +payload；
- `CleanSentList` / `Retransmission` / `RetransmissionOne` / `ClearSentList`
  按同一口径 −payload；
- `BytesInFlight()` 直接返回 `m_inFlight[pathId]`，不再从 sent-list 重算
  （彻底移除 header/payload 混算）。

结果：

| 场景 | 结果 |
|---|---|
| clean 30 Mb/s | ✅ 29.9968 Mb/s、0 miss、unresolved=0 |
| collapse 20 Mb/s | ❌ `rx=0`、281/281 unresolved |

还试过 200 ms 自愈 watchdog（ResetInFlight + 1 probe），clean 被误触发打坏，
已回退。说明即使显式 in-flight 正确，collapse 后的 scheduler/发送引擎仍无法
恢复 STREAM 交付；继续需要替换整个发送层，而不是修 `BytesInFlight`。

**最终 B 判定**：clean 可修，collapse 不可在补丁层面完成。建议停在 C。

### B-full 完成：塌陷后恢复交付（2026-12-05，验收通过）

B-full 用 `QUIC_DIAG` 逐包日志把"塌陷后停流"拆成两个互相独立的缺陷，均已在
tar 快照基线上修复（补丁见 `B_FULL_PATCH.diff`，工作副本 `vm_quic/`）：

1. **发送端 alarm 链断掉**。塌陷瞬间未释放的 in-flight 占满两条路径的窗口
   （`[SPD] sent=0 infl≈cwnd avail=0`），`SendPendingData` 发不出包；由于
   `SetReTxTimeout` 只在 `SendDataPacket` 里调用，"没发包"就不会再排 loss
   detection alarm；而 `ReTxTimeout` 的 else-if 链没有接住
   "TLP 预算耗尽但 alarmType 仍为 2" 的情况（`tlpCount >= kMaxTLPs` 直接落空），
   于是 alarm 触发一次后消失，发送引擎永久静默。另有 `DoRetransmit` 把整个
   丢包集合当成一个 `toRetx` 字节的巨包发出，一发送就把窗口重新填满。
2. **接收端自我 abort**。gap 之后的乱序数据把 128 KB stream rx buffer 填满时，
   `QuicStreamBase::Recv` 直接 `SignalAbortConnection(NO_ERROR)`，整条连接被
   自己拆掉：`[DISOK]`（接收端帧解析）在 t≈2.17 s 后归零，client 再也收不到
   ACK，路由层仍有包但应用层 0 交付。

修复（4 文件 + 场景配置）：

- `ReTxTimeout` RTO 分支 = 塌窗口（`OnRetransmissionTimeout`，cwnd = 2·MSS）
  + `MarkAllAsLost` + `Retransmission` 回队列 + `CleanSentList` +
  `SendPendingData`；TLP 预算耗尽升级为 RTO；
- `SendPendingData`：`nPacketsSent==0` 且仍有待发数据时重排 alarm；
- `DoRetransmit`：每次只重发 1 个 segment，其余交由 cwnd 驱动；
- `OnReceivedAckFrame`：新 ACK 清零 rtoCount/tlpCount；
- `MarkAllAsLost` 跳过已 sacked 帧；`CleanSentList` 提为 public；
- `QuicStreamBase::Recv`：rx buffer 满只丢帧、不 abort；
- `trident_rtt.cc`：stream/socket 收发缓冲 4 MB（128 KB 装不下 0.45 s 塌陷）。

结果（seed 1000，mmWave 20 Mb/s/15 ms + 60 Mb/s/8 ms，100p 队列，request 40 s⁻¹）：

| 场景 | rx / unresolved | miss | p99 | sink goodput |
|---|---|---|---|---|
| clean 30 Mb/s | 121 / 0 | 0 % | 30.8 ms | 29.9968 Mb/s |
| collapse 20 Mb/s | 281 / 0 | 6.76 % | 235 ms | 20.0009 Mb/s |
| collapse 30 Mb/s | 281 / 0 | 7.47 % | 244 ms | 30.00 Mb/s |

clean 结果与修复前逐位一致（29.9968 Mb/s、0 miss），说明补丁只改变丢失恢复
路径。多 scheduler × 多 seed 矩阵写入 `experiments/ns3_b_full_matrix.jsonl`。

### Tier 1 结果（2026-12-05，30 Mb/s 两分类负载：**排序未成立**）

24 个 run（4 scheduler × 3 seeds × collapse 0/1），mmWave 拓扑，全部
`unresolved=0`、sink goodput 30 Mb/s：

| scheduler | clean miss | collapse miss（seed 1000 / 1001 / 1002） | collapse p99 |
|---|---|---|---|
| RR | 0 / 0 / 0 | 7.47 / 8.90 / 4.63 % | 244 / 369 / 209 ms |
| minRTT | 0 / 0 / 0 | 6.76 / 10.68 / 4.27 % | 209 / 346 / 188 ms |
| BLEST | 0 / 0 / 0 | 6.76 / 10.68 / 4.27 % | 209 / 346 / 188 ms |
| ECF | 0 / 0 / 0 | 8.19 / 7.83 / 4.27 % | 213 / 241 / 194 ms |

配对差在 seed 间反号：seed 1000 minRTT 最低、seed 1001 ECF 最低、seed 1002
minRTT/BLEST 最低 → 不满足"≥4/5 seeds 同号"的验收线，**不构成基线排序复现**。
按本方案红线，§5.1 保持 "consistency check, not external validation"，不把这次
结果写成排序验证（也无需把"没分开"写进正文，避免自削）。

两点记录：

- BLEST 与 minRTT 的 miss/p99 逐位相同：该拓扑下没有路径进入 BLEST 的
  blocked 集合，选择结果与 minRTT 一致，BLEST 不能算独立证据。
- asym 场景（24 Mb/s/20 ms + 6 Mb/s/80 ms）在该栈上不成立：30 Mb/s 两分类
  负载下 ECF 的 RTT 均值 ≈2 s、miss 100 %、sink 0；RR 更早崩溃。该栈不能承载
  asym 的 100 % 负载 regime，asym 不作为验证。

### 外部验证尝试 A（症状曲线，2026-12-05 15:3x）— **同形，可用作正向佐证**

设计：两端同一拓扑（Wi-Fi 20 Mb/s/15 ms + mmWave 60 Mb/s/8 ms）、同一负载
（30 Mb/s bulk + 40 s⁻¹ 请求）、同一塌陷安排（周期 blockage、2 % 速率、间隔
1.5–4.0 s、首次在 2.0–2.3 s），只扫**塌陷时长**：

| 塌陷时长范围 | ns-3 RR miss / p99 | 模拟器 rr miss / p99 |
|---|---|---|
| 0.05–0.10 s | 0.36 % / 66 ms | 0.00 % / 38 ms |
| 0.10–0.20 s | 2.85 % / 132 ms | 0.77 % / 92 ms |
| 0.15–0.30 s | 6.29 % / 197 ms | 3.92 % / 200 ms |

- 两条曲线**单调同形**；p99 在长档几乎重合（197 vs 200 ms），miss 上 ns-3
  系统性高约 2–3×，方向一致；
- 同一扫描下模拟器三调度器的顺序（trident < rr ≈ minrtt）在 ns-3 上不复现
  （见尝试 2），所以这只支持"**症状曲线复现**"，仍不支持排序。

踩坑记录（必须写清楚，否则数据不可比）：

- 第一版把首次塌陷放在 t0=0.9 s，正好压住连接建立/bulk 起流，部分格
  `BULK_RX=0`（负载从 30 Mb/s 掉到 0），已作废；
- 更长的时长档（0.2–0.45、0.3–0.6 s）在该栈上会让 bulk 停流（`sink=0`），
  负载不再可比，因此 A 只保留 sink 恒为 30 Mb/s 的三档。

### 外部验证尝试 B（请求复制，2026-12-05 15:0x）— **无可靠机制信号**

设计：客户端把每个请求发两份（第二份晚 1 ms，让 per-send 调度各自选路），
先到者计完成；30 Mb/s + collapse，4 seeds × {RR, minRTT}：

| scheduler | seed 1000 | 1001 | 1002 | 1003 | 均值差 |
|---|---|---|---|---|---|
| RR | 7.47→5.69 | 8.90→9.25 | 4.63→3.20 | 8.54→7.12 | −1.07 pp（3/4） |
| minRTT（对照） | 6.76→7.83 | 10.68→8.90 | 4.27→3.91 | 8.19→7.83 | −0.36 pp（3/4） |

RR 并不比对照组 minRTT 更受益，符号在 seed 间摇摆。原因：塌陷时 30 Mb/s 全压
到 20 Mb/s 的 WiFi，两条路同时排队，"另一条路还通"这个前提不成立，复制无法
兑现方向性收益。**B 在该负载 regime 不成立**；要验证机制需换到 15 Mb/s（那时
miss 仅 1.4 %，效应小于 seed 噪声），性价比低，停在这里。

### 外部验证尝试 C（按帧选路 + 请求类优先，2026-12-05 15:5x）— **排序仍不复现**

改动（`quic-socket-base.cc` / `quic-socket-tx-scheduler.cc`，已进补丁）：

- `SendPendingData` 改为**每帧选路**（原实现每次调用只选一条路径，整段 burst
  共用，请求继承了 bulk 的路径）；
- 调度器给 stream 1（请求类）优先级 −0.5，让请求排在 bulk 之前（重传 −1 仍最高）。

结果（seed 1000，30 Mb/s + collapse，全部 `unresolved=0`、sink 30 Mb/s）：

| scheduler | miss | p99 |
|---|---|---|
| minRTT | 6.76 % | 209 ms |
| BLEST | 6.76 % | 209 ms（与 minRTT 逐位相同） |
| RR | 7.83 % | 262 ms |
| ECF | 8.19 % | 213 ms |

ECF 的每个数字（miss/p50/p99/PATHS）与改动前**逐位相同**——per-frame 选路在 ECF
下每帧仍选同一条路径，请求类优先也没有改变它的排队；RR 只变了 0.4 pp。排序仍
不成立：论文里应更优的 ECF 反而最差，minRTT/BLEST 与 RR 相差 1 pp 量级，落在
seed 噪声内。

**终止判定**：该栈的排序由"单一 FIFO 发送队列 + 单一瓶颈队列 + 简化 ECF/BLEST
估计器"支配，与论文模拟器的"按请求选路/复制"机制不同构。再往下（按类队列重构）
等于另造一个栈，不再构成"同一栈"的外部验证。排序级验证到此为止，外部证据采用
上面的 A（症状曲线）。

### 排序尝试 2（2026-12-05 12:0x）：分离 bulk 连接 + 降负载，**仍不成立且方向相反**

两个动作：

1. `trident_rtt.cc` 增加 `--bulkConn=1`：bulk 走**独立 QUIC 连接**（请求连接只剩
   0.32% 请求流）。该模块 `SetListener` 只允许一个监听绑定，第二个监听端口无法
   建立；改为同一端口两个连接后，bulk 字节确实上线（MacTx 合计 28.6 MB），但
   服务端应用层仍收不到（`BULK_RX=0`）——该栈的克隆连接没有把第二个连接的数据
   交到应用回调。旧模式 `--bulkConn=0` 保留可用。
2. 降负载到 15 Mb/s（让健康路径能吸收塌陷期间转移的流量），比较 RR / minRTT /
   ECF：

| 场景（15 Mb/s, collapse, seed 1000） | RR | minRTT | ECF |
|---|---|---|---|
| mmWave miss / p99 | **1.42 % / 109 ms** | 6.76 % / 262 ms | 6.76 % / 262 ms |
| asym miss / p99 | **43.1 % / 485 ms** | 52.7 % / 367 ms | 52.7 % / 367 ms |

**方向与论文相反**：论文 sanity check 是 RR 最差（29.5 % vs ECF 15 %）；这里是
RR 最好，且 minRTT 与 ECF **逐位相同**（低负载下 ECF 的预测完成时间退化为
minRTT 选择）。

机制解释：该栈是"单一发送队列 + 每次发送选一条路径 + 单 FIFO 瓶颈队列"。
minRTT/ECF 把 bulk 集中到低 RTT 路径，瓶颈队列因此变长，请求排在 bulk 后面
一起变慢；RR 摊到两条路径，队列反而短。也就是说，这里测到的是**负载集中 vs
摊开**的效应，不是论文里"按请求选路/复制"的效应。BLEST 的 blocked 集合在这些
参数下从不为空判据（与 minRTT 同解），ECF 的完成时间估计在低负载下与 minRTT
同解——三个"调度器"实际只有两种行为。

**结论**：该 ns-3 栈不能复现论文的调度器排序；若把这次结果写进论文，会与本文
自己的 sanity check（RR 最差）**自相矛盾**。§5.1 维持
"consistency check, not external validation"，排序级外部验证到此为止。

### 健壮性收尾（2026-12-05 02:4x）

VM 曾被另一进程还原成 2022 上游模块；已从快照恢复并重建。恢复过程中补一个
越界崩溃：第二条 subflow 晚于 socket 创建时 `m_subflowSentList[pathId]` 越界，
`GetNewSegment` 的 `std::list::insert` 段错误（`risk_exp` 02:12 崩两次，gdb
回溯）。新增 `EnsurePath()` 同时扩容 per-path 三个 vector。修后 `risk_exp`
（Risk/RR）EXIT=0，clean/collapse 三个验收值逐位不变。最终快照
`/home/mj/quic_bfull_20261205b.tar.gz` sha256 `6c6b3d03…`。




### B 结论

原始检查：`experiments/ns3_b_fixcheck.json`（clean30：0 miss / 30.003 Mb/s；
collapse20：100% miss、281/281 unresolved）。

**部分修复，未达到验收（30 Mb/s + collapse、unresolved=0）。** 该栈在
stream/socket 两层丢失恢复上是架构性缺陷。已修：Rejected assert、ACK→stream
桥接、RTO 指数退避、重复 alarm；clean 30 Mb/s 稳定。未修：collapse 后发送端
不再产生 STREAM 数据帧（只有控制/ACK），需要重写发送调度与重传路径，属于
Tier 3 级工作，不建议为 Q2 投稿继续投入。保留 clean 30 Mb/s 的修复作为平台
记录，collapse 不用于论文验证。

### A/B 后的最终选择

- **C（推荐）**：保留 §5.1 的 “consistency check, not external validation”。
- 若将来冲 Q1：重写 `QuicStreamTxBuffer` / `QuicSocketTxBuffer` 的 lost/ACK
  协调，而不是继续在这个模块上打补丁。

## 现状与边界

- 现有 harness：`trident_rtt.cc`，单条 MPQUIC 连接，1200 B request/echo，
  4.8 Mb/s + echo，3 seeds × 有无塌陷。它证明的是“塌陷时 p99 从 31.2 ms
  升到 83–204 ms”，**不是**基线排序，也不是 TRIDENT。
- 现有 ns-3 模块没有跨路径 frame duplication；TRIDENT 的复制机制无法直接
  在该栈上运行。
- ECF 在 9.6 Mb/s + collapse 时触发 `quic-subheader.cc:563` 断言；高负载
  排序实验必须先决定 ECF 是否可用。

## Tier 1（推荐先做，1–2 天）：两分类 30 Mb/s 负载下的基线排序

**验证对象**：RR / minRTT / BLEST（ECF 视稳定性）在 `asym` 与 `mmwave`
两条拓扑上的请求 miss / p99 排序。它对应论文 §5.1 现有的
“round-robin 29.5% vs ECF 15.0%” sanity check，不涉及 TRIDENT。

### 设计

| 项 | 取值 |
|---|---|
| 拓扑 | `mmwave`: Wi-Fi 20 Mb/s/15 ms + mmWave 60 Mb/s/8 ms；`asym`: 24/20 + 6/80 |
| 请求流 | 40 s⁻¹，300 B，deadline 100 ms（论文同口径） |
| 背景流 | 29.7 Mb/s CBR，1200 B 帧，服务端 drain 不回声 |
| 连接 | 请求/echo 一条 QUIC 连接；背景 bulk **另一条** QUIC 连接（避免单流 HOL 与 echo 双倍负载） |
| 种子 | 先 5 个（1000–1004）；稳定后补到 16 |
| 时长 | 3 s warm-up + 32 s measurement |
| 塌陷 | 与论文同分布：2% 速率、0.10–0.45 s、间隔 1.5–4.0 s，seed 生成，所有 scheduler 共享 |
| 对照 | 同 seed 的 collapse=0 / collapse=1 配对；scheduler 只变策略 |

> 两条 QUIC 连接各有自己的 scheduler 实例，但共用同一对瓶颈链路；这能验证
> **链路级排队/基线排序**，不能验证“单连接内 TRIDENT 调度器”的增益。论文中
> 必须按这个边界写。

### 实现步骤（在当前 scratch 上扩展）

1. 新增 `BulkClient`：每 `0.323 ms` 发 1200 B（≈29.7 Mb/s），固定 CBR；
   发送失败（`Send()==0`）时下一 tick 重试同一帧，不推进序号，单独计数。
2. 新增 `BulkSink`：`Bind + Listen + RecvFrom` 循环 drain，只累计字节；不回显。
3. `main` 增加 `bulkPort=10`、`--bulkMbps=29.7`、`--bulk=1`；请求连接与 bulk
   连接分别安装，scheduler 类型相同。
4. 指标输出增加：`bulk_tx_bytes`、`bulk_rx_bytes`、`bulk_goodput_mbps`、
   `wifi_bytes`、`mmw_bytes`（已有 MacTx 计数），以及请求 miss/p50/p95/p99。
5. 首轮先跑 `collapse=0, sched=0, seed=1000`，确认：
   - bulk goodput ≥ 25 Mb/s（链路确实被打满，而不是 flow-control 停流）；
   - 两条链路 MacTx 都非零，且 mmWave 承载主要字节；
   - 请求 RTT 中位数明显高于空载（排队可见）。
   若 bulk goodput < 10 Mb/s，先修流控/窗口，不进入矩阵。

### 验收标准

- **饱和性**：clean run 的 aggregate goodput ≥ 0.85 × min(30 Mb/s, 链路容量)；
- **塌陷可见**：collapse run 的请求 p99 显著高于 clean，且 bulk goodput 下降；
- **排序稳定**：同一 (scenario, seed) 配对差在 ≥4/5 seeds 同号；
- **可复现**：env/seed/参数/JSON 落盘，`meta` 含 warmup、offered load、
  collapse schedule hash；
- **文献口径**：只有在 ≥4/5 seeds 同号时才写“ordering reproduced”；否则只写
  “not reproduced / module-limited”。

### 预期与风险

- 若 `minRTT/BLEST` 的 request miss 低于 `RR`，且差距跨 seed 稳定：§5.1 可
  从“symptom”升级为“baseline ordering reproduced”（仍不写 TRIDENT 增益）。
- 若 ECF 在高负载 + collapse 下崩溃：把 ECF 从 ns-3 矩阵移除，正文明确写
  “ECF 在该栈高负载塌陷下不可用”，不要用低负载 ECF 数字硬凑。
- 若 bulk 仍被 flow-control 卡住：说明该模块不能承载两分类 30 Mb/s 负载，
  第 5 项应停在“平台限制”，不要继续堆实验。

## Tier 2（3–5 天）：复制机制的方向性验证（非 TRIDENT 全量）

**验证对象**：在 ns-3 里比较“立即复制请求”与“不复制”的 request miss 方向，
不声称复现 TRIDENT 的全部调度逻辑。

做法：
- 给 `QuicSocketBase::Send` 增加一个 per-call `forcePathId`（或
  `ForcePath` tag），让同一请求帧的两个副本显式落到不同 subflow；
- 接收端按应用层 `seq` 去重，先到者计完成；
- 策略 A：不复制；策略 B：每个请求复制一次到“最佳 + 次佳”路径；
- 跑 RR/minRTT 两种底层选路 × 5 seeds × collapse on/off。
- 成功标准：B 的 request miss 在 ≥4/5 seeds 低于 A，且额外字节 <1%。
- 这仍不是 MPQUIC 协议级 frame duplication（包号空间/去重位置不同），
  论文只能写“mechanism direction”，不能写“protocol implementation validated”。

## Tier 3（2 周+，冲 Q1 才做）：协议级跨路径 frame duplication

- 在 `QuicSocketBase` 内克隆 request-class stream frame，落到两个 subflow，
  各自独立 packet number / cwnd；
- 接收端在 stream 层之前按 (streamId, offset) 去重；
- 需要改 `quic-socket-tx-buffer`、`quic-stream-base`、`quic-socket-base`，
  并重跑全套回归；
- 只在目标是 ToN/INFOCOM 时值得做；Q2 不建议。

## 建议的最小落地顺序

1. Tier 1 单 seed smoke（半天）→ 判断模块是否能承载 30 Mb/s 两分类负载；
2. Tier 1 5 seeds × 3 baselines × 2 modes（约 1–2 h 计算）；
3. 只在 Tier 1 排序稳定时，再决定是否投入 Tier 2；
4. Tier 3 不作为本轮范围。

## 论文写法（按结果分支）

- Tier 1 成功：§5.1 升级为 “baseline ordering reproduced on an independent
  stack (RR vs minRTT/BLEST), still not a TRIDENT validation”；保留
  “local patches / ECF unavailable”脚注。
- Tier 1 失败：保持当前 “consistency check, not external validation” 的写法，
  不把失败包装成验证。
- Tier 2 成功：可加一句 “app-level duplication shows the same direction”，
  但仍不写协议级实现已验证。
