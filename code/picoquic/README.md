# picoquic timing harness

This directory contains the scripts used for the real-stack timing check in
Section 6.8 of the paper. They run picoquic 1.1.54 on the loopback interface
with a userspace UDP relay that inserts a 300 ms stall every 4 s. This is the
picoquic timing check, separate from the kernel-stack UDP echo harness in
`code/realstack/`.

## Files

- `picoquic_timing.patch`: adds `CLOCK_MONOTONIC` timestamps to the
  `Opening stream` and `Stream ended` lines of `picoquicdemo`, and enables
  stream-to-path affinity when `PICO_DUP_PATHS` is set.
- `relay.py`: UDP shaping relay from 127.0.0.3:4443 to 127.0.0.1:4444.
  Environment variables control period, duration, added delay, loss and the
  window log (`PQ_OUT`, default `windows.jsonl`).
- `relay2.py`: plain forwarding relay from 127.0.0.1:4443 to 127.0.0.1:4444.
- `run_arm.py`: runs one arm (`healthy`, `shaped`, `multi`,
  `multi_shaped_primary`) as a sequence of single-request connections.
- `analyze.py`: joins the four arm records (`healthy.jsonl`, `shaped.jsonl`,
  `multi.jsonl`, `multi_shaped_primary.jsonl`) with `windows.jsonl` and writes
  `realsummary.json`.
- `run_realcopy.py`: application-level duplicate arm with one connection on
  the shaped path and one on the healthy path, taking the first reply.

The picoquic timing result files from the runs are in `data/raw/realstack/`.

## Build

The patch applies to picoquic commit
`d99fc5237a649cef9a356fac1cf7db36ed3464c2` (tag `v2026.12.11.d99fc52`).

```
git clone https://github.com/private-octopus/picoquic.git
cd picoquic
git checkout d99fc5237a649cef9a356fac1cf7db36ed3464c2
git apply ../picoquic/picoquic_timing.patch
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
```

Place a certificate and key as `c2.pem` and `k2.pem` in the working
directory, and run the scripts from the picoquic source root so that
`build/picoquicdemo` resolves. The server listens on 127.0.0.1:4444 and maps
`0:/small.bin;` to a 256-byte file.

## Run

Start the server on port 4444, then the shaping relay and the optional plain
relay in two other terminals:

```
python3 relay.py
python3 relay2.py
```

Run the four arms, using the filenames expected by `analyze.py`:

```
python3 run_arm.py healthy 200 0.02 healthy.jsonl
python3 run_arm.py shaped 600 0.02 shaped.jsonl
python3 run_arm.py multi 600 0.02 multi.jsonl
python3 run_arm.py multi_shaped_primary 600 0.02 multi_shaped_primary.jsonl
```

For the application-level duplicate arm:

```
python3 run_realcopy.py --runs 30 --out realcopy_300.json
```

The launch phase in `run_realcopy.py` uses the relay's `t0` value. Pass
`--t0-ms` matching the `t0_ms` printed by `relay.py` at start-up.

Summarize the arm records from the directory containing `windows.jsonl` and
the four `.jsonl` files:

```
python3 analyze.py
```