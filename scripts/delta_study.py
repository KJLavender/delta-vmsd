#!/usr/bin/env python3
"""Where does COLO checkpoint time go, and is there room for
delta device state?

Needs the qemu-delta build (branch delta-study), which adds three trace events:
  colo_checkpoint_primary_breakdown   repl / save / ram / send / wait times
  colo_checkpoint_secondary_breakdown ram / devstate / reset / flush / load / post
  colo_section_stats                  per device section, per checkpoint

For every (epoch, workload) pair two windows run back to back in the same
COLO pair:
  timing  only the cheap breakdown events are on, so the numbers are clean;
  stats   colo_section_stats is on as well; it saves every section twice
          more on the secondary, so its timings are not used.

Run inside WSL as root:
    QEMU_BUILD=/root/colo/qemu-delta/build python3 delta_study.py --label study \
        --epochs 5,100 --workloads idle,ab,memtier8 --reps 3 --duration 30 \
        --out-dir results

QEMU_VAPIC_KEEP_ROM=1 in the environment turns on the vapic experiment (C2);
both VMs inherit it.
"""
import argparse
import csv
import os
import re
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness"))
import colo  # noqa: E402
import measure  # noqa: E402

PRI_KEYS = ["repl_us", "save_us", "ram_us", "send_us", "recv_wait_us", "compare_us",
            "loaded_wait_us"]
SEC_KEYS = ["wait_us", "ram_us", "devstate_us", "lock_us", "reset_us", "flush_us", "load_us",
            "repl_us", "filters_us", "start_us"]
PRI = re.compile(r"colo_checkpoint_primary_breakdown " + " ".join(rf"{k}=(-?\d+)" for k in PRI_KEYS))
SEC = re.compile(r"colo_checkpoint_secondary_breakdown " + " ".join(rf"{k}=(-?\d+)" for k in SEC_KEYS))
DOWN = re.compile(r"colo_checkpoint_primary vmsd_bytes=(\d+) save_us=-?\d+ downtime_us=(-?\d+)")
MR = re.compile(r"colo_checkpoint_secondary_mr reset_updates=(\d+) load_updates=(\d+) "
                r"commit_us=(-?\d+)")
MR_KEYS = ["reset_updates", "load_updates", "commit_us"]
SDOWN = re.compile(r"colo_checkpoint_secondary vmsd_bytes=\d+ load_us=-?\d+ downtime_us=(-?\d+)")
# QEMU_COLO_EARLY_RESUME=1: the wait for the last VMSTATE_LOADED at the start
# of the next checkpoint (the primary is running then)
LATE = re.compile(r"colo_checkpoint_primary_loaded_late wait_us=(-?\d+)")
# vm_stop_force_state() / vm_start() on the primary.  downtime_us starts after
# the stop returns, so the guest's real pause is stop + downtime.
STOPSTART = re.compile(r"colo_checkpoint_primary_stopstart stop_us=(-?\d+) start_us=(-?\d+)")

BREAKDOWN_FIELDS = (["label", "rep", "epoch_ms", "workload", "checkpoints", "vmsd_bytes",
                     "downtime_us", "s_downtime_us", "metric", "value"]
                    + [f"p_{k}" for k in PRI_KEYS] + [f"s_{k}" for k in SEC_KEYS]
                    + [f"s_{k}" for k in MR_KEYS] + ["p_loaded_late_us", "p_stop_us", "p_start_us",
                                                        "p_pause_us"])


def guarded_window(patterns, fn):
    """measure.trace_window, but fail loudly if another harness replaced our VMs.

    Other COLO harnesses on the same host use the same run directory and ports;
    if they start, the QMP sockets lead to their QEMU and the numbers are not ours.
    """
    before = (colo.pid_of("primary"), colo.pid_of("secondary"))
    result = measure.trace_window(patterns, fn)
    after = (colo.pid_of("primary"), colo.pid_of("secondary"))
    if None in before or before != after:
        raise RuntimeError(f"COLO pair changed during the window: {before} -> {after}")
    return result


