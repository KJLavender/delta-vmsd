#!/bin/bash
# Follow-up to run_phase1.sh: does Nagle on the COLO channel cause the ~28 ms
# gap between the secondary's VMSTATE_LOADED and the primary receiving it?
# Runs inside WSL as root once run_phase1.sh has finished.
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
LOCK=/root/colo/HOST_BUSY

until grep -qE "PHASE1 DONE|EXIT=" $D/results-phase1.log; do sleep 15; done
while [ -e $LOCK ] && [ "$(cut -d' ' -f1 $LOCK)" != delta-vmsd ]; do sleep 10; done
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 1b"

(cd /root/colo/qemu-delta/build && ninja -j16 qemu-system-x86_64 qemu-img > /tmp/delta-build.log 2>&1) \
  || { echo "build FAILED"; tail -20 /tmp/delta-build.log; exit 1; }

QEMU_COLO_NODELAY=1 python3 -u $D/scripts/delta_study.py --label nodelay --no-stats \
  --epochs 5,100 --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir "$R"
QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 python3 -u $D/scripts/delta_study.py \
  --label nodelay-keeprom --no-stats \
  --epochs 5,100 --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir "$R"

# Stats windows again with the chunked-XBZRLE fix (the first build could hit
# the uleb128_encode_small() assert on ~30 KB virtio sections)
python3 -u $D/scripts/delta_study.py --label studyfix   --epochs 5,100 --workloads idle,ab,memtier8 --reps 1 --duration 30 --out-dir "$R"

QEMU_COLO_NODELAY=1 QEMU_VAPIC_KEEP_ROM=1 python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 \
  > "$R/soak-nodelay-keeprom.log" 2>&1
tail -8 "$R/soak-nodelay-keeprom.log"

python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] PHASE1B DONE"
