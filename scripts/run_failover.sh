#!/bin/bash
# Failover at random moments at 5 ms checkpoints while the guest writes to
# disk: 10 rounds with QEMU_COLO_EARLY_RESUME=1, 4 rounds without.  Waits for
# run_risk_all.sh.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase4
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
until grep -qE "RISK3 DONE|EXIT=" $D/results-risk3.log 2>/dev/null; do sleep 15; done
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
QEMU_COLO_EARLY_RESUME=1 python3 -u $D/scripts/failover_test.py --label early --rounds 10 \
  > "$R/failover-early.log" 2>&1
echo "early: $(tail -1 $R/failover-early.log)"
python3 -u $D/scripts/failover_test.py --label all --rounds 4 > "$R/failover-all.log" 2>&1
echo "all: $(tail -1 $R/failover-all.log)"
echo "[$(date +%T)] FAILOVER DONE"
