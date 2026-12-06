#!/bin/bash
# The Phase 4 risk test with QEMU_COLO_EARLY_RESUME=1 failed only because the
# VGA toggle loop had not finished by the deadline.  Run it again with a
# progress counter and a longer deadline, with and without early resume, all
# other fixes on in both.  Inside WSL as root.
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
QEMU_COLO_EARLY_RESUME=1 python3 -u $D/scripts/risk_test.py --label early \
  > "$R/risk-early-2.log" 2>&1
echo "early: $(grep 'toggle:' $R/risk-early-2.log | grep -E 'rounds|loop finished' | tr '\n' ' ') $(tail -1 $R/risk-early-2.log)"
python3 -u $D/scripts/risk_test.py --label all > "$R/risk-all.log" 2>&1
echo "all: $(grep 'toggle:' $R/risk-all.log | grep -E 'rounds|loop finished' | tr '\n' ' ') $(tail -1 $R/risk-all.log)"
echo "[$(date +%T)] RISK2 DONE"