def timing_window(workload, duration):
    (metric, value), wall, lines = guarded_window(
        ["colo_checkpoint_*"], lambda: measure.run_workload(workload, duration))
    pri = [m.groups() for m in map(PRI.search, lines["primary"]) if m]
    sec = [m.groups() for m in map(SEC.search, lines["secondary"]) if m]
    down = [m.groups() for m in map(DOWN.search, lines["primary"]) if m]
    sdown = [int(m.group(1)) for m in map(SDOWN.search, lines["secondary"]) if m]
    mr = [m.groups() for m in map(MR.search, lines["secondary"]) if m]
    late = [int(m.group(1)) for m in map(LATE.search, lines["primary"]) if m]
    ss = [m.groups() for m in map(STOPSTART.search, lines["primary"]) if m]
    row = {"metric": metric, "value": value, "checkpoints": len(down),
           "vmsd_bytes": statistics.fmean(int(b) for b, _ in down) if down else "",
           "downtime_us": statistics.fmean(int(d) for _, d in down) if down else "",
           "s_downtime_us": statistics.fmean(sdown) if sdown else "",
           "p_loaded_late_us": statistics.fmean(late) if late else ""}
    if ss and down:
        row["p_stop_us"] = statistics.fmean(int(a) for a, _ in ss)
        row["p_start_us"] = statistics.fmean(int(b) for _, b in ss)
        row["p_pause_us"] = row["p_stop_us"] + row["downtime_us"]
    for i, k in enumerate(PRI_KEYS):
        row[f"p_{k}"] = statistics.fmean(int(g[i]) for g in pri) if pri else ""
    for i, k in enumerate(SEC_KEYS):
        row[f"s_{k}"] = statistics.fmean(int(g[i]) for g in sec) if sec else ""
    for i, k in enumerate(MR_KEYS):
        row[f"s_{k}"] = statistics.fmean(int(g[i]) for g in mr) if mr else ""
    return row


def stats_window(workload, duration, raw_path):
    _, _, lines = guarded_window(["colo_section_stats"],
                                 lambda: measure.run_workload(workload, duration))
    keep = [l for l in lines["secondary"] if "colo_section_stats" in l]
    with open(raw_path, "w") as f:
        f.writelines(keep)
    return len(keep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", default="5,100")
    ap.add_argument("--workloads", default="idle,ab,memtier8")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--duration", type=int, default=30)
    ap.add_argument("--extra", default="")
    ap.add_argument("--label", default="study",
                    help="tag for this run, e.g. 'study' or 'keeprom' (QEMU_VAPIC_KEEP_ROM=1)")
    ap.add_argument("--no-stats", action="store_true", help="timing windows only")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    raw_dir = os.path.join(args.out_dir, "raw")
    os.makedirs(raw_dir, exist_ok=True)
    out = os.path.join(args.out_dir, "breakdown.csv")
    new = not os.path.exists(out)
    with open(out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=BREAKDOWN_FIELDS)
        if new:
            w.writeheader()
        for rep in range(1, args.reps + 1):
            colo.up(delay=100, extra=args.extra or None)
            colo.ssh("systemctl is-active redis-server apache2")
            time.sleep(5)
            for epoch in map(int, args.epochs.split(",")):
                p = colo.qmp("primary")
                p.cmd("migrate-set-parameters", {"x-checkpoint-delay": epoch})
                p.close()
                for wl in args.workloads.split(","):
                    row = {"label": args.label, "rep": rep, "epoch_ms": epoch, "workload": wl,
                           **timing_window(wl, args.duration)}
                    w.writerow(row)
                    f.flush()
                    colo.log(f"timing rep={rep} epoch={epoch} wl={wl} ckpt={row['checkpoints']} "
                             f"down={row['downtime_us']} reset={row['s_reset_us']} "
                             f"flush={row['s_flush_us']} load={row['s_load_us']}")
                    if args.no_stats:
                        continue
                    raw = os.path.join(raw_dir, f"sections-{args.label}-r{rep}-e{epoch}-{wl}.log")
                    n = stats_window(wl, args.duration, raw)
                    colo.log(f"stats  rep={rep} epoch={epoch} wl={wl} section-lines={n}")
            colo.down()


if __name__ == "__main__":
    main()
