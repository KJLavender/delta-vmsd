#!/bin/bash
# Same failover test with a slow secondary (only no-Nagle + early resume), so
# the window where the primary already runs and the secondary is still
# loading takes most of each checkpoint cycle and random kills land in it.
# Waits for run_failover.sh.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase4
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
until grep -qE "FAILOVER DONE|EXIT=" $D/results-failover.log 2>/dev/null; do sleep 15; done
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
QEMU_COLO_NODELAY=1 QEMU_COLO_EARLY_RESUME=1 \
  python3 -u $D/scripts/failover_test.py --label early-slow --rounds 10 \
  > "$R/failover-early-slow.log" 2>&1
echo "early-slow: $(tail -1 $R/failover-early-slow.log)"
echo "[$(date +%T)] FAILOVER2 DONE"
