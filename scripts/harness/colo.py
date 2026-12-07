#!/usr/bin/env python3
"""Single-host QEMU COLO harness.

Primary listens on 127.0.0.1, secondary on 127.0.0.2, as in
docs/system/qemu-colo.rst.  Both guests use virtio-net + virtio-blk so every
checkpoint goes through virtio_save()/virtio_load().

Run inside WSL as root:
    python3 colo.py up [--delay MS] [--extra SPEC]
    python3 colo.py status
    python3 colo.py failover-secondary     # after the primary died
    python3 colo.py down
    python3 colo.py test-phase1            # full Phase 1 acceptance test
"""
import argparse
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time

QEMU_BUILD = os.environ.get("QEMU_BUILD", "/root/colo/qemu/build")
IMG = os.environ.get("COLO_IMG", "/root/colo/img/golden.qcow2")
RUN = os.environ.get("COLO_RUN", "/root/colo/run")
SHM = "/dev/shm/colo"
MACHINE = os.environ.get("COLO_MACHINE", "pc")
CPU = os.environ.get("COLO_CPU", "qemu64,kvmclock=on")
MEM = os.environ.get("COLO_MEM", "1G")
GUEST_IP = "192.168.100.10"
MAC = "52:54:00:12:34:56"
SSH = ["ssh", "-q", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", f"root@{GUEST_IP}"]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


class QMP:
    def __init__(self, path, timeout=30):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.connect(path)
                break
            except OSError:
                self.sock.close()
                if time.time() > deadline:
                    raise
                time.sleep(0.1)
        self.sock.settimeout(60)
        self.rfile = self.sock.makefile("rb")
        self.events = []
        self._read()
        self.cmd("qmp_capabilities")

    def _read(self):
        line = self.rfile.readline()
        if not line:
            raise EOFError("QMP connection closed")
        return json.loads(line)

    def cmd(self, execute, args=None):
        msg = {"execute": execute}
        if args is not None:
            msg["arguments"] = args
        self.sock.sendall(json.dumps(msg).encode() + b"\n")
        while True:
            r = self._read()
            if "event" in r:
                self.events.append(r)
                continue
            if "error" in r:
                raise RuntimeError(f"{execute}: {r['error']['desc']}")
            return r.get("return")

    def close(self):
        # QEMU serves one QMP client at a time; the makefile() reader keeps the
        # fd open, so both must be closed before the next connection.
        self.rfile.close()
        self.sock.close()


def qmp(name):
    return QMP(f"{RUN}/{name}.qmp")


def run(cmd, check=True, **kw):
    return subprocess.run(cmd, check=check, text=True, capture_output=True, **kw)


def ssh(cmd, timeout=30, check=True):
    r = subprocess.run(SSH + [cmd], text=True, capture_output=True, timeout=timeout)
    if check and r.returncode:
        raise RuntimeError(f"ssh {cmd!r} failed: {r.returncode} {r.stderr.strip()}")
    return r.stdout


def wait_ssh(timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if subprocess.run(SSH + ["true"], timeout=10).returncode == 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        time.sleep(1)
    raise TimeoutError("guest ssh not reachable")


# ---------------------------------------------------------------- host setup

def ensure_net(queues):
    if run(["ip", "link", "show", "br0"], check=False).returncode:
        run(["ip", "link", "add", "br0", "type", "bridge"])
        run(["ip", "addr", "add", "192.168.100.1/24", "dev", "br0"])
    run(["ip", "link", "set", "br0", "up"])
    for tap in ("tapP", "tapS"):
        info = run(["ip", "-d", "link", "show", tap], check=False)
        if info.returncode == 0 and "multi_queue" in info.stdout:
            run(["ip", "link", "del", tap])
            info = None
        if info is None or info.returncode:
            run(["ip", "tuntap", "add", "dev", tap, "mode", "tap"])
            run(["ip", "link", "set", tap, "master", "br0"])
        run(["ip", "link", "set", tap, "up"])
    # COLO net filters reject multiqueue netdevs ("multiqueue is not supported"),
    # so the multiqueue NIC sits on its own unbridged taps, outside the filters.
    if queues > 1:
        for tap in ("tapP2", "tapS2"):
            if run(["ip", "link", "show", tap], check=False).returncode:
                run(["ip", "tuntap", "add", "dev", tap, "mode", "tap", "multi_queue"])
            run(["ip", "link", "set", tap, "up"])


def extra_devices(spec):
    """spec: comma list like 'serial,rng,balloon,scsi' or 'serial*3,rng*2'."""
    args = []
    if not spec:
        return args
    n = 0
    for item in spec.split(","):
        kind, _, count = item.partition("*")
        for _ in range(int(count or 1)):
            n += 1
            if kind == "serial":
                args += ["-device", f"virtio-serial-pci,id=vser{n}"]
            elif kind == "rng":
                args += ["-object", f"rng-random,id=rng{n},filename=/dev/urandom",
                         "-device", f"virtio-rng-pci,rng=rng{n},id=vrng{n}"]
            elif kind == "balloon":
                args += ["-device", f"virtio-balloon-pci,id=vbal{n}"]
            elif kind == "scsi":
                args += ["-device", f"virtio-scsi-pci,id=vscsi{n}"]
            else:
                raise ValueError(f"unknown device kind {kind}")
    return args


def vm_cmd(role, cfg):
    tap = "tapP" if role == "primary" else "tapS"
    q = cfg["queues"]
    netdev = f"tap,id=hn0,ifname={tap},script=no,downscript=no,vhost=off"
    nic = f"virtio-net-pci,id=e0,netdev=hn0,mac={MAC}"
    if cfg.get("nic_props"):
        nic += "," + cfg["nic_props"]
    cmd = [f"{QEMU_BUILD}/qemu-system-x86_64", "-enable-kvm",
           "-machine", cfg["machine"], "-cpu", CPU, "-m", MEM, "-smp", "1",
           "-name", role, "-display", "none",
           "-serial", f"file:{RUN}/{role}-serial.log",
           "-qmp", f"unix:{RUN}/{role}.qmp,server=on,wait=off",
           "-pidfile", f"{RUN}/{role}.pid", "-daemonize",
           # -trace turns on LOG_TRACE so events enabled later via QMP reach the log
           "-D", f"{RUN}/{role}-trace.log", "-trace", "colo_failover_set_state",
           "-netdev", netdev, "-device", nic]
    blk = "virtio-blk-pci,drive=colo-disk0,id=vd0"
    if cfg.get("blk_props"):
        blk += "," + cfg["blk_props"]
    if role == "primary":
        cmd += [
            "-chardev", "socket,id=mirror0,host=0.0.0.0,port=9003,server=on,wait=off",
            "-chardev", "socket,id=compare1,host=0.0.0.0,port=9004,server=on,wait=on",
            "-chardev", "socket,id=compare0,host=127.0.0.1,port=9001,server=on,wait=off",
            "-chardev", "socket,id=compare0-0,host=127.0.0.1,port=9001",
            "-chardev", "socket,id=compare_out,host=127.0.0.1,port=9005,server=on,wait=off",
            "-chardev", "socket,id=compare_out0,host=127.0.0.1,port=9005",
            "-object", "filter-mirror,id=m0,netdev=hn0,queue=tx,outdev=mirror0",
            "-object", "filter-redirector,netdev=hn0,id=redire0,queue=rx,indev=compare_out",
            "-object", "filter-redirector,netdev=hn0,id=redire1,queue=rx,outdev=compare0",
            "-object", "iothread,id=iothread1",
            "-object", "colo-compare,id=comp0,primary_in=compare0-0,secondary_in=compare1,"
                       "outdev=compare_out0,iothread=iothread1",
            "-drive", "if=none,id=colo-disk0,driver=quorum,read-pattern=fifo,vote-threshold=1,"
                      f"children.0.file.filename={RUN}/primary.qcow2,children.0.driver=qcow2",
            "-device", blk, "-S"]
    else:
        cmd += [
            "-chardev", "socket,id=red0,host=127.0.0.1,port=9003,reconnect-ms=1000",
            "-chardev", "socket,id=red1,host=127.0.0.1,port=9004,reconnect-ms=1000",
            "-object", "filter-redirector,id=f1,netdev=hn0,queue=tx,indev=red0",
            "-object", "filter-redirector,id=f2,netdev=hn0,queue=rx,outdev=red1",
            "-object", "filter-rewriter,id=rew0,netdev=hn0,queue=all",
            "-drive", f"if=none,id=parent0,file.filename={RUN}/secondary.qcow2,driver=qcow2",
            "-drive", "if=none,id=childs0,driver=replication,mode=secondary,file.driver=qcow2,"
                      f"top-id=colo-disk0,file.file.filename={SHM}/secondary-active.qcow2,"
                      f"file.backing.driver=qcow2,file.backing.file.filename={SHM}/secondary-hidden.qcow2,"
                      "file.backing.backing=parent0",
            "-drive", "if=none,id=colo-disk0,driver=quorum,read-pattern=fifo,vote-threshold=1,"
                      "children.0=childs0",
            "-device", blk, "-incoming", "tcp:0.0.0.0:9998"]
    if q > 1:
        cmd += ["-netdev", f"tap,id=hn1,ifname={tap}2,script=no,downscript=no,vhost=off,queues={q}",
                "-device", f"virtio-net-pci,id=e1,netdev=hn1,mac=52:54:00:12:34:57,mq=on,"
                           f"vectors={2 * q + 2}"]
    cmd += extra_devices(cfg.get("extra"))
    # extra QEMU arguments for the secondary only, e.g.
    # COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off"
    if role == "secondary" and os.environ.get("COLO_SEC_ARGS"):
        cmd += shlex.split(os.environ["COLO_SEC_ARGS"])
    return cmd


def pid_of(role):
    try:
        with open(f"{RUN}/{role}.pid") as f:
            pid = int(f.read())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def kill(role, sig=signal.SIGKILL):
    pid = pid_of(role)
    if pid:
        os.kill(pid, sig)
        for _ in range(50):
            if pid_of(role) is None:
                break
            time.sleep(0.1)


def down():
    for role in ("primary", "secondary"):
        kill(role)
    log("both VMs stopped")


# ---------------------------------------------------------------- COLO setup

def save_cfg(cfg):
    with open(f"{RUN}/cfg.json", "w") as f:
        json.dump(cfg, f)


def load_cfg():
    with open(f"{RUN}/cfg.json") as f:
        return json.load(f)


def up(delay=None, extra=None, queues=1, machine=MACHINE, nic_props=None, blk_props=None,
       wait_guest=True, sec_build=None):
    """Start secondary + primary and enter COLO state.

    sec_build lets the secondary run a different QEMU build (cross-version test).
    """
    global QEMU_BUILD
    down()
    os.makedirs(RUN, exist_ok=True)
    os.makedirs(SHM, exist_ok=True)
    for f in os.listdir(RUN):
        if f.endswith((".log", ".qcow2")):
            os.remove(os.path.join(RUN, f))
    ensure_net(queues)
    img = f"{QEMU_BUILD}/qemu-img"
    for name in ("primary", "secondary"):
        run([img, "create", "-q", "-f", "qcow2", "-b", IMG, "-F", "qcow2", f"{RUN}/{name}.qcow2"])
    for name in ("secondary-active", "secondary-hidden"):
        run([img, "create", "-q", "-f", "qcow2", f"{SHM}/{name}.qcow2", "10G"])

    cfg = {"extra": extra, "queues": queues, "machine": machine,
           "nic_props": nic_props, "blk_props": blk_props}
    save_cfg(cfg)

    pri_build = QEMU_BUILD
    if sec_build:
        QEMU_BUILD = sec_build
    sec_cmd = vm_cmd("secondary", cfg)
    QEMU_BUILD = pri_build
    with open(f"{RUN}/cmdline.txt", "w") as f:
        f.write(shlex.join(sec_cmd) + "\n")
    run(sec_cmd)
    s = qmp("secondary")
    caps = [{"capability": "return-path", "state": True}, {"capability": "x-colo", "state": True}]
    s.cmd("migrate-set-capabilities", {"capabilities": caps})
    s.cmd("nbd-server-start", {"addr": {"type": "inet", "data": {"host": "0.0.0.0", "port": "9999"}}})
    s.cmd("nbd-server-add", {"device": "parent0", "writable": True})
    log("secondary ready")

    # primary blocks on compare1 (wait=on) until the secondary connects red1
    pri_cmd = vm_cmd("primary", cfg)
    with open(f"{RUN}/cmdline.txt", "a") as f:
        f.write(shlex.join(pri_cmd) + "\n")
    run(pri_cmd)
    p = qmp("primary")
    p.cmd("blockdev-add", {"driver": "nbd", "node-name": "nbd0",
                           "server": {"type": "inet", "host": "127.0.0.2", "port": "9999"},
                           "export": "parent0", "detect-zeroes": "on"})
    p.cmd("x-blockdev-change", {"parent": "colo-disk0", "node": "nbd0"})
    p.cmd("migrate-set-capabilities", {"capabilities": caps})
    if delay is not None:
        p.cmd("migrate-set-parameters", {"x-checkpoint-delay": delay})
    p.cmd("migrate", {"uri": "tcp:127.0.0.2:9998"})
    deadline = time.time() + 120
    while True:
        st = p.cmd("query-migrate").get("status")
        if st == "colo":
            break
        if st in ("failed", "cancelled") or time.time() > deadline:
            raise RuntimeError(f"migration status {st}")
        time.sleep(0.5)
    log(f"COLO running (primary migrate status={st}, secondary={s.cmd('query-colo-status')})")
    p.close()
    s.close()
    if wait_guest:
        wait_ssh()
        log("guest reachable over ssh")
        quiet_guest()


def quiet_guest():
    """Stop the guest's automatic updates for this run.

    The guest boots from an image with an old clock, so apt-daily-upgrade
    thinks it missed its slot and runs a few minutes after boot.  Upgrading
    packages re-executes systemd and restarts services such as redis-server,
    which drops client connections in the middle of a measurement.  Masking
    survives guest reboots; it only changes this run's overlay, not the
    golden image.
    """
    ssh("systemctl mask --now apt-daily.timer apt-daily-upgrade.timer apt-daily.service "
        "apt-daily-upgrade.service unattended-upgrades.service; "
        "pkill -f unattended-upgrade; true", timeout=60, check=False)
    state = ssh("systemctl is-enabled apt-daily.timer apt-daily-upgrade.timer",
                check=False).split()
    log(f"guest auto-updates: {' '.join(state) or 'unknown'}")


def status():
    for role in ("primary", "secondary"):
        if not pid_of(role):
            print(f"{role}: not running")
            continue
        c = qmp(role)
        print(f"{role}: run={c.cmd('query-status')['status']} colo={c.cmd('query-colo-status')} "
              f"migrate={c.cmd('query-migrate').get('status')}")
        c.close()


def failover_secondary():
    s = qmp("secondary")
    s.cmd("nbd-server-stop")
    s.cmd("x-colo-lost-heartbeat")
    for obj in ("f2", "f1"):
        s.cmd("object-del", {"id": obj})
    for chardev in ("red1", "red0"):
        s.cmd("chardev-remove", {"id": chardev})
    deadline = time.time() + 30
    while True:
        st = s.cmd("query-status")["status"]
        colo = s.cmd("query-colo-status")
        if st == "running" and colo["mode"] == "none":
            break
        if time.time() > deadline:
            raise RuntimeError(f"secondary did not take over: {st} {colo}")
        time.sleep(0.2)
    log(f"secondary took over: status={st} colo={colo}")
    s.close()


def trace(role, pattern, enable=True):
    c = qmp(role)
    c.cmd("trace-event-set-state", {"name": pattern, "enable": enable})
    c.close()


def count_checkpoints(seconds):
    """Count COLO checkpoints by tracing the primary's checkpoint-request messages."""
    path = f"{RUN}/primary-trace.log"
    start = os.path.getsize(path) if os.path.exists(path) else 0
    trace("primary", "colo_send_message")
    time.sleep(seconds)
    trace("primary", "colo_send_message", False)
    with open(path) as f:
        f.seek(start)
        return sum("checkpoint-request" in line for line in f)


# ---------------------------------------------------------------- Phase 1 test

def test_phase1():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        log(f"{'PASS' if cond else 'FAIL'} {name} {detail}")

    up(delay=1000)
    drivers = ssh("readlink /sys/class/net/eth0/device/driver; readlink /sys/block/vda/device/driver")
    check("guest uses virtio-net + virtio-blk",
          "virtio_net" in drivers and "virtio_blk" in drivers, drivers.split())
    n = count_checkpoints(10)
    check("periodic checkpoints (delay=1000ms, 10s)", n >= 5, f"count={n}")

    loss = run(["ping", "-c", "20", "-i", "0.2", "-q", GUEST_IP], check=False).stdout
    check("ping guest under COLO", " 0% packet loss" in loss, loss.strip().splitlines()[-2])
    check("redis under COLO", ssh("redis-cli set colo-key before-failover") .strip() == "OK")
    http = run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", f"http://{GUEST_IP}/"],
               check=False).stdout
    check("apache under COLO", http == "200", http)
    token = str(time.time())
    ssh(f"echo {token} > /root/marker; sync")
    time.sleep(3)  # let at least one checkpoint pick up the write

    log("killing primary")
    kill("primary")
    failover_secondary()
    time.sleep(1)
    loss = run(["ping", "-c", "10", "-i", "0.2", "-q", GUEST_IP], check=False).stdout
    check("ping guest after failover", " 0% packet loss" in loss, loss.strip().splitlines()[-2])
    check("marker file survived failover", ssh("cat /root/marker").strip() == token)
    check("redis key survived failover", ssh("redis-cli get colo-key").strip() == "before-failover")
    http = run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", f"http://{GUEST_IP}/"],
               check=False).stdout
    check("apache after failover", http == "200", http)
    check("disk I/O after failover",
          ssh("dd if=/dev/urandom of=/root/t bs=1M count=32 conv=fsync status=none && "
              "sha256sum /root/t | cut -c1-16") != "")
    down()
    log("PHASE 1 " + ("PASSED" if ok else "FAILED"))
    return ok


