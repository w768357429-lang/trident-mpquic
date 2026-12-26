#!/usr/bin/env bash
# Runs the whole real-stack experiment as root on the guest.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
DUR=${1:-30}
LOGDIR="$(pwd)"
echo "[drive] uid=$(id -u) cwd=$(pwd)"

pkill -f run_realstack.py 2>/dev/null || true
bash setup_netns.sh clean >/dev/null 2>&1 || true
bash setup_netns.sh up || exit 1

# server must outlive the three client runs
ip netns exec srv python3 run_realstack.py --role server --duration $((3 * DUR + 90)) \
  > "$LOGDIR/srv.log" 2>&1 &
SRV=$!
sleep 2
echo "[drive] server pid=$SRV"

# collapse: path 0 drops everything for 200 ms every 2 s (capacity collapse)
( while true; do
    ip netns exec srv tc qdisc change dev s0 root netem loss 100% delay 4ms
    sleep 0.2
    ip netns exec srv tc qdisc change dev s0 root netem loss 0% rate 60mbit delay 4ms
    sleep 1.8
  done ) > "$LOGDIR/collapse.log" 2>&1 &
LOOP=$!
sleep 1
echo "[drive] collapse loop pid=$LOOP"

for pol in single copy gated; do
  ip netns exec cli python3 run_realstack.py --role client --policy "$pol" --duration "$DUR" 2>&1 \
    | tee -a "$LOGDIR/client.log"
  sleep 2
done

kill $LOOP 2>/dev/null || true
kill $SRV 2>/dev/null || true
bash setup_netns.sh clean >/dev/null 2>&1 || true
echo "[drive] done"
