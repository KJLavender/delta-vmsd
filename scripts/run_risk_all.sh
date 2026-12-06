#!/bin/bash
# Control for run_risk_early.sh: all fixes, no early resume, toggle loop
# allowed up to 15 minutes.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase4
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
python3 -u $D/scripts/risk_test.py --label all > "$R/risk-all.log" 2>&1
echo "all: $(grep 'rounds' $R/risk-all.log) $(tail -1 $R/risk-all.log)"
echo "[$(date +%T)] RISK3 DONE"
