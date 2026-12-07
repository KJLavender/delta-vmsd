#!/usr/bin/env python3
"""Fail over at random moments while the guest writes to disk at 5 ms checkpoints.

With QEMU_COLO_EARLY_RESUME=1 the primary already runs (and writes to the
secondary's disk over NBD) while the secondary is still loading the last
checkpoint.  If any of those writes reached the secondary's disk before its
disk checkpoint, the secondary would take over with disk contents its memory
knows nothing about.  At 5 ms checkpoints the secondary is loading for about a
third of the time, so random failovers land in that window often.

Each round: start COLO, run a writer in the guest, kill the primary after a
random delay, let the secondary take over, then check every block.  With
--kill secondary the primary continues alone instead; then the check mostly
shows that the primary's devices still work after the failover.  The
writer writes 1024 blocks in turn with O_DIRECT | O_DSYNC.  Each block holds
"<seq> <time_ns> <random>", which the secondary would not produce again when
it re-executes.  Before and after each write it appends a line to a log in
/dev/shm, which lives in guest RAM and so is rolled back with the checkpoint.
A block on disk must hold the last value logged as done for it, or the value
logged as started after that.

Run inside WSL as root with the build/flags in the environment, e.g.
    QEMU_COLO_EARLY_RESUME=1 ... python3 failover_test.py --label early --rounds 10
"""
import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness"))
import colo  # noqa: E402

BLOCKS = 1024

WRITER = r'''
import mmap, os, time
BLOCKS = %d
fd = os.open("/root/fo.dat", os.O_RDWR | os.O_DIRECT | os.O_DSYNC)
buf = mmap.mmap(-1, 4096)
log = open("/dev/shm/fo.log", "a", buffering=1)
i = 0
while not os.path.exists("/root/fo.stop"):
    i += 1
    b = i %% BLOCKS
    v = "%%d %%d %%s" %% (i, time.time_ns(), os.urandom(8).hex())
    log.write("S %%d %%s\n" %% (b, v))
    buf.seek(0)
    buf.write(v.encode().ljust(4096, b" "))
    os.pwrite(fd, buf, b * 4096)
    log.write("D %%d %%s\n" %% (b, v))
''' % BLOCKS

CHECK = r'''
import mmap, os
BLOCKS = %d
done, started = {}, {}
for line in open("/dev/shm/fo.log"):
    parts = line.split()
    if len(parts) != 5:
        continue                        # last line cut short
    kind, b, v = parts[0], int(parts[1]), " ".join(parts[2:])
    if kind == "S":
        started[b] = v
    else:
        done[b] = v
        started.pop(b, None)
fd = os.open("/root/fo.dat", os.O_RDONLY | os.O_DIRECT)
buf = mmap.mmap(-1, 4096)
bad = 0
for b in range(BLOCKS):
    os.preadv(fd, [buf], b * 4096)
    got = bytes(buf).rstrip(b" \0").decode(errors="replace")
    ok = {done.get(b, ""), started.get(b, done.get(b, ""))}
    if got not in ok:
        bad += 1
        if bad <= 5:
            print("BAD block %%d disk=%%r done=%%r started=%%r" %% (b, got, done.get(b), started.get(b)))
writes = sum(1 for _ in open("/dev/shm/fo.log")) // 2
print("blocks=%%d bad=%%d writes=%%d" %% (BLOCKS, bad, writes))
''' % BLOCKS

ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    colo.log(f"{'PASS' if cond else 'FAIL'} {name} {detail}")


def put(path, text):
    colo.ssh(f"cat > {path} <<'PYEOF'\n{text}\nPYEOF")


