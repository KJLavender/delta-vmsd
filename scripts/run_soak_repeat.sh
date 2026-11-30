#!/bin/bash
# Repeat QEMU_REPLICATION_SKIP_EMPTY=1 soaks (all other fixes on) until one
# logs memtier's error text.  Runs are numbered by $RUNS (default "4 5 6").
# Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase3
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
for run in ${RUNS:-4 5 6}; do
  log="$R/soak-all-skipempty-$run.log"
  python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 > "$log" 2>&1
  echo "skipempty run $run: $(tail -1 $log)"
  if grep -q "memtier exit" "$log"; then
    grep "memtier exit" "$log"
    break
  fi
done
echo "[$(date +%T)] REPEAT DONE"
