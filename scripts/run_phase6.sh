#!/bin/bash
# Phase 6: skip vm_stop()'s bdrv_flush_all() for COLO checkpoint stops
# (QEMU_COLO_NO_STOP_FLUSH=1), on top of every earlier fix.  Timing, soaks
# and failovers in both directions (both end with disk checks).
# Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase6
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 6"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
export QEMU_COLO_EARLY_RESUME=1 QEMU_COLO_LIGHT_STOP=1

ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-light $ARGS
QEMU_COLO_NO_STOP_FLUSH=1 python3 -u $D/scripts/delta_study.py --label 2-light-noflush $ARGS
python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] timing done"

export QEMU_COLO_NO_STOP_FLUSH=1
for run in 1 2; do
  python3 -u $D/scripts/harness/colo.py soak --minutes 10 > "$R/soak-noflush-$run.log" 2>&1
  echo "noflush soak $run: $(tail -1 $R/soak-noflush-$run.log)"
done
python3 -u $D/scripts/failover_test.py --label noflush-kill-primary --rounds 10 \
  > "$R/failover-noflush-kill-primary.log" 2>&1
echo "$(tail -1 $R/failover-noflush-kill-primary.log)"
python3 -u $D/scripts/failover_test.py --label noflush-kill-secondary --rounds 10 --kill secondary \
  > "$R/failover-noflush-kill-secondary.log" 2>&1
echo "$(tail -1 $R/failover-noflush-kill-secondary.log)"
echo "[$(date +%T)] PHASE6 DONE"
