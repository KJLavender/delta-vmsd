#!/usr/bin/env python3
"""Summarize delta_study.py output into results/summary.md and sections.csv.

    python analyze.py results/
"""
import csv
import glob
import os
import re
import statistics
import sys
from collections import defaultdict

LINE = re.compile(r"colo_section_stats idstr=(\S+) instance_id=(\d+) len=(\d+) "
                  r"self_match=(\d) roundtrip=(-?\d) unchanged=(-?\d+) diff_bytes=(\d+) "
                  r"xbzrle_len=(-?\d+) xbzrle_ns=(-?\d+) load_ns=(-?\d+)")
RAW = re.compile(r"sections-(\w+)-r(\d+)-e(\d+)-(\w+)\.log$")
FLAG_BYTES = 1  # FULL / DELTA / UNCHANGED marker a delta format would add per section


def fmean(xs):
    xs = list(xs)
    return statistics.fmean(xs) if xs else float("nan")


def parse_raw(path):
    """Yield checkpoints as lists of section dicts, in stream order."""
    ckpt, seen = [], set()
    with open(path, errors="replace") as f:
        for line in f:
            m = LINE.search(line)
            if not m:
                continue
            g = m.groups()
            s = {"idstr": g[0], "instance": int(g[1]), "len": int(g[2]),
                 "self_match": g[3] == "1", "roundtrip": int(g[4]),
                 "unchanged": int(g[5]), "diff": int(g[6]), "xbzrle": int(g[7]),
                 "xbzrle_ns": int(g[8]), "load_ns": int(g[9])}
            key = (s["idstr"], s["instance"])
            if key in seen:
                yield ckpt
                ckpt, seen = [], set()
            seen.add(key)
            ckpt.append(s)
    if ckpt:
        yield ckpt


def delta_bytes(s):
    if s["unchanged"] == 1:
        return FLAG_BYTES
    if s["unchanged"] == 0 and 0 <= s["xbzrle"] < s["len"]:
        return FLAG_BYTES + s["xbzrle"]
    return FLAG_BYTES + s["len"]


