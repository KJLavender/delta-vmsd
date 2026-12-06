#!/usr/bin/env python3
"""Does QEMU_COLO_BATCH_MR=1 stay correct when the guest moves memory mappings?

With the batched transaction, device loads on the secondary see the memory
map from before the checkpoint reset.  This test makes the primary's guest
change its mappings between checkpoints and checks that COLO and the guest
stay healthy, then fails over and checks the guest on the secondary:

  reboot  firmware reprograms PCI BARs and PAM (BIOS shadow RAM), the vapic
          option ROM is set up again, VGA switches modes
  toggle  the guest flips the memory-space bit of the VGA device (00:02.0)
          every few ms, so its BAR is mapped and unmapped all the time

Run inside WSL as root with the build/flags in the environment, e.g.
    QEMU_COLO_NODELAY=1 QEMU_COLO_BATCH_MR=1 python3 risk_test.py --label batch
"""
import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness"))
import colo  # noqa: E402

ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    colo.log(f"{'PASS' if cond else 'FAIL'} {name} {detail}")


def colo_state():
    """(primary migrate status, secondary COLO mode), or None if a VM is gone."""
    if not colo.pid_of("primary") or not colo.pid_of("secondary"):
        return None
    p, s = colo.qmp("primary"), colo.qmp("secondary")
    try:
        return p.cmd("query-migrate").get("status"), s.cmd("query-colo-status")["mode"]
    finally:
        p.close()
        s.close()


def services(tag):
    token = f"{tag}-{time.time()}"
    active = colo.ssh("systemctl is-active redis-server apache2", check=False).split()
    colo.ssh(f"redis-cli set risk-{tag} {token}", check=False)
    redis = colo.ssh(f"redis-cli get risk-{tag}", check=False).strip() == token
    http = colo.run(["curl", "-s", "-m", "10", "-o", "/dev/null", "-w", "%{http_code}",
                     f"http://{colo.GUEST_IP}/"], check=False).stdout
    check(f"{tag}: services", active == ["active", "active"] and redis and http == "200",
          f"units={active} redis={redis} http={http}")
    return token


def fio_verify(tag, seconds=20):
    out = colo.ssh(f"fio --name=r --filename=/root/risk.dat --size=64M --rw=randwrite --bs=4k "
                   f"--ioengine=libaio --direct=1 --runtime={seconds} --time_based "
                   f"--verify=crc32c --verify_backlog=128 --verify_fatal=1 | grep -c 'err= 0'",
                   timeout=seconds + 120, check=False).strip()
    check(f"{tag}: fio write+verify", out == "1", out)


def still_colo(tag):
    st = colo_state()
    check(f"{tag}: COLO still running", st == ("colo", "secondary"), st)
    return st == ("colo", "secondary")


def set_delay(ms):
    p = colo.qmp("primary")
    p.cmd("migrate-set-parameters", {"x-checkpoint-delay": ms})
    p.close()
    colo.log(f"x-checkpoint-delay = {ms} ms")


def ssh_ok():
    try:
        return subprocess.run(colo.SSH + ["true"], capture_output=True, timeout=15).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def reboot(n):
    try:
        colo.ssh("systemctl reboot", check=False, timeout=15)
    except subprocess.TimeoutExpired:
        pass
    deadline = time.time() + 120          # wait until the guest is really down
    while time.time() < deadline and ssh_ok():
        time.sleep(1)
    t0 = time.time()
    colo.wait_ssh(timeout=400)
    colo.log(f"reboot {n}: guest back after {time.time() - t0:.0f} s")


def toggle(seconds):
    have = colo.ssh("command -v setpci", check=False).strip()
    if not have:
        check("toggle: setpci available in guest", False, "install pciutils")
        return
    flips = int(seconds / 0.01)
    # bit 1 of COMMAND = memory space enable; end with it set again.  The loop
    # writes its progress every 100 rounds, so a slow loop can be told apart
    # from a stuck guest.
    colo.ssh("rm -f /root/toggle.done /root/toggle.progress", check=False)
    start = time.time()
    colo.ssh(f"nohup bash -c 'for i in $(seq {flips}); do "
             f"setpci -s 00:02.0 COMMAND=0000:0002; sleep 0.005; "
             f"setpci -s 00:02.0 COMMAND=0002:0002; sleep 0.005; "
             f"[ $((i % 100)) = 0 ] && echo $i > /root/toggle.progress; done; "
             f"echo done > /root/toggle.done' > /dev/null 2>&1 &", check=False)
    fio_verify("toggle", seconds=seconds)
    done, last, last_change = False, None, time.time()
    while time.time() - start < 900:
        out = colo.ssh("cat /root/toggle.done /root/toggle.progress 2>/dev/null",
                       check=False).split()
        if "done" in out:
            done = True
            break
        if out and out[-1] != last:
            last, last_change = out[-1], time.time()
        elif time.time() - last_change > 60:
            break           # no progress for a minute: stuck
        time.sleep(2)
    colo.log(f"toggle: {'finished' if done else 'stopped at ' + str(last)} of {flips} rounds "
             f"after {time.time() - start:.0f} s")
    cmd = colo.ssh("setpci -s 00:02.0 COMMAND", check=False).strip()
    check("toggle: loop finished, VGA memory decode back on",
          done and cmd and int(cmd, 16) & 2, f"COMMAND={cmd}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--reboots", type=int, default=3)
    ap.add_argument("--toggle-seconds", type=int, default=60)
    ap.add_argument("--delay", type=int, default=100,
                    help="x-checkpoint-delay in ms for boot and reboots; a 20 ms delay "
                         "from power-on keeps this guest from booting in 3 minutes")
    ap.add_argument("--toggle-delay", type=int, default=20,
                    help="x-checkpoint-delay in ms while VGA memory decode is toggled")
    args = ap.parse_args()
    colo.log(f"risk test {args.label}: NODELAY={os.environ.get('QEMU_COLO_NODELAY')} "
             f"BATCH_MR={os.environ.get('QEMU_COLO_BATCH_MR')} build={colo.QEMU_BUILD}")

    colo.up(delay=args.delay)
    try:
        run_steps(args)
    except Exception as e:  # a hung guest or a dead VM ends the test as a failure
        check("test ran to the end", False, repr(e)[:200])
    colo.down()
    colo.log(f"RISK {args.label} " + ("PASSED" if ok else "FAILED"))
    sys.exit(0 if ok else 1)


def run_steps(args):
    colo.ssh("rm -f /root/toggle.done /root/risk.dat")
    before = services("start")
    fio_verify("start")

    for n in range(1, args.reboots + 1):
        reboot(n)
        if not still_colo(f"reboot {n}"):
            break
        services(f"reboot{n}")
        fio_verify(f"reboot {n}")

    if colo_state() == ("colo", "secondary"):
        set_delay(args.toggle_delay)
        toggle(args.toggle_seconds)
        still_colo("toggle")
        services("toggle")
        set_delay(args.delay)

    digest = colo.ssh("dd if=/dev/urandom of=/root/pre.bin bs=1M count=32 conv=fsync "
                      "status=none && sha256sum /root/pre.bin", check=False).split()
    time.sleep(3)  # let a checkpoint commit it
    colo.kill("primary")
    colo.failover_secondary()
    time.sleep(1)
    check("failover: redis key from before the reboots",
          colo.ssh("redis-cli get risk-start", check=False).strip() == before)
    check("failover: file written before failover intact",
          digest and colo.ssh("sha256sum /root/pre.bin", check=False).split()[:1] == digest[:1])
    services("failover")
    fio_verify("failover")


if __name__ == "__main__":
    main()
