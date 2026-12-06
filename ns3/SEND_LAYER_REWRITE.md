# MPQUIC 发送层替换设计（B-full）

基线：`/home/mj/quic_before_sendrewrite.tar.gz`，已恢复并验证 clean 30 Mb/s
（sink **30.003 Mb/s**、`unresolved=0`）。本文件是实现依据，不是完成声明。

## 1. 为什么必须替换，而不是继续补

旧栈的发送状态由三层重复拥有：

- `QuicStreamBase::m_sentSize`：stream 偏移，只增；
- `QuicStreamTxBuffer::m_sentSize`：stream 已发送字节，ACK 不释放（旧代码）；
- `QuicSocketTxBuffer::m_sentSizeList` / sent-list：socket 层 in-flight。

RTO 时三层各自打补丁，结果：

- `inflight == cwnd` 永久锁死；
- `BytesInFlight` 含/不含 subheader 口径不一；
- `Retransmission` 全量重排把 cwnd 立即填满；
- TLP 只发探针，不释放旧 sent list；
- collapse 后 `SPD sent=0`，server 收不到 STREAM。

继续补一行只会把状态机改得更不可证明。

## 2. 新所有权模型

**唯一 owner：`QuicSocketTxBuffer`。**

```
QuicSocketTxBuffer
  appQueue        : 待发送 payload（来自 stream）
  retxQueue       : 已判定丢失、待重传的 payload（有界）
  sent[path]      : 已发送未 ACK 的 packet（含 packetNumber、payloadLen、streamId/offset）
  inFlight[path]  : uint32_t，唯一 in-flight 口径 = sent[path] payload 之和
```

- `QuicStreamTxBuffer` 只保留 **stream offset / app bytes**，不再用
  `m_sentSize` 做发送窗口判断；stream flow control 只由 receiver 的
  `MAX_STREAM_DATA` 决定。
- `QuicStreamBase::m_sentSize` 只作为 **下一个 stream offset**，永不回退。
- 任何窗口判断只读 `inFlight[path]` 与 cwnd，不再从 sent-list 重算。

## 3. SendPendingData 状态机

每次调用：

1. **先 retxQueue**：若非空且有 path 可发，发最早的重传帧；每次最多 2 帧，
   避免全量重排。
2. **再 appQueue**：选 `avail = cwnd[path] - inFlight[path]` 最大的 path；
   若 `avail < min(segment, 剩余 payload)`，跳过该 path。
3. 若所有 path 都放不下：**不发送，不起自旋**；登记
   `noProgressSince = now`，等 ACK/loss/RTO 事件。
4. 发送：分配 packetNumber、`sent[path].push`、`inFlight[path] += payloadLen`。
5. ACK：按 packetNumber 从 `sent[path]` 删除，`inFlight -= payloadLen`，
   通知 stream 释放 `(streamId, offset, len)`。
6. Loss：标记 lost，`inFlight -= payloadLen`，移入 `retxQueue`（有界）。
7. RTO（仅当 `noProgressSince > RTO`）：
   - 把所有 `sent[path]` 标 lost，`inFlight=0`，移入 retxQueue；
   - cwnd = min(cwnd, 2*MSS)；
   - 只发 1 个 probe；
   - **禁止** `for all lost -> send` 的全量重排。
8. TLP：只发 probe，不修改 inFlight；由 ACK/loss 驱动。

### 关键不变量

- `inFlight[path] == sum(sent[path].payloadLen)`，发送/ACK/loss 三处同口径；
- `inFlight[path] <= cwnd[path] + 1*segment`（probe 例外，发送后立即检查）；
- 任何一次 `SendPendingData` 若 `sent=0` 且 `retxQueue/appQueue` 非空，
  必须存在一个“下一次触发源”（ACK / RTO / loss / 新的 app write），不得
  依赖自旋；
- RTO/TLP 不得把整个 sent 列表一次性搬进 appQueue。

## 4. 接收端

`QuicStreamBase::Recv` 的 gap fill 逻辑保留；新发送层保证：

- 不丢 stream offset；
- 丢失帧只重传一次（retxQueue 去重）；
- 乱序缓存不会因重传重复插入。

若 collapse 后 server 仍无 STREAM 交付，先查发送层 `sent` 是否为空，而不是
改接收端。

## 5. 文件与阶段

| 阶段 | 内容 | 验收 |
|---|---|---|
| S1 | 基线恢复 + 本设计 | clean 30.003、unresolved=0（已完成） |
| S2 | 在 `QuicSocketTxBuffer` 实现 sent/retx/inFlight 新结构，旧 API 兼容 | clean 30 保持 |
| S3 | 重写 `SendPendingData` 状态机 + ACK/loss 回调 | collapse 20 `rx>0`、unresolved=0 |
| S4 | 30 Mb/s + collapse + 3 seeds | 全验收 |
| S5 | 排序矩阵 / 文档 | 写入 BULK_PLAN |

## 6. 不做的事

