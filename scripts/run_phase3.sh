#!/bin/bash
# Phase 3: skip bdrv_make_empty() of the replication overlays when nothing
# was written since the last checkpoint (QEMU_REPLICATION_SKIP_EMPTY=1), on
# top of every earlier fix.  Waits for run_risk.sh.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase3
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

until grep -qE "RISK DONE|EXIT=" $D/results-risk.log 2>/dev/null; do sleep 15; done
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 3"

(cd /root/colo/qemu-delta/build && ninja -j16 qemu-system-x86_64 qemu-img > /tmp/delta-build.log 2>&1) \
  || { echo "build FAILED"; grep -m5 -B2 -A8 "error" /tmp/delta-build.log; exit 1; }
echo "[$(date +%T)] build ok"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on
ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"

python3 -u $D/scripts/delta_study.py --label 1-all $ARGS
QEMU_REPLICATION_SKIP_EMPTY=1 python3 -u $D/scripts/delta_study.py --label 2-all-skipempty $ARGS

# disk correctness matters most here: the soak ends with fio verify and a
# file checksum after failover
QEMU_REPLICATION_SKIP_EMPTY=1 python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 \
  > "$R/soak-all-skipempty.log" 2>&1
tail -8 "$R/soak-all-skipempty.log"

python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] PHASE3 DONE"