def soak(minutes, delay=100, extra="serial,rng,balloon,scsi"):
    """Keep COLO running under mixed load for `minutes`, then fail over."""
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        log(f"{'PASS' if cond else 'FAIL'} {name} {detail}")

    up(delay=delay, extra=extra)
    ssh("redis-cli set soak-key alive")
    end = time.time() + minutes * 60
    cycle = 0
    ckpts = 0
    while time.time() < end:
        cycle += 1
        n = count_checkpoints(5)
        ckpts += n
        r = subprocess.run(["memtier_benchmark", "-s", GUEST_IP, "-p", "6379", "-P", "redis",
                            "-c", "8", "-t", "4", "--ratio=1:9", "--test-time=30",
                            "--key-maximum=100000", "--hide-histogram"],
                           capture_output=True, text=True, timeout=200)
        mt = r.returncode == 0
        if not mt:
            lines = (r.stderr + "\n" + r.stdout).splitlines()
            errs = [l.strip() for l in lines
                    if any(w in l.lower() for w in ("error", "fail", "refused", "reset",
                                                    "timeout", "timed out", "closed", "abort"))]
            log(f"memtier exit {r.returncode}: {' | '.join(errs[:6]) or ' | '.join(lines[-3:])}")
        r = subprocess.run(["ab", "-r", "-q", "-c", "100", "-t", "20", "-n", "100000000",
                            f"http://{GUEST_IP}/"], capture_output=True, text=True, timeout=200)
        abok = "Requests per second" in r.stdout
        fio = ssh("fio --name=s --filename=/root/soak.dat --size=64M --rw=randwrite --bs=4k "
                  "--ioengine=libaio --direct=1 --runtime=20 --time_based --verify=crc32c "
                  "--verify_backlog=128 --verify_fatal=1 | grep -c 'err= 0'", timeout=200,
                  check=False).strip()
        p, s = qmp("primary"), qmp("secondary")
        pm, sc = p.cmd("query-migrate").get("status"), s.cmd("query-colo-status")["mode"]
        p.close()
        s.close()
        healthy = mt and abok and fio == "1" and pm == "colo" and sc == "secondary" and n > 0
        ok &= healthy
        log(f"cycle {cycle}: {'ok' if healthy else 'PROBLEM'} ckpt/5s={n} memtier={mt} ab={abok} "
            f"fio={fio} primary={pm} secondary={sc} remaining={int(end - time.time())}s")
        if pm != "colo":
            break
    check(f"COLO stayed up for {minutes} min under load", ok, f"cycles={cycle}")
    digest = ssh("dd if=/dev/urandom of=/root/pre.bin bs=1M count=64 conv=fsync status=none && "
                 "sha256sum /root/pre.bin").split()[0]
    time.sleep(3)  # let a checkpoint commit the file
    kill("primary")
    failover_secondary()
    time.sleep(1)
    check("redis after failover", ssh("redis-cli get soak-key").strip() == "alive")
    check("file written before failover intact",
          ssh("sha256sum /root/pre.bin").split()[0] == digest)
    check("fio write+verify after failover",
          ssh("fio --name=f --filename=/root/post.dat --size=64M --rw=randwrite --bs=4k "
              "--ioengine=libaio --direct=1 --verify=crc32c --verify_fatal=1 | grep -c 'err= 0'",
              check=False).strip() == "1")
    http = run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", f"http://{GUEST_IP}/"],
               check=False).stdout
    check("apache after failover", http == "200", http)
    down()
    log("SOAK " + ("PASSED" if ok else "FAILED"))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["up", "down", "status", "failover-secondary", "test-phase1",
                                       "soak"])
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--delay", type=int)
    ap.add_argument("--extra")
    ap.add_argument("--queues", type=int, default=1)
    ap.add_argument("--machine", default=MACHINE)
    args = ap.parse_args()
    if args.action == "up":
        up(args.delay, args.extra, args.queues, args.machine)
    elif args.action == "down":
        down()
    elif args.action == "status":
        status()
    elif args.action == "failover-secondary":
        failover_secondary()
    elif args.action == "test-phase1":
        sys.exit(0 if test_phase1() else 1)
    elif args.action == "soak":
        sys.exit(0 if soak(args.minutes, args.delay or 100, args.extra or "serial,rng,balloon,scsi")
                 else 1)


if __name__ == "__main__":
    main()
