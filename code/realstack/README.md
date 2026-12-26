# Kernel-stack UDP echo harness

This directory contains a **UDP request/response (echo) harness** on the Linux
kernel stack. It tests the blind-window copy effect with two network namespaces,
two veth paths, and `tc netem` impairment; it does not use QUIC or congestion
control. It is separate from the picoquic timing harness in `code/picoquic/`
and from the picoquic timing result files in `data/raw/realstack/`; the
archived output of this UDP echo harness is `data/processed/realstack.json`.

## Topology

`setup_netns.sh` creates two network namespaces, `cli` and `srv`, connected by
two veth pairs:

- path 0 (`v0`/`s0`, 10.10.0.0/24): 4 ms one-way delay, 60 Mbit/s
  (RTT around 8 ms)
- path 1 (`v1`/`s1`, 10.20.0.0/24): 20 ms one-way delay, 30 Mbit/s
  (RTT around 40 ms)

`drive.sh` impairs path 0 by setting 100% packet loss for 200 ms every 2 s,
then restoring the baseline rate and delay. The client sends 64-byte UDP
requests at 100 requests/s with a 100 ms deadline; the server echoes each
request on the same path. The three policies use application-level RTT
feedback only:

- `single`: send on the path with the lower smoothed RTT (ECF-like);
- `copy`: send on both paths unconditionally and take the first reply;
- `gated`: copy only inside a 250 ms alarm window raised after a late reply.

## Files

- `setup_netns.sh`: creates or removes the two namespaces, veth pairs and
  `tc netem` qdiscs (`up`, `collapse-on`, `collapse-off`, `clean`).
- `run_realstack.py`: UDP echo server and client; prints one `RESULT {...}`
  JSON line per client run.
- `drive.sh`: runs the full experiment as root, including the 200 ms loss
  loop, and writes `client.log`, `srv.log` and `collapse.log` in this
  directory.
- `oneblock.sh`: one-command wrapper around `drive.sh`.

## Run

From the repository root on a Linux machine with root access:

```bash
sudo bash code/realstack/drive.sh 30
```

The argument is the duration in seconds for each of the three policy runs.
`oneblock.sh 30` runs the same pipeline. The script prints each `RESULT` line
and removes the namespaces at the end. For manual use, `sudo bash
code/realstack/setup_netns.sh up` creates the topology and `sudo bash
code/realstack/setup_netns.sh clean` removes it.

## Archived result

`data/processed/realstack.json` stores two replicates of 3000 requests per
policy from `drive.sh`:

| Policy | Miss (%) | p50 (ms) | p99 (ms), rep 1 / rep 2 |
|---|---:|---:|---:|
| single | 10.2 | 4.4 | 5.0 / 5.1 |
| copy | 0.0 | 4.5 | 20.7 / 20.8 |
| gated | 5.5 | 4.4 | 20.5 / 20.6 |

The copy eliminates request misses; sending duplicates over the slower path
raises its tail latency relative to `single`. This harness isolates the
mechanism on the kernel stack; its absolute values are not directly
comparable to the simulator or to the picoquic timing check.