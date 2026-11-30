#!/bin/bash
# The first QEMU_REPLICATION_SKIP_EMPTY=1 soak had one memtier failure (exit
# code only).  Repeat it twice and run one control soak without the skip, now
# with memtier's error output logged.  Waits for run_risk.sh.  WSL, root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase3
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY

until grep -qE "RISK DONE" $D/results-risk.log 2>/dev/null; do sleep 15; done
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting soak checks"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on
for run in 2 3; do
  QEMU_REPLICATION_SKIP_EMPTY=1 python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 \
    > "$R/soak-all-skipempty-$run.log" 2>&1
  echo "skipempty run $run: $(tail -1 $R/soak-all-skipempty-$run.log)"
done
python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 > "$R/soak-all-control.log" 2>&1
echo "control: $(tail -1 $R/soak-all-control.log)"
echo "[$(date +%T)] SOAKCHECK DONE"
