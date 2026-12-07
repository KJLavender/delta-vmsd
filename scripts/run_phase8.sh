#!/bin/bash
# Phase 8: the secondary runs its virtio devices without ioeventfds
# (COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off"), on top of every earlier
# fix, so its checkpoint stop does not unregister them from KVM.  Timing, soaks,
# failovers in both directions and the reboot/VGA risk test.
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
echo "[$(date +%T)] host lock taken, starting Phase 8"

export QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 QEMU_COLO_BATCH_MR=1
export COLO_MACHINE=pc,suppress-vmdesc=on QEMU_REPLICATION_SKIP_EMPTY=1
export QEMU_COLO_EARLY_RESUME=1 QEMU_COLO_LIGHT_STOP=1 QEMU_COLO_NO_STOP_FLUSH=1
export QEMU_VIRTIO_COMPACT_EXTRA=1
SEC="-global virtio-pci.ioeventfd=off"

ARGS="--no-stats --epochs 5,100 --workloads idle,ab,memtier8 --reps 2 --duration 30 --out-dir $R"
python3 -u $D/scripts/delta_study.py --label 1-compact $ARGS
COLO_SEC_ARGS="$SEC" python3 -u $D/scripts/delta_study.py --label 2-sec-noioeventfd $ARGS
python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] timing done"

export COLO_SEC_ARGS="$SEC"
for run in 1 2; do
  python3 -u $D/scripts/harness/colo.py soak --minutes 10 > "$R/soak-secnoio-$run.log" 2>&1
  echo "secnoio soak $run: $(tail -1 $R/soak-secnoio-$run.log)"
done
python3 -u $D/scripts/failover_test.py --label secnoio-kill-primary --rounds 10 \
  > "$R/failover-secnoio-kill-primary.log" 2>&1
echo "$(tail -1 $R/failover-secnoio-kill-primary.log)"
python3 -u $D/scripts/failover_test.py --label secnoio-kill-secondary --rounds 10 --kill secondary \
  > "$R/failover-secnoio-kill-secondary.log" 2>&1
echo "$(tail -1 $R/failover-secnoio-kill-secondary.log)"
python3 -u $D/scripts/risk_test.py --label secnoio > "$R/risk-secnoio.log" 2>&1
echo "secnoio risk: $(grep rounds $R/risk-secnoio.log) $(tail -1 $R/risk-secnoio.log)"
echo "[$(date +%T)] PHASE8 DONE"
