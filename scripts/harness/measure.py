#!/usr/bin/env python3
"""Measure per-checkpoint VMSD cost under COLO and write CSV.

For each repetition one COLO pair is booted, then every (epoch, workload)
combination runs inside it: x-checkpoint-delay is changed live, tracing is
switched on, the workload runs from the WSL host against the guest, and the
colo_checkpoint_primary/secondary trace lines from that window are averaged.

Example (inside WSL, as root):
    python3 measure.py --label baseline --epochs 2,5,10,100 \
        --workloads idle,ab,memtier8,memtier64 --reps 5 --duration 60 \
        --out results/baseline.csv
"""
import argparse
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colo  # noqa: E402

LINE = re.compile(r"colo_checkpoint_(primary|secondary) "
                  r"vmsd_bytes=(\d+) (?:save|load)_us=(-?\d+) downtime_us=(-?\d+)")
DEV = re.compile(r"vmstate_downtime_(save|load) type=non-iterable "
                 r"idstr=(\S+) instance_id=(\d+) downtime=(-?\d+)")


def run_workload(kind, duration):
    """Return (metric name, value) for the workload, or ('', '') for idle."""
    ip = colo.GUEST_IP
    if kind == "idle":
        time.sleep(duration)
        return "", ""
    if kind == "ab":
        t0 = time.time()
        r = subprocess.run(["ab", "-r", "-q", "-c", "100", "-t", str(duration), "-n", "100000000",
                            f"http://{ip}/"], text=True, capture_output=True,
                           timeout=duration + 120)
        m = re.search(r"Requests per second:\s+([\d.]+)", r.stdout)
        if m:
            return "rps", float(m.group(1))
        # ab aborts on a socket timeout when the guest barely runs (tiny epochs);
        # it still reports how many requests completed before that.
        m = re.search(r"Total of (\d+) requests completed", r.stdout + r.stderr)
        return "rps", int(m.group(1)) / (time.time() - t0) if m else ""
    if kind.startswith("memtier"):
        clients = kind[len("memtier"):] or "8"
        out = f"{colo.RUN}/memtier.json"
        subprocess.run(["memtier_benchmark", "-s", ip, "-p", "6379", "-P", "redis",
                        "-c", clients, "-t", "4", "--ratio=1:9", f"--test-time={duration}",
                        "--key-maximum=100000", "--hide-histogram", f"--json-out-file={out}"],
                       capture_output=True, timeout=duration + 120)
        try:
            with open(out) as f:
                return "ops", json.load(f)["ALL STATS"]["Totals"]["Ops/sec"]
        except (OSError, KeyError, ValueError):
            return "ops", ""
    raise ValueError(kind)


def trace_window(patterns, fn):
    """Enable trace patterns on both VMs, run fn(), return (fn result, new log lines)."""
    offsets = {}
    for role in ("primary", "secondary"):
        path = f"{colo.RUN}/{role}-trace.log"
        offsets[role] = os.path.getsize(path) if os.path.exists(path) else 0
        for p in patterns:
            colo.trace(role, p)
    t0 = time.time()
    result = fn()
    wall = time.time() - t0
    lines = {}
    for role in ("primary", "secondary"):
        for p in patterns:
            colo.trace(role, p, False)
        with open(f"{colo.RUN}/{role}-trace.log") as f:
            f.seek(offsets[role])
            lines[role] = f.readlines()
    return result, wall, lines


def mean(xs):
    return statistics.fmean(xs) if xs else ""


def stdev(xs):
    return statistics.stdev(xs) if len(xs) > 1 else ""


def summarize(lines, wall):
    pri = [LINE.search(l) for l in lines["primary"]]
    pri = [m for m in pri if m and m.group(1) == "primary"]
    sec = [LINE.search(l) for l in lines["secondary"]]
    sec = [m for m in sec if m and m.group(1) == "secondary"]
    bytes_ = [int(m.group(2)) for m in pri]
    save = [int(m.group(3)) for m in pri]
    down = [int(m.group(4)) for m in pri]
    load = [int(m.group(3)) for m in sec]
    return {
        "checkpoints": len(pri),
        "vmsd_bytes": mean(bytes_),
        "save_us": mean(save), "save_us_sd": stdev(save),
        "load_us": mean(load), "load_us_sd": stdev(load),
        "downtime_us": mean(down),
        "downtime_ratio": sum(down) / (wall * 1e6) if down else "",
        "vmsd_share": (sum(save) + sum(load)) / sum(down) if down else "",
    }


