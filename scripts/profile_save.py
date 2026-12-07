#!/usr/bin/env python3
"""Which device sections take the primary's device-state save time?

Uses QEMU's own vmstate_downtime_save trace event (microseconds per section)
and colo_checkpoint_primary_breakdown's save_us on the primary at 5 ms
checkpoints.  save_us minus the sum of the sections is mostly
cpu_synchronize_all_states(), which runs before the sections are saved.

Run inside WSL as root with the build/flags in the environment.
"""
import argparse
import collections
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness"))
import colo  # noqa: E402
import measure  # noqa: E402

SEC = re.compile(r"vmstate_downtime_save type=non-iterable idstr=(\S+) instance_id=(\d+) "
                 r"downtime=(-?\d+)")
SAVE = re.compile(r"colo_checkpoint_primary_breakdown repl_us=-?\d+ save_us=(-?\d+)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workloads", default="idle,memtier8")
    ap.add_argument("--duration", type=int, default=15)
    ap.add_argument("--extra", default=None, help="extra devices, as for colo.up()")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    colo.up(delay=100, extra=args.extra)
    p = colo.qmp("primary")
    p.cmd("migrate-set-parameters", {"x-checkpoint-delay": 5})
    p.close()
    time.sleep(3)
    text = ["# Primary device save per section (5 ms checkpoints)", ""]
    for wl in args.workloads.split(","):
        _, _, lines = measure.trace_window(
            ["vmstate_downtime_save", "colo_checkpoint_primary_breakdown"],
            lambda: measure.run_workload(wl, args.duration))
        saves = [int(m.group(1)) for m in map(SAVE.search, lines["primary"]) if m]
        per = collections.defaultdict(int)
        for m in filter(None, map(SEC.search, lines["primary"])):
            per[f"{m.group(1)}/{m.group(2)}"] += int(m.group(3))
        n = max(len(saves), 1)
        save = sum(saves) / n
        secs = sum(per.values()) / n
        text += [f"## {wl}: {len(saves)} checkpoints, save {save:.0f} us, "
                 f"sections {secs:.0f} us, rest (mostly CPU state sync) {save - secs:.0f} us",
                 "", "| section | mean us | share of save |", "|---|---:|---:|"]
        for name, tot in sorted(per.items(), key=lambda kv: -kv[1])[:15]:
            text.append(f"| {name} | {tot / n:.1f} | {100 * tot / n / save:.0f}% |")
        text.append("")
    colo.down()
    with open(args.out, "w") as f:
        f.write("\n".join(text) + "\n")
    print("\n".join(text))


if __name__ == "__main__":
    main()
