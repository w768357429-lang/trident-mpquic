#!/usr/bin/env bash
# Two-path topology on the real Linux stack: netns + veth + tc netem.
#   path 0  v0/s0  10.10.0.1 <-> 10.10.0.2   RTT ~8 ms   60 Mbit/s
#   path 1  v1/s1  10.20.0.1 <-> 10.20.0.2   RTT ~40 ms  30 Mbit/s
# usage: sudo bash setup_netns.sh {up|collapse-on|collapse-off|clean}
set -euo pipefail

CLI=cli
SRV=srv
WIFI=60mbit
WIFI_LOW=1.2mbit
LTE=30mbit
D0=4ms
D1=20ms

case "${1:-up}" in
  up)
    ip netns del $CLI 2>/dev/null || true
    ip netns del $SRV 2>/dev/null || true
    ip netns add $CLI
    ip netns add $SRV
    ip -n $CLI link set lo up
    ip -n $SRV link set lo up

    for i in 0 1; do
      ip link add v$i type veth peer name s$i
      ip link set v$i netns $CLI
      ip link set s$i netns $SRV
      ip -n $CLI link set v$i up
      ip -n $SRV link set s$i up
    done

    ip -n $CLI addr add 10.10.0.1/24 dev v0
    ip -n $SRV addr add 10.10.0.2/24 dev s0
    ip -n $CLI addr add 10.20.0.1/24 dev v1
    ip -n $SRV addr add 10.20.0.2/24 dev s1

    ip netns exec $SRV tc qdisc add dev s0 root netem rate $WIFI delay $D0
    ip netns exec $SRV tc qdisc add dev s1 root netem rate $LTE  delay $D1
    echo "[ok] up"
    ;;
  collapse-on)
    ip netns exec $SRV tc qdisc change dev s0 root netem rate $WIFI_LOW delay $D0
    ;;
  collapse-off)
    ip netns exec $SRV tc qdisc change dev s0 root netem rate $WIFI delay $D0
    ;;
  clean)
    ip netns del $CLI 2>/dev/null || true
    ip netns del $SRV 2>/dev/null || true
    echo "[ok] clean"
    ;;
  *)
    echo "usage: $0 {up|collapse-on|collapse-off|clean}" >&2
    exit 2
    ;;
esac
