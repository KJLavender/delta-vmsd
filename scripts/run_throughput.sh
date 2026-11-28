#!/bin/bash
# Application throughput with and without the two fixes found in Phase 1/1b.
# Timing-only windows; run inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/throughput
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting throughput runs"

ARGS="--no-stats --epochs 5,100 --workloads ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-thesis $ARGS
QEMU_COLO_NODELAY=1 python3 -u $D/scripts/delta_study.py --label 2-nodelay $ARGS
QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 python3 -u $D/scripts/delta_study.py \
  --label 3-nodelay-keeprom $ARGS

python3 $D/scripts/analyze.py $D/results > /dev/null
echo "[$(date +%T)] THROUGHPUT DONE"