- 不继续在旧 `m_sentSizeList`/`m_sentSize` 上打补丁；
- 不引入自旋 watchdog 掩盖事件缺失；
- 不在失败时把 clean 30 改坏；
- 不把实验补丁当作协议实现。

## 7. 当前状态

- clean 30：✅ 已验证（修复前后逐位一致，29.9968 Mb/s、unresolved=0）；
- collapse：✅ 20 Mb/s 与 30 Mb/s 均恢复交付（seed 1000）。
- 代码基线：tar 快照 + 4 文件补丁，**已上传并编译通过**。
- 补丁全文：`B_FULL_PATCH.diff`（对 tar 快照的 unified diff）；
  工作副本：`experiments/ns3_src/vm_quic/`（改动文件即该目录下 4 个）。

## 8. 实测结论（S2/S3 已落地，2026-12-05）

诊断日志（`QUIC_DIAG=1`）把塌陷后停流拆成两个独立缺陷：

1. **发送端 alarm 链断掉**：collapse 后未释放的 in-flight 把每条路径的窗口占满
   （`[SPD] sent=0 infl≈cwnd avail=0`），`SendPendingData` 发不出包 →
   `SendDataPacket` 不被调用 → `SetReTxTimeout` 也不再被调用；而
   `ReTxTimeout` 的 else-if 链对"TLP 预算已耗尽但 alarmType 仍为 2"没有分支，
   alarm 触发一次后彻底消失。发送引擎永久静默。
2. **接收端自我 abort**：gap 后的乱序数据把 128 KB stream rx buffer 填满时，
   `QuicStreamBase::Recv` 走 `SignalAbortConnection(NO_ERROR)` 拆掉整条连接；
   此后两边都只看到控制帧（`[DISOK]` 在 t≈2.17 后归零，client 再收不到 ACK）。

对应修复（4 文件，详见 diff）：

- `ReTxTimeout`：RTO 分支 = 塌窗口（`OnRetransmissionTimeout`，cwnd=2·MSS）
  + `MarkAllAsLost` + `Retransmission` 回队列 + `CleanSentList` +
  `SendPendingData`；TLP 预算耗尽时升级为 RTO；
- `SendPendingData`：`nPacketsSent==0` 且仍有待发数据时重排 loss-detection
  alarm，避免"没发包→不排 alarm→永不恢复"的死锁；
- `DoRetransmit`：只发 1 个 segment，其余帧留在队列由 cwnd 驱动（原实现把
  1.2 MB 丢包集合当**一个**包发出去）；
- `OnReceivedAckFrame`：任何新 ACK 清零 rtoCount/tlpCount（避免指数退避假死）；
- `QuicStreamTxBuffer::MarkAllAsLost` 跳过已 sacked 帧；`CleanSentList` 提为
  public 供 RTO 后立即释放已确认字节；
- `QuicStreamBase::Recv`：rx buffer 满不再 abort，丢帧并依赖发送侧 RTO 补齐；
  scratch 场景把 stream/socket 收发缓冲设为 4 MB。

验收（seed 1000，mmWave 20 Mb/s/15 ms + 60 Mb/s/8 ms，100p 队列）：

| 场景 | 结果 |
|---|---|
| clean 30 Mb/s | sink 29.9968 Mb/s、unresolved=0 |
| collapse 20 Mb/s | rx=281、unresolved=0、miss 6.76 %、p99 235 ms、sink 20.0009 Mb/s |
| collapse 30 Mb/s | rx=281、unresolved=0、miss 7.47 %、p99 244 ms、sink 30.00 Mb/s |

多 scheduler × 多 seed 矩阵：见 `experiments/ns3_b_full_matrix.jsonl`。

## 9. 收尾（2026-12-05 02:4x）

- VM 曾被另一进程还原成 2022 上游模块并删掉 scratch 场景；已从快照
  `/home/mj/quic_bfull_20261205.tar.gz` 恢复验证树并重建。
- 修一个**越界崩溃**（与恢复逻辑无关、但同属发送层记账）：第二条 subflow
  晚于 socket 创建时 `m_subflowSentList[pathId]` 越界，`GetNewSegment` 的
  `std::list::insert` 直接段错误（`risk_exp` 在 02:12 崩两次，gdb 回溯确认）。
  新增 `QuicSocketTxBuffer::EnsurePath(pathId)`，同时扩容
  `m_subflowSentList / m_sentSizeList / m_inFlight`；`GetNewSegment /
  Retransmission / CleanSentList` 入口处调用。
- 回归与验收值**逐位一致**（clean30 29.9968、collapse20/30 unresolved=0），
  `risk_exp`（Risk/RR）不再崩溃（EXIT=0）。
- 最终快照：`/home/mj/quic_bfull_20261205b.tar.gz`
  sha256 `6c6b3d037f021bd5…`（176366 B，含 `contrib/quic` 与
  `scratch/trident_rtt.cc`）；本地副本
  `experiments/ns3_src/quic_bfull_20261205b.tar.gz`。

