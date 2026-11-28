#!/bin/bash
# Breakdown and per-section stats runs; inside WSL as root
# (only one COLO pair can run at a time).
set -u
D=$(cd "$(dirname "$0")/.." && pwd)
R=$D/results
COLO_SCRIPTS=$D/scripts/harness
export QEMU_BUILD=/root/colo/qemu-delta/build
mkdir -p "$R"

# Host lock shared with the QEMU-COLO session: /root/colo/HOST_BUSY holds the
# owner's name while its VMs run.  Wait until it is gone and QEMU-COLO's
# harness has been quiet for 60 s, then take it.  (Not the cloud-hypervisor
# script: it waits for us, waiting for it would deadlock.)
LOCK=/root/colo/HOST_BUSY
BUSY='run_all\.sh|run_after\.sh|QEMU-COLO/scripts/(measure|migtest|colo)\.py'
mine() { [ "$(cut -d' ' -f1 $LOCK 2>/dev/null)" = delta-vmsd ]; }
if ! mine; then
  # The host was handed to QEMU-COLO for its re-runs: give it up to 15 min to
  # take the lock before treating the host as free.
  for _ in $(seq 90); do
    [ -e $LOCK ] && break
    sleep 10
  done
  quiet=0
  while [ "$quiet" -lt 60 ]; do
    if [ -e $LOCK ] || pgrep -f "$BUSY" >/dev/null; then quiet=0; else quiet=$((quiet + 10)); fi
    sleep 10
  done
fi
echo delta-vmsd > $LOCK
trap 'rm -f $LOCK' EXIT
echo "[$(date +%T)] host lock taken, starting Phase 1"

(cd /root/colo/qemu-delta/build && ninja -j16 qemu-system-x86_64 qemu-img > /tmp/delta-build.log 2>&1)   || { echo "build FAILED"; tail -20 /tmp/delta-build.log; exit 1; }

# 1. Breakdown + per-section stats, behaviour unchanged
python3 -u $D/scripts/delta_study.py --label study --epochs 5,100 \
  --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir "$R"

# 2. C2 experiment: vapic keeps its ROM alias mapped across checkpoints
QEMU_VAPIC_KEEP_ROM=1 python3 -u $D/scripts/delta_study.py --label keeprom --epochs 5,100 \
  --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir "$R"

# 3. Correctness of C2: COLO under mixed load, then failover (colo.py soak)
QEMU_VAPIC_KEEP_ROM=1 python3 -u $COLO_SCRIPTS/colo.py soak --minutes 10 > "$R/soak-keeprom.log" 2>&1
tail -8 "$R/soak-keeprom.log"

python3 $D/scripts/analyze.py "$R" > /dev/null
echo "[$(date +%T)] PHASE1 DONE"
