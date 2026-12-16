# ns-3 MPQUIC external check

This directory contains an independent ns-3 cross-check of the scheduling
behaviour on an MPQUIC stack.

- `B_FULL_PATCH.diff`: patch for ns-3.33 `contrib/quic` (socket, tx buffer,
  stream and tx scheduler changes used by the cross-check).
- `trident_rtt.cc`: request/response driver. It places requests on the
  mmWave two-path topology, enables multipath QUIC, and prints one `RESULT`
  line per run with miss count and RTT quantiles.
- `data/processed/ns3_rtt_mech12.json`: twelve archived runs used in the
  paper, covering round-robin and minRTT schedulers with and without mmWave
  collapses across three seeds.

## Building and running

Apply the patch to a clean ns-3.33 tree and copy the driver into `scratch/`:

```
cd <ns-3.33>
git apply /path/to/ns3/B_FULL_PATCH.diff
cp /path/to/ns3/trident_rtt.cc scratch/
./ns3 build
./ns3 run "scratch/trident-rtt --sched=4 --seed=1 --scen=mmwave --collapse=1"
```

The driver accepts `sched` (0 round-robin, 1 minRTT, 3 BLEST, 4 ECF), `seed`,
`collapse`, `scen`, `bulk`, `dup`, `outageDur` and related parameters.
`python code/05_ns3_check.py` aggregates the archived JSON and prints the
per-scheduler paired difference between collapse and clean runs.