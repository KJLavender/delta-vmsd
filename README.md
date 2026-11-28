# delta-vmsd

**English** | [繁體中文](README.zh-TW.md)

This repo measures where the time goes in each checkpoint of QEMU COLO, and tests ways to make checkpoints shorter. COLO is QEMU's fault tolerance mode: a primary VM and a secondary VM run side by side, and every few milliseconds the primary pauses, copies its changes to the secondary, and continues. The pause is the downtime the guest feels, so a shorter pause means a faster guest.

It follows up on my master's thesis (*Optimizing the Synchronization Mechanism of Virtual Devices to Reduce the Downtime of the NCU-MFTVM Virtual Machine*, NCU, 2025). The thesis made the device-state part of each checkpoint smaller. Device state is called VMSD in QEMU: the saved state of virtual devices such as the network card and the disk. The first idea here was to go further and send only the bytes of device state that changed since the last checkpoint. The measurements showed that this saves almost nothing, and that the real cost was somewhere else.

## What I found

Setup: one PC (Ryzen 7 9800X3D), Windows 11 + WSL2 with nested KVM, QEMU v11.1.3 with the thesis patch, primary and secondary on the same host. The guest is Ubuntu 24.04 with 1 vCPU, 1 GB RAM, virtio-net and virtio-blk.

Primary downtime per checkpoint, idle guest, 5 ms between checkpoints:

| Build | Downtime | Checkpoints in 30 s |
|---|---:|---:|
| Thesis patch | 44.2 ms | 557 |
| + no Nagle on the COLO channel | 11.5 ms | 1360 |
| + no Nagle + vapic fix | 9.7 ms | 1514 |

Throughput of the guest's services (mean of 2 runs):

| Checkpoint interval | Workload | Thesis patch | + no Nagle | + no Nagle + vapic fix |
|---|---|---:|---:|---:|
| 100 ms | Apache, requests/s | 822 | 1,520 | 1,593 |
| 100 ms | Redis (memtier), ops/s | 11,906 | 19,250 | 19,780 |
| 5 ms | Apache, requests/s | 2.5 | 208 | 237 |
| 5 ms | Redis (memtier), ops/s | 0.5 | 5,778 | 6,566 |

1. **The fixed 44 ms pause comes from TCP, not from device state.** COLO sends small control messages over the migration connection, and Nagle's algorithm is left on there (only multifd turns it off). The secondary sends "received" and, about 14 ms later, "loaded". The second message waits until the primary acknowledges the first, and Linux delays that ACK by up to 40 ms. That is why the pause stayed near 44 ms whatever the number of devices, the checkpoint interval or the thesis patch. Turning Nagle off (`TCP_NODELAY`) brings it down to 11.5 ms.
2. **After that fix, device state is the biggest part of the pause** (save 0.9 ms + load 3.8 ms, about 41%). That matches the thesis claim that device state matters most at short checkpoint intervals, but on COLO it only shows once the TCP problem is gone.
3. **Sending only changed bytes is not worth it.** About 30 of the 36 device sections do not change between checkpoints, so 73.5 KB per checkpoint would shrink to under 1 KB. But sending the full 73.5 KB takes under 0.1 ms, less than 1% of the pause.
4. **Reloading devices that did not change is worth skipping.** Before each load the secondary resets every device. For about 29 of the 36 sections, the incoming bytes are exactly what the secondary would have saved itself, and those sections take about 80% of the load time.
5. **One device was most of that load time.** On every load, the vapic device (`kvm-tpr-opt`) removed its ROM mapping and added the same mapping back, which costs two memory map rebuilds. Keeping the mapping when nothing moved cuts the secondary's device load from 4.1 ms to 2.1 ms, and the pause from 11.5 ms to 9.7 ms.

### Second round: one memory map update instead of 23

Looking at why reset and load were slow led to a more general fix. The reset unmaps every PCI device's memory windows (BARs), ROM aliases and ioeventfds, and the load maps them back, mostly at the same addresses. Each of those steps makes QEMU rebuild its memory map and update KVM: 10 times during the reset and 13 times during the load, on every checkpoint. Patch 0006 runs the reset, the RAM flush and the load inside one memory transaction, so QEMU applies only the net difference once at the end.

This round also turns off vmdesc, a JSON description of all devices that the primary builds on every checkpoint although COLO never sends it (`-machine pc,suppress-vmdesc=on`, no code change).

Same setup, idle guest, 5 ms between checkpoints. This round's control is a bit slower than the first round's, so compare within this table:

| Build | Downtime | Secondary reset | Secondary device load |
|---|---:|---:|---:|
| No Nagle | 13.0 ms | 2.6 ms | 4.1 ms |
| No Nagle + vapic fix + vmdesc off | 10.2 ms | 2.6 ms | 2.1 ms |
| No Nagle + one transaction | 6.6 ms | 0.6 ms | 0.8 ms |
| All of the above | 6.2 ms | 0.6 ms | 0.7 ms |

The one transaction takes about 0.12 ms to apply and covers most of what the vapic fix saved, because the vapic cost was this same memory map rebuild. With everything on, Redis (memtier) at 5 ms between checkpoints goes from 4,774 to 7,425 ops/s. Turning off vmdesc cuts the primary's device save from 0.97 ms to 0.61 ms.

The largest step left on the secondary is the disk replication checkpoint (about 2.2 ms).

Three 10-minute runs under load (Apache, Redis, fio with data verification), each followed by a failover, passed: vapic fix alone, no Nagle + vapic fix, and everything together.

## What is in the repo

| Path | Contents |
|---|---|
| `patches/` | QEMU changes on top of v11.1.3, apply with `git am` |
| `scripts/delta_study.py` | Starts a COLO pair, runs a workload, collects the timing traces |
| `scripts/analyze.py` | Turns the traces into `results/summary.md` and CSV files |
| `scripts/run_*.sh` | The runs behind the numbers above |
| `scripts/harness/` | `colo.py` (starts, stops and fails over the COLO pair) and `measure.py` (workloads) |
| `results/` | First round: summary tables, per-checkpoint CSV, soak test logs |
| `results/phase2/` | Second round (one transaction, vmdesc off) |

The patches:

| Patch | What it does |
|---|---|
| 0001 | Trace each checkpoint's device-state size, save/load time and downtime |
| 0002 | Thesis method: send virtqueue state only for queues in use |
| 0003 | Trace each step of a checkpoint on both sides, and per-section stats on the secondary (only while that trace event is on) |
| 0004 | vapic: keep the ROM mapping when it does not move (turn on with `QEMU_VAPIC_KEEP_ROM=1`) |
| 0005 | Turn off Nagle on the COLO connection (turn on with `QEMU_COLO_NODELAY=1`) |
| 0006 | Run the secondary's reset + load in one memory transaction (turn on with `QEMU_COLO_BATCH_MR=1`), and count memory map rebuilds per checkpoint |

0004 to 0006 are switched by environment variables so one binary can be compared with and without them.

## How to run it

You need Linux (or WSL2) with KVM, root, and the tools `ab` (apache2-utils) and `memtier_benchmark` on the host.

1. Build QEMU with the patches:
   ```bash
   git clone https://gitlab.com/qemu-project/qemu.git && cd qemu
   git checkout v11.1.3 && git am /path/to/delta-vmsd/patches/*.patch
   ./configure --target-list=x86_64-softmmu --enable-kvm --enable-slirp \
       --enable-replication --enable-trace-backends=log --disable-docs
   make -j$(nproc)
   ```
2. Prepare a guest image at `/root/colo/img/golden.qcow2` (or set `COLO_IMG`): Ubuntu 24.04 with `redis-server` listening on all addresses, `apache2` and `fio`, a static IP of 192.168.100.10, and root SSH login with the key in `/root/.ssh/id_ed25519`.
3. Run the measurements as root:
   ```bash
   export QEMU_BUILD=/path/to/qemu/build
   python3 scripts/delta_study.py --label study --epochs 5,100 \
       --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir results
   QEMU_COLO_NODELAY=1 python3 scripts/delta_study.py --label nodelay --no-stats \
       --epochs 5,100 --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir results
   python3 scripts/analyze.py results
   ```
   `scripts/run_phase1.sh`, `run_phase1b.sh`, `run_throughput.sh` and `run_phase2.sh` run the full sets. They also wait for and take a host lock (`/root/colo/HOST_BUSY`), because only one COLO pair can run on a host at a time: the pair uses fixed ports, tap devices and the guest IP.

The raw trace logs (`results/raw/`, about 85 MB) are not in the repo. The scripts write them again.

## Limits

- Everything ran on one PC inside WSL2 with nested KVM. Absolute times are higher than on a real server, so compare numbers within a table. The primary and secondary talk over loopback, so a real network would add transfer time.
- Patches 0004 to 0006 are experiments for this study, not reviewed QEMU changes. With 0006 on, device loads see the memory map from before the reset until the transaction ends. That matches the final map unless the guest moved a mapping since the last checkpoint; the soak tests did not hit that case, but it has not been tested on purpose.

## License

Scripts: MIT. The patches change QEMU and follow its license, GPL-2.0-or-later.