def per_device(lines):
    """Average save/load µs per (idstr) over the window."""
    acc = {}
    for role in ("primary", "secondary"):
        for l in lines[role]:
            m = DEV.search(l)
            if m:
                acc.setdefault((m.group(2), m.group(1)), []).append(int(m.group(4)))
    return {k: statistics.fmean(v) for k, v in acc.items()}


def virtio_count(extra, queues):
    """(virtio devices, active virtqueues) for the guest config."""
    # virtio-net: rx/tx + ctrl; virtio-blk: one vq per vCPU (smp 1); with
    # queues > 1 a second, multiqueue virtio-net is added (see colo.vm_cmd)
    devs, vqs = 2, 3 + 1
    if queues > 1:
        devs, vqs = devs + 1, vqs + 2 * queues + 1
    if extra:
        for item in extra.split(","):
            kind, _, n = item.partition("*")
            n = int(n or 1)
            devs += n
            vqs += n * {"serial": 4, "rng": 1, "balloon": 3, "scsi": 3}[kind]
    return devs, vqs


FIELDS = ["label", "rep", "epoch_ms", "workload", "devices", "extra", "queues", "virtio_devs",
          "active_vqs", "duration_s", "checkpoints", "vmsd_bytes", "save_us", "save_us_sd",
          "load_us", "load_us_sd", "downtime_us", "downtime_ratio", "vmsd_share",
          "metric", "value"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--epochs", default="2,5,10,100")
    ap.add_argument("--workloads", default="idle,ab,memtier8,memtier64")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--extra", default="")
    ap.add_argument("--queues", type=int, default=1)
    ap.add_argument("--machine", default=colo.MACHINE)
    ap.add_argument("--nic-props")
    ap.add_argument("--blk-props")
    ap.add_argument("--per-device", help="also write per-device µs JSON to this path")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    new = not os.path.exists(args.out)
    devs, vqs = virtio_count(args.extra, args.queues)
    dev_stats = {}
    with open(args.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for rep in range(1, args.reps + 1):
            colo.up(delay=100, extra=args.extra or None, queues=args.queues,
                    machine=args.machine, nic_props=args.nic_props, blk_props=args.blk_props)
            colo.ssh("systemctl is-active redis-server apache2")
            time.sleep(5)
            for epoch in map(int, args.epochs.split(",")):
                p = colo.qmp("primary")
                p.cmd("migrate-set-parameters", {"x-checkpoint-delay": epoch})
                p.close()
                for wl in args.workloads.split(","):
                    patterns = ["colo_checkpoint_*"]
                    (metric, value), wall, lines = trace_window(
                        patterns, lambda: run_workload(wl, args.duration))
                    row = {"label": args.label, "rep": rep, "epoch_ms": epoch, "workload": wl,
                           "devices": f"{devs}", "extra": args.extra, "queues": args.queues,
                           "virtio_devs": devs, "active_vqs": vqs, "duration_s": round(wall, 1),
                           "metric": metric, "value": value, **summarize(lines, wall)}
                    w.writerow(row)
                    f.flush()
                    colo.log(f"rep={rep} epoch={epoch} wl={wl} ckpt={row['checkpoints']} "
                             f"bytes={row['vmsd_bytes']} save={row['save_us']} "
                             f"load={row['load_us']} down={row['downtime_us']} {metric}={value}")
            if args.per_device:
                _, _, lines = trace_window(["vmstate_downtime_save", "vmstate_downtime_load"],
                                           lambda: time.sleep(10))
                for k, v in per_device(lines).items():
                    dev_stats.setdefault(f"{k[0]}|{k[1]}", []).append(v)
            colo.down()
    if args.per_device:
        with open(args.per_device, "w") as f:
            json.dump({k: statistics.fmean(v) for k, v in dev_stats.items()}, f, indent=1)


if __name__ == "__main__":
    main()
