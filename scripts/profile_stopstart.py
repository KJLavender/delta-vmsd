#!/usr/bin/env python3
"""Where do vm_stop() and vm_start() spend their time during COLO checkpoints?

The primary's downtime trace starts after vm_stop_force_state() returns, so
the stop itself was never counted.  This runs one COLO pair with all fixes
at 5 ms checkpoints and collects:
  colo_checkpoint_primary_stopstart  stop / start time around the checkpoint
  vm_stop_timing                     pause vCPUs / notify / drain / flush
  vm_start_timing, vm_start_resume   prepare / notify / resume vCPUs
  vm_state_notify_handler            each VM state handler, by function

Handler pointers are turned into names with nm, using vm_state_notify's own
address in the same trace line as the base.

Run inside WSL as root with the build/flags in the environment.
"""
import argparse
import collections
import os
import re
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness"))
import colo  # noqa: E402
import measure  # noqa: E402

PATTERNS = ["colo_checkpoint_primary*", "colo_checkpoint_secondary_breakdown",
            "vm_stop_timing", "vm_start_timing", "vm_start_resume", "vm_state_notify_handler",
            "virtio_vmstate_change_timing", "virtio_ioeventfd_stop_timing",
            "memory_region_commit_timing", "kvm_vm_ioctl_timing", "virtio_blk_stop_timing"]
KVM_IOCTLS = {0x4040ae79: "KVM_IOEVENTFD", 0x4020ae76: "KVM_IRQFD", 0x4008ae6a: "KVM_SET_GSI_ROUTING",
              0x4020ae46: "KVM_SET_USER_MEMORY_REGION", 0x40a0ae49: "KVM_SET_USER_MEMORY_REGION2",
              0x4020aea5: "KVM_SIGNAL_MSI", 0x8030ae7c: "KVM_GET_CLOCK", 0x4030ae7b: "KVM_SET_CLOCK",
              0xc008ae67: "KVM_IRQ_LINE_STATUS", 0x4010ae42: "KVM_GET_DIRTY_LOG",
              0xc018aec0: "KVM_CLEAR_DIRTY_LOG"}
NUM = r"(-?\d+)"
RX = {
    "stopstart": re.compile(rf"colo_checkpoint_primary_stopstart stop_us={NUM} start_us={NUM}"),
    "down": re.compile(rf"colo_checkpoint_primary vmsd_bytes=\d+ save_us=-?\d+ downtime_us={NUM}"),
    "stop": re.compile(rf"vm_stop_timing pause_ns={NUM} notify_ns={NUM} drain_ns={NUM} "
                       rf"flush_ns={NUM}"),
    "start": re.compile(rf"vm_start_timing prep_ns={NUM} notify_ns={NUM}"),
    "resume": re.compile(rf"vm_start_resume ns={NUM}"),
    "handler": re.compile(r"vm_state_notify_handler running=(\d) cb=(0x[0-9a-f]+) "
                          r"base=(0x[0-9a-f]+) ns=(-?\d+)"),
    "virtio": re.compile(rf"virtio_vmstate_change_timing (\S+) running=(\d) bus_ns={NUM} "
                         rf"status_ns={NUM}"),
    "ioefd_stop": re.compile(rf"virtio_ioeventfd_stop_timing (\S+) commit_ns={NUM} "
                             rf"cleanup_ns={NUM}"),
    "commit": re.compile(rf"memory_region_commit_timing full=(\d) ns={NUM}"),
    "ioctl": re.compile(rf"kvm_vm_ioctl_timing type=(0x[0-9a-f]+) ns={NUM}"),
    "blkstop": re.compile(rf"virtio_blk_stop_timing detach_ns={NUM} notifiers_ns={NUM} "
                          rf"drain_ns={NUM} aio_ctx_ns={NUM} guest_notifiers_ns={NUM}"),
}


def symbols(binary):
    out = subprocess.run(["nm", binary], capture_output=True, text=True, check=True).stdout
    addr = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] in "tT":
            addr[int(parts[0], 16)] = parts[2]
    return addr


def mean(xs):
    return statistics.fmean(xs) if xs else float("nan")