def failover_primary():
    """The secondary died: drop the replication pieces and continue on the
    primary (docs/system/qemu-colo.rst, "Primary Failover")."""
    p = colo.qmp("primary")
    p.cmd("x-blockdev-change", {"parent": "colo-disk0", "child": "children.1"})
    p.cmd("blockdev-del", {"node-name": "nbd0"})
    for obj in ("comp0", "iothread1", "m0", "redire0", "redire1"):
        p.cmd("object-del", {"id": obj})
    p.cmd("x-colo-lost-heartbeat")
    deadline = time.time() + 30
    while True:
        st = p.cmd("query-status")["status"]
        mode = p.cmd("query-colo-status")["mode"]
        if st == "running" and mode == "none":
            break
        if time.time() > deadline:
            raise RuntimeError(f"primary did not continue: {st} {mode}")
        time.sleep(0.2)
    colo.log(f"primary continues alone: status={st}")
    p.close()


def log_lines():
    out = colo.ssh("wc -l < /dev/shm/fo.log", check=False).strip()
    return int(out) if out.isdigit() else -1


def one_round(n, delay, victim):
    colo.up(delay=100)
    colo.ssh("rm -f /root/fo.stop /dev/shm/fo.log && "
             f"dd if=/dev/zero of=/root/fo.dat bs=4096 count={BLOCKS} conv=fsync status=none")
    put("/root/fo_writer.py", WRITER)
    put("/root/fo_check.py", CHECK)
    p = colo.qmp("primary")
    p.cmd("migrate-set-parameters", {"x-checkpoint-delay": delay})
    p.close()
    colo.ssh("nohup python3 /root/fo_writer.py > /root/fo_writer.out 2>&1 &")
    wait = random.uniform(5, 15)
    time.sleep(wait)
    colo.log(f"round {n}: killing {victim} after {wait:.1f} s of writes")
    colo.kill(victim)
    if victim == "primary":
        colo.failover_secondary()
    else:
        failover_primary()
    # the writer must keep going on the survivor (its virtqueues work)
    before = log_lines()
    time.sleep(3)
    after = log_lines()
    check(f"round {n}: guest keeps writing after failover", after > before >= 0,
          f"log lines {before} -> {after}")
    colo.ssh("touch /root/fo.stop")
    deadline = time.time() + 30
    while time.time() < deadline and colo.ssh("pgrep -f fo_writer.py", check=False).strip():
        time.sleep(0.5)
    err = colo.ssh("cat /root/fo_writer.out", check=False).strip()
    out = colo.ssh("python3 /root/fo_check.py", timeout=120, check=False).strip()
    for line in out.splitlines()[:-1]:
        colo.log(f"round {n}: {line}")
    last = out.splitlines()[-1] if out else "no output"
    check(f"round {n}: every block matches the guest's own log", last.startswith("blocks=")
          and " bad=0 " in last and not err, f"{last} {err[:200]}")
    fio = colo.ssh("fio --name=f --filename=/root/post.dat --size=32M --rw=randwrite --bs=4k "
                   "--ioengine=libaio --direct=1 --verify=crc32c --verify_fatal=1 "
                   "| grep -c 'err= 0'", timeout=200, check=False).strip()
    check(f"round {n}: fio write+verify after failover", fio == "1", fio)
    colo.down()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--delay", type=int, default=5, help="x-checkpoint-delay in ms")
    ap.add_argument("--kill", choices=["primary", "secondary"], default="primary",
                    help="which side dies; the other one takes over")
    args = ap.parse_args()
    flags = " ".join(f"{k}={v}" for k, v in sorted(os.environ.items()) if k.startswith("QEMU_COLO")
                     or k.startswith("QEMU_REPL"))
    colo.log(f"failover test {args.label}: kill {args.kill}, {flags}")
    for n in range(1, args.rounds + 1):
        try:
            one_round(n, args.delay, args.kill)
        except Exception as e:      # a round that breaks is a failure, keep going
            check(f"round {n}: completed", False, repr(e)[:300])
            colo.down()
    colo.log(f"FAILOVER {args.label} " + ("PASSED" if ok else "FAILED"))


if __name__ == "__main__":
    main()
