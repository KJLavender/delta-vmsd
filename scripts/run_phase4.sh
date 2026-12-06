#!/bin/bash
# Phase 4: the primary resumes once the secondary has received the state,
# without waiting for it to load (QEMU_COLO_EARLY_RESUME=1), on top of every
# earlier fix.  Short smoke run first, then timing, soaks and the risk test.
# Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase4
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 4"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1

rm -rf /tmp/p4smoke
QEMU_COLO_EARLY_RESUME=1 python3 -u $D/scripts/delta_study.py --label smoke --no-stats \
  --epochs 5 --workloads idle,memtier8 --reps 1 --duration 15 --out-dir /tmp/p4smoke \
  || { echo "SMOKE FAILED"; exit 1; }
echo "[$(date +%T)] smoke ok"

ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-all $ARGS
QEMU_COLO_EARLY_RESUME=1 python3 -u $D/scripts/delta_study.py --label 2-all-early $ARGS
python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] timing done"

# failover in the middle of a run: the secondary may still be loading when
# the primary already runs the next epoch
for run in 1 2; do
  QEMU_COLO_EARLY_RESUME=1 python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 \
    > "$R/soak-all-early-$run.log" 2>&1
  echo "early soak $run: $(tail -1 $R/soak-all-early-$run.log)"
done
QEMU_COLO_EARLY_RESUME=1 python3 -u $D/scripts/risk_test.py --label early \
  > "$R/risk-early.log" 2>&1
echo "early risk: $(tail -1 $R/risk-early.log)"
echo "[$(date +%T)] PHASE4 DONE"