def report(role, lines, syms, base_sym):
    out = [f"### {role}"]
    get = lambda k: [m.groups() for m in map(RX[k].search, lines) if m]  # noqa: E731
    ss = get("stopstart")
    if ss:
        down = [int(d) for (d,) in get("down")]
        out.append(f"checkpoints {len(ss)}: measured downtime {mean(down):.0f} us, "
                   f"stop {mean([int(a) for a, _ in ss]):.0f} us, "
                   f"start {mean([int(b) for _, b in ss]):.0f} us")
    st = get("stop")
    if st:
        cols = ["pause vCPUs", "notify", "drain", "flush"]
        out.append("vm_stop: " + ", ".join(
            f"{c} {mean([int(x[i]) for x in st]) / 1000:.0f} us" for i, c in enumerate(cols)))
    sa, rs = get("start"), get("resume")
    if sa:
        out.append(f"vm_start: prepare {mean([int(a) for a, _ in sa]) / 1000:.0f} us, "
                   f"notify {mean([int(b) for _, b in sa]) / 1000:.0f} us, "
                   f"resume vCPUs {mean([int(r) for (r,) in rs]) / 1000:.0f} us")
    per = collections.defaultdict(list)
    for running, cb, base, ns in get("handler"):
        off = int(cb, 16) - int(base, 16) + base_sym
        per[(int(running), syms.get(off, cb))].append(int(ns))
    for running in (0, 1):
        rows = sorted(((mean(v), k[1], len(v)) for k, v in per.items() if k[0] == running),
                      reverse=True)
        if rows:
            out.append(f"handlers on {'start' if running else 'stop'} (mean us, top 8 of "
                       f"{len(rows)}):")
            out += [f"  {m / 1000:8.1f}  {name}  (n={n})" for m, name, n in rows[:8]]
    vt = collections.defaultdict(list)
    for name, running, bus, status in get("virtio"):
        vt[(name, int(running))].append((int(bus), int(status)))
    for (name, running), v in sorted(vt.items()):
        out.append(f"virtio {name} on {'start' if running else 'stop'}: ioeventfd "
                   f"{mean([b for b, _ in v]) / 1000:.0f} us, set_status "
                   f"{mean([s for _, s in v]) / 1000:.0f} us (n={len(v)})")
    ist = collections.defaultdict(list)
    for name, commit, cleanup in get("ioefd_stop"):
        ist[name].append((int(commit), int(cleanup)))
    for name, v in sorted(ist.items()):
        out.append(f"ioeventfd stop {name}: KVM update {mean([c for c, _ in v]) / 1000:.0f} us, "
                   f"cleanup {mean([c for _, c in v]) / 1000:.0f} us (n={len(v)})")
    cm = collections.defaultdict(list)
    for full, ns in get("commit"):
        cm[int(full)].append(int(ns))
    for full, v in sorted(cm.items()):
        out.append(f"memory commits ({'flat view rebuild' if full else 'ioeventfds only'}): "
                   f"mean {mean(v) / 1000:.0f} us, n={len(v)}")
    bs = get("blkstop")
    if bs:
        cols = ["detach", "KVM ioeventfd", "blk_drain", "aio context", "guest notifiers (irqfd)"]
        out.append("virtio-blk stop: " + ", ".join(
            f"{c} {mean([int(x[i]) for x in bs]) / 1000:.0f} us" for i, c in enumerate(cols)))
    nck = max(len(st), 1)
    io = collections.defaultdict(list)
    for t, ns in get("ioctl"):
        io[int(t, 16)].append(int(ns))
    rows = sorted(((sum(v) / nck, t, v) for t, v in io.items()), reverse=True)
    if rows:
        out.append(f"KVM VM ioctls per checkpoint (over {nck} stops):")
        out += [f"  {tot / 1000:8.1f} us  {KVM_IOCTLS.get(t, hex(t))}: {len(v) / nck:.1f} calls, "
                f"{mean(v) / 1000:.1f} us each" for tot, t, v in rows[:8]]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workloads", default="idle,memtier8")
    ap.add_argument("--duration", type=int, default=20)
    ap.add_argument("--delay", type=int, default=5)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    binary = os.path.join(os.environ["QEMU_BUILD"], "qemu-system-x86_64")
    syms = symbols(binary)
    base_sym = next(a for a, n in syms.items() if n == "vm_state_notify")
    colo.up(delay=100)
    p = colo.qmp("primary")
    p.cmd("migrate-set-parameters", {"x-checkpoint-delay": args.delay})
    p.close()
    time.sleep(3)
    text = [f"# vm_stop / vm_start profile ({args.delay} ms checkpoints)", ""]
    for wl in args.workloads.split(","):
        _, _, lines = measure.trace_window(PATTERNS,
                                           lambda: measure.run_workload(wl, args.duration))
        text.append(f"## {wl}")
        for role in ("primary", "secondary"):
            text.append(report(role, lines[role], syms, base_sym))
        text.append("")
    colo.down()
    with open(args.out, "w") as f:
        f.write("\n".join(text) + "\n")
    print("\n".join(text))


if __name__ == "__main__":
    main()
