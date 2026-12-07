#!/bin/bash
# Phase 8b: compare at about the same checkpoint rate.  The baseline at a
# 5 ms delay checkpoints about every 13 ms, because the secondary's stop
# (before it answers the checkpoint request) adds ~6.5 ms to every cycle;
# with the secondary's ioeventfds off that stop is short, so use 10/13 ms
# delays for it.  Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase8-rate
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY
mkdir -p "$R"
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
export QEMU_COLO_EARLY_RESUME=1 QEMU_COLO_LIGHT_STOP=1 QEMU_COLO_NO_STOP_FLUSH=1
export QEMU_VIRTIO_COMPACT_EXTRA=1
ARGS="--no-stats --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-compact --epochs 5 $ARGS
COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off" \
  python3 -u $D/scripts/delta_study.py --label 2-sec-noioeventfd --epochs 10,13 $ARGS
python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] RATE DONE"
