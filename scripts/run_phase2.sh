#!/bin/bash
# Phase 2: all known fixes together, and one memory transaction around the
# secondary's reset + load (QEMU_COLO_BATCH_MR=1).  Timing-only windows,
# then a soak with everything on.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase2
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 2"

(cd /root/colo/qemu-delta/build && ninja -j16 qemu-system-x86_64 qemu-img > /tmp/delta-build.log 2>&1) \
  || { echo "build FAILED"; grep -m5 -B2 -A8 "error" /tmp/delta-build.log; exit 1; }
echo "[$(date +%T)] build ok"

ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
NOVMDESC=pc,suppress-vmdesc=on

# control: same as Phase 1b
QEMU_COLO_NODELAY=1 python3 -u $D/scripts/delta_study.py --label 1-nodelay $ARGS
# batching alone (vapic still remaps, but inside the one transaction)
QEMU_COLO_NODELAY=1 QEMU_COLO_BATCH_MR=1 \
  python3 -u $D/scripts/delta_study.py --label 2-nodelay-batch $ARGS
# the three point fixes together
QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 COLO_MACHINE=$NOVMDESC \
  python3 -u $D/scripts/delta_study.py --label 3-fixes $ARGS
# everything
QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1 COLO_MACHINE=$NOVMDESC \
  python3 -u $D/scripts/delta_study.py --label 4-fixes-batch $ARGS

QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1 COLO_MACHINE=$NOVMDESC \
  python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 > "$R/soak-fixes-batch.log" 2>&1
tail -8 "$R/soak-fixes-batch.log"

python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] PHASE2 DONE"
