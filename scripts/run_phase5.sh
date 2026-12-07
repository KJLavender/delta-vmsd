#!/bin/bash
# Phase 5: the primary keeps its virtio ioeventfds registered with KVM across
# checkpoint stops (QEMU_COLO_LIGHT_STOP=1), on top of every earlier fix and
# early resume.  Timing, soaks, failovers in both directions, risk test.
# Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase5
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 5"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1 QEMU_COLO_EARLY_RESUME=1

ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-early $ARGS
QEMU_COLO_LIGHT_STOP=1 python3 -u $D/scripts/delta_study.py --label 2-early-light $ARGS
python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] timing done"

export QEMU_COLO_LIGHT_STOP=1
for run in 1 2; do
  python3 -u $D/scripts/harness/colo.py soak --minutes 10 > "$R/soak-light-$run.log" 2>&1
  echo "light soak $run: $(tail -1 $R/soak-light-$run.log)"
done
python3 -u $D/scripts/failover_test.py --label light-kill-primary --rounds 10 \
  > "$R/failover-light-kill-primary.log" 2>&1
echo "$(tail -1 $R/failover-light-kill-primary.log)"
python3 -u $D/scripts/failover_test.py --label light-kill-secondary --rounds 10 --kill secondary \
  > "$R/failover-light-kill-secondary.log" 2>&1
echo "$(tail -1 $R/failover-light-kill-secondary.log)"
# without early resume the primary stays stopped while the secondary loads, so
# most kills of the secondary land while the primary's devices are paused
env -u QEMU_COLO_EARLY_RESUME -u QEMU_COLO_BATCH_MR -u QEMU_REPLICATION_SKIP_EMPTY \
  -u QEMU_VAPIC_KEEP_ROM python3 -u $D/scripts/failover_test.py --label light-kill-secondary-paused --rounds 10 \
  --kill secondary > "$R/failover-light-kill-secondary-paused.log" 2>&1
echo "$(tail -1 $R/failover-light-kill-secondary-paused.log)"
python3 -u $D/scripts/risk_test.py --label light > "$R/risk-light.log" 2>&1
echo "light risk: $(grep rounds $R/risk-light.log) $(tail -1 $R/risk-light.log)"
echo "[$(date +%T)] PHASE5 DONE"
