#!/bin/bash
# Correctness of QEMU_COLO_BATCH_MR=1 when the guest moves memory mappings:
# guest reboots and VGA memory-decode toggling under COLO, then failover.
# The control run is the same without the batched transaction.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/risk
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"

while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting risk tests"

QEMU_COLO_NODELAY=1 QEMU_COLO_BATCH_MR=1 \
  python3 -u $D/scripts/risk_test.py --label batch > "$R/batch.log" 2>&1
tail -3 "$R/batch.log"
QEMU_COLO_NODELAY=1 \
  python3 -u $D/scripts/risk_test.py --label control > "$R/control.log" 2>&1
tail -3 "$R/control.log"
echo "[$(date +%T)] RISK DONE"