def main(results):
    sys.stdout.reconfigure(encoding="utf-8")
    per_sec = defaultdict(list)         # idstr -> [section dicts]
    per_cfg = defaultdict(list)          # (epoch, wl) -> [checkpoint summaries]
    for path in sorted(glob.glob(os.path.join(results, "raw", "sections-*.log"))):
        m = RAW.search(path)
        label, epoch, wl = m.group(1), int(m.group(3)), m.group(4)
        first = True
        for ck in parse_raw(path):
            if first:          # no previous checkpoint to diff against
                first = False
                continue
            for s in ck:
                per_sec[s["idstr"]].append(s)
            per_cfg[(label, epoch, wl)].append({
                "sections": len(ck),
                "full": sum(s["len"] for s in ck),
                "delta": sum(delta_bytes(s) for s in ck),
                "unchanged": sum(s["unchanged"] == 1 for s in ck),
                "encode_us": sum(s["xbzrle_ns"] for s in ck) / 1000,
                "load_us": sum(s["load_ns"] for s in ck) / 1000,
                "self_match": sum(s["self_match"] for s in ck),
                "skip_load_us": sum(s["load_ns"] for s in ck if s["self_match"]) / 1000,
                "roundtrip_bad": sum(s["roundtrip"] == 0 for s in ck),
            })

    rows = []
    for idstr, ss in per_sec.items():
        rows.append({
            "idstr": idstr, "samples": len(ss),
            "len": fmean(s["len"] for s in ss),
            "unchanged_pct": 100 * fmean(s["unchanged"] == 1 for s in ss),
            "diff_bytes": fmean(s["diff"] for s in ss),
            "delta_bytes": fmean(delta_bytes(s) for s in ss),
            "encode_us": fmean(s["xbzrle_ns"] for s in ss) / 1000,
            "self_match_pct": 100 * fmean(s["self_match"] for s in ss),
            "roundtrip_pct": 100 * fmean(s["roundtrip"] == 1 for s in ss if s["roundtrip"] >= 0),
            "load_us": fmean(s["load_ns"] for s in ss) / 1000,
        })
    rows.sort(key=lambda r: -r["load_us"])
    if rows:
        with open(os.path.join(results, "sections.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    out = ["# COLO checkpoint study: results", "",
           "Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch "
           "(branch `delta-study`). Absolute times are higher than on bare metal; "
           "compare within a table.", ""]

    bd_path = os.path.join(results, "breakdown.csv")
    if os.path.exists(bd_path):
        with open(bd_path) as f:
            bd = list(csv.DictReader(f))
        groups = defaultdict(list)
        for r in bd:
            groups[(r["label"], int(r["epoch_ms"]), r["workload"])].append(r)

        def col(rs, k):
            return fmean(float(r[k]) for r in rs if r[k] not in ("", None))

        def table(title, note, heads, keys):
            nonlocal out
            out += [title, "", note, "",
                    "| label | epoch ms | workload | ckpts | " + " | ".join(heads) + " |",
                    "|---|---:|---|---:|" + "---:|" * len(heads)]
            for (lb, e, wl), rs in sorted(groups.items()):
                out.append(f"| {lb} | {e} | {wl} | {col(rs, 'checkpoints'):.0f} | "
                           + " | ".join(f"{col(rs, k):,.0f}" for k in keys) + " |")
            out.append("")

        table("## 1a. Primary: where the stop time goes (µs, mean over reps)",
              "The primary VM is stopped for the whole `downtime`. `compare` is "
              "`colo_notify_compares_event()`; `wait loaded` is the wait for the "
              "secondary's VMSTATE_LOADED.",
              ["downtime", "repl", "dev save", "RAM", "send", "wait recv", "compare",
               "wait loaded"],
              ["downtime_us", "p_repl_us", "p_save_us", "p_ram_us", "p_send_us",
               "p_recv_wait_us", "p_compare_us", "p_loaded_wait_us"])
        table("## 1b. Secondary: where its stop time goes (µs, mean over reps)",
              "`wait` = stopped, waiting for the primary's RAM; `lock` = sending "
              "VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The "
              "secondary sends VMSTATE_LOADED after `start`.",
              ["stopped", "wait", "RAM recv", "dev recv", "lock", "reset", "RAM flush",
               "dev load", "repl", "filters", "start"],
              ["s_downtime_us", "s_wait_us", "s_ram_us", "s_devstate_us", "s_lock_us",
               "s_reset_us", "s_flush_us", "s_load_us", "s_repl_us", "s_filters_us",
               "s_start_us"])

        if bd and any(r.get("p_pause_us") for r in bd):
            table("## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)",
                  "`downtime` above starts after `vm_stop_force_state()` returns, so it "
                  "leaves out the stop itself (pausing the vCPUs, VM state handlers, "
                  "draining and flushing the disks). `pause` = `stop` + `downtime`; "
                  "`start` (`vm_start()`) is already inside `downtime`.",
                  ["pause", "stop", "downtime", "start"],
                  ["p_pause_us", "p_stop_us", "downtime_us", "p_start_us"])

        if bd and "s_reset_updates" in bd[0]:
            table("## 1d. Secondary: memory map rebuilds per checkpoint (mean)",
                  "`reset` / `load` = commits that rebuilt the flat views or ioeventfds "
                  "during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 "
                  "both are 0 and the one deferred commit takes `commit` µs.",
                  ["reset rebuilds", "load rebuilds", "commit µs", "reset µs", "dev load µs",
                   "stopped µs", "primary downtime µs"],
                  ["s_reset_updates", "s_load_updates", "s_commit_us", "s_reset_us",
                   "s_load_us", "s_downtime_us", "downtime_us"])

    tp_path = os.path.join(results, "throughput", "breakdown.csv")
    tp = []
    if os.path.exists(tp_path):
        with open(tp_path) as f:
            tp = [r for r in csv.DictReader(f) if r.get("metric")]
    elif os.path.exists(bd_path):
        with open(bd_path) as f:
            tp = [r for r in csv.DictReader(f) if r.get("metric")]
    if tp:
        tg = defaultdict(list)
        for r in tp:
            tg[(int(r["epoch_ms"]), r["workload"], r["metric"])].append(r)
        labels = sorted({r["label"] for r in tp})
        pause = all(r.get("p_pause_us") for r in tp)
        dkey, dname = ("p_pause_us", "pause ms") if pause else ("downtime_us", "downtime ms")
        out += ["## 1c. Throughput and downtime (separate timing-only run)", "",
                "Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s "
                "(8 clients, 4 threads, 1:9 set/get)."
                + (" `pause` includes vm_stop() (table 1e)." if pause else ""), "",
                "| epoch ms | workload | " + " | ".join(f"{lb} {k}" for lb in labels
                                                        for k in ("value", dname)) + " |",
                "|---:|---|" + "---:|" * (2 * len(labels))]
        for (e, wl, metric), rs in sorted(tg.items()):
            cells = []
            for lb in labels:
                sel = [r for r in rs if r["label"] == lb and r["value"] not in ("", None)]
                cells.append(f"{fmean(float(r['value']) for r in sel):,.1f}" if sel else "")
                cells.append(f"{fmean(float(r[dkey]) for r in sel) / 1000:.1f}" if sel else "")
            out.append(f"| {e} | {wl} ({metric}) | " + " | ".join(cells) + " |")
        out.append("")

    if per_cfg:
        out += ["## 2. Opportunity per checkpoint", "",
                "- **A (delta transfer)**: bytes if each section were sent as UNCHANGED / "
                "XBZRLE delta against the previous checkpoint / FULL, whichever is smallest "
                f"(+{FLAG_BYTES} flag byte per section). Encode cost is XBZRLE on every section.",
                "- **C (skip reset + load)**: load time of sections whose incoming bytes equal "
                "what the secondary itself would have saved just before the reset.", "",
                "| label | epoch ms | workload | ckpts | sections | full bytes | A bytes | A / full "
                "| unchanged sections | A encode µs | dev load µs | C matched sections "
                "| C skippable load µs | round-trip mismatches |",
                "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for (lb, e, wl), cs in sorted(per_cfg.items()):
            full, delta = fmean(c["full"] for c in cs), fmean(c["delta"] for c in cs)
            load, skip = fmean(c["load_us"] for c in cs), fmean(c["skip_load_us"] for c in cs)
            out.append(
                f"| {lb} | {e} | {wl} | {len(cs)} | {fmean(c['sections'] for c in cs):.0f} "
                f"| {full:,.0f} | {delta:,.0f} | {100 * delta / full:.1f}% "
                f"| {fmean(c['unchanged'] for c in cs):.1f} "
                f"| {fmean(c['encode_us'] for c in cs):.1f} | {load:,.0f} "
                f"| {fmean(c['self_match'] for c in cs):.1f} | {skip:,.0f} ({100 * skip / load:.0f}%) "
                f"| {fmean(c['roundtrip_bad'] for c in cs):.2f} |")
        out.append("")

    if rows:
        out += ["## 3. Per section (all configs pooled, sorted by load time)", "",
                "| section | bytes | unchanged | changed bytes | A bytes | encode µs "
                "| self match | round trip | load µs |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for r in rows:
            rt = r["roundtrip_pct"]
            rt = "skipped" if rt != rt else f"{rt:.0f}%"   # NaN: pre_save hook, not checked
            out.append(f"| {r['idstr']} | {r['len']:,.0f} | {r['unchanged_pct']:.0f}% "
                       f"| {r['diff_bytes']:,.1f} | {r['delta_bytes']:,.0f} | {r['encode_us']:.2f} "
                       f"| {r['self_match_pct']:.0f}% | {rt} "
                       f"| {r['load_us']:,.1f} |")
        out.append("")

    with open(os.path.join(results, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results")
