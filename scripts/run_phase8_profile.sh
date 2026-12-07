#!/bin/bash
# Phase 8a: stop/start profile with the secondary's virtio ioeventfds off
# (COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off"), every fix on.
# Inside WSL as root.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results/phase8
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
python3 -u $D/scripts/profile_stopstart.py --out "$R/${PROFILE_OUT:-stopstart.md}"
