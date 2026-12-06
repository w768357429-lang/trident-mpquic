# ns-3 MPQUIC external sanity check (TRIDENT)

Scratch-level cross-check of the TRIDENT paper's **baseline failure mode** on an
independent MPQUIC implementation: a request/echo workload with per-request RTT
and deadline-miss accounting, run over the two-path mmWave topology used by the
paper's `mmwave` scenario.

This directory is **not** part of the paper's simulator and its numbers are not
mixed with the paper's results.  It exists so that the §5.1 platform statement
can cite a real external run rather than an assertion.

## Host / stack

- VM: `mj@192.168.21.128`, ns-3.33 in `~/ns-allinone-3.33/ns-3.33`
- Stack: `contrib/quic` (the same MPQUIC module used by
  `nie2024ns3mpquic`)
- Build: `./waf build` (debug, asserts enabled)
- Scenario: two P2P links between two nodes
  - path 0: Wi-Fi 20 Mb/s, 15 ms one-way
  - path 1: mmWave 60 Mb/s, 8 ms one-way
- Application: `scratch/trident_rtt.cc`
  - client sends fixed-size requests on QUIC stream 1 at a fixed interval
  - server echoes each framed request on stream 1
  - client records `recv_time - send_time` per request
  - measures deadline-miss ratio after warm-up (default deadline 100 ms)
- Offered load for the reported matrix: 1200 B every 2 ms (4.8 Mb/s request
  payload plus 4.8 Mb/s echo), warm-up 4 s, measurement to `simTime - 1 s`.

## Why the module needed patches

The upstream module is not usable out of the box for this measurement.  Three
defects were found and fixed locally; each patch is small and documented here so
the run is reproducible.

1. **Frame echo stream** (`trident_rtt.cc`, local app): the stock echo server
   calls `SendTo(packet, 0, from)`, which falls back to `StreamSize` (0 on the
   server) and puts the echo on the handshake stream; the client application
   never receives it.  The scratch app echoes explicitly on bidirectional
   stream 1.  Verified by tracing `QuicL5Protocol`: server received 300 B
   `STREAM010`, client callback never fired until the explicit stream was used.

2. **RTT EWMA integer truncation** (`mp-quic-congestion-ops.cc:174-175`):
   `3 / 4`, `1 / 4`, `7 / 8`, `1 / 8` are integer expressions and evaluate to
   zero, so after the first sample every subsequent ACK reset `m_smoothedRtt`
   to zero.  Patched to floating point (`0.75/0.25/0.875/0.125`).  This
   affects every scheduler that reads SRTT.

3. **`m_minRtt` never leaves zero** (`quic-socket-base.cc`,
   `QuicSocketState` constructor): initialised to `Seconds(0)` while
   `UpdateRtt()` uses `std::min`, so the per-path minimum stayed zero forever.
   Patched to `Time::Max()`.  Without this, BLEST's blocking test is
   `srtt - 0 > 0.5 * 0`, i.e. every path is blocked and the "fallback" reduces
   BLEST to a fixed-path scheduler.

Additionally, the BLEST/ECF implementations added in the previous session were
given a cold-start probe (an unused path has SRTT 0 and was skipped forever)
and an SRTT fallback to the latest RTT sample.  These are baseline
compatibility fixes, not the paper's method.

## Known limits

- **ECF aborts under load + collapse.**  At 1200 B/1 ms (9.6 Mb/s) with
  collapses, `quic-subheader.cc:563` asserts
  `m_frameType >= PADDING and m_frameType <= PATH_ABANDON` at t≈8.8 s; the
  same stack is stable without collapse.  The reported matrix therefore uses
  4.8 Mb/s, and ECF numbers must not be read as a faithful ECF evaluation.
- The workload is request/echo, **not** the paper's two-class 30 Mb/s
  request+object load.  Absolute miss ratios are not comparable to the paper's
  simulator; only the direction of the effect is used.
- No duplication/redundancy is implemented here, so TRIDENT itself cannot be
  run on this stack.  The cross-check speaks to the baseline blind-window
  failure, not to TRIDENT's gain.

## Files

| file | role |
|---|---|
| `trident_rtt.cc` | scratch scenario + request/echo applications |
| `mp-quic-scheduler.cc` | patched scheduler (BLEST/ECF/RISK, cold-start probe) |
| `mp-quic-congestion-ops.cc` | patched RTT EWMA |
| `quic-socket-base.cc` | patched `m_minRtt` initialisation |
| `BULK_PLAN.md` | Tier 1–3 method for upgrading this check to baseline-ordering / duplication validation |
| `../../_vm_rtt.py` | driver: upload, build, run matrix, write JSON |

## Run

```bash
python _vm_rtt.py matrix --tag main48 --scheds 0,1,3,4 --seeds 1,2,3 \
    --collapse-modes 0,1 --simTime 16 --interval 2 --pkt 1200 --deadline 100
```

Raw output: `experiments/ns3_rtt_main48.json` (one row per run, parsed from the
`RESULT` line).
