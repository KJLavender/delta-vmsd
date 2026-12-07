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

Three 10-minute runs under load (Apache, Redis, fio with data verification), each followed by a failover, passed: vapic fix alone, no Nagle + vapic fix, and everything together.

With one transaction, device loads see the memory map from before the reset until the transaction ends. To check that this stays correct when the guest really does move its mappings, `scripts/risk_test.py` reboots the guest 3 times under COLO (the firmware sets up all PCI BARs and ROMs again), then has the guest switch the VGA card's memory decoding off and on 6,000 times while checkpoints run every 20 ms, and finally fails over. After each step it checks that COLO is still running, that Apache and Redis answer, and that fio can write and verify data. Both the batched build and the control build passed every check (`results/risk/`).

### Third round: skip emptying the replication disks when nothing was written

After the second round, the largest step left on the secondary was the disk replication checkpoint, about 2.2 ms. In COLO the secondary keeps the guest's disk writes in two small qcow2 overlay files, the active disk and the hidden disk. On every checkpoint QEMU empties both, which costs about 1 ms each, even when the guest wrote nothing since the last checkpoint. At short checkpoint intervals that is most checkpoints.

Patch 0007 remembers each overlay's write counter (`write_gen`) right after emptying it. If the counter has not moved at the next checkpoint, nothing was written and the overlay is still empty, so the step is skipped.

Same setup, everything from the second round on in both builds, mean of 2 runs:

| Checkpoint interval | Workload | Second round, all on | + skip empty overlays |
|---|---|---:|---:|
| 5 ms | Idle, downtime | 6.1 ms | 3.9 ms |
| 5 ms | Apache, requests/s | 235 | 303 |
| 5 ms | Redis (memtier), ops/s | 7,823 | 9,078 |
| 100 ms | Apache, requests/s | 1,554 | 1,666 |
| 100 ms | Redis (memtier), ops/s | 20,220 | 21,901 |

The replication step drops from 2.2 ms to under 0.1 ms. With Apache or Redis running, writes are more frequent, so the overlays are emptied more often and the gain at 100 ms is smaller.

Because 0007 skips a disk step, I ran the 10-minute soak with failover 7 times with everything on. After every failover the disk checks passed: a Redis key and a file written before the failover were intact, and fio could write and verify new data. Three of the runs were still marked failed because memtier lost its Redis connections in the middle. That turned out to be Ubuntu's automatic updates inside the guest restarting Redis (see Limits), not the patch. After the harness started turning the updates off, the next 2 runs passed with no dropped connections (`results/phase3/soak-all-skipempty-7.log` and `-8.log`).

### Fourth round: let the primary run while the secondary loads

After the third round, most of the primary's pause was spent waiting for the secondary's "loaded" message, about 2.5 ms. In that time the secondary resets its devices, loads the new state, does its disk checkpoint and starts again. The primary does not need to wait for all of that. Once the secondary has the whole state ("received"), the primary can run again. Clients still cannot see anything early: colo-compare holds the primary's new network packets until the secondary sends the same packets, and the secondary only starts sending once it is running. Patch 0008 lets the primary continue right after "received" and reads "loaded" at the start of the next checkpoint instead.

The disk needed care. Once the primary runs, its disk writes reach the secondary over NBD (the network block device protocol COLO uses to mirror disk writes). The secondary must not apply them before it has emptied its overlay files, or it loses the copy of the old data that a failover would need. My first version had the secondary hold QEMU's main lock and assumed that would keep NBD out. It did not: emptying the overlays waits for I/O by running the same event loop that serves NBD. The short test run caught it right away, because qcow2 reported the overlay being written while it was being emptied. The fixed version drains the block layer from before "received" until the disk checkpoint is done. While drained, the NBD server stops taking new requests.

Same setup, everything from the earlier rounds on in both builds, same run, mean of 2 runs:

| Checkpoint interval | Workload | Third round, all on | + primary does not wait for "loaded" |
|---|---|---:|---:|
| 5 ms | Idle, downtime | 4.6 ms | 1.8 ms |
| 5 ms | Apache, requests/s | 199 | 347 |
| 5 ms | Redis (memtier), ops/s | 6,295 | 11,081 |
| 100 ms | Idle, downtime | 5.7 ms | 2.3 ms |
| 100 ms | Apache, requests/s | 1,080 | 1,496 |
| 100 ms | Redis (memtier), ops/s | 16,762 | 21,108 |

The host was slower on this day than in the third round (compare 6,295 here with 9,078 there for the same build), so compare within this table.

Two 10-minute soaks with failover passed, including all disk checks and with no dropped memtier connections. The reboot and VGA toggle test also passed. Its first run failed one check because the guest's toggle loop had not finished within 2 minutes. With a progress counter added, the loop finished in 467 s with this patch and in 658 s without it, and both runs passed every check. The guest was making progress in both, just slower than in the second round, so the first failure came from the time limit, not from the patch.

To test failover inside the new window, `scripts/failover_test.py` runs a writer in the guest at 5 ms checkpoints, kills the primary after a random 5 to 15 seconds, lets the secondary take over, and then checks every block the writer used. Each block holds a sequence number, the time in nanoseconds and random bytes, so a write from the dead primary's newer epoch cannot be mistaken for one the secondary made itself. Before and after each write the writer adds a line to a log in guest RAM, which rolls back together with the checkpoint. Every block on disk must match that log. A deliberately corrupted block is caught by the check. All rounds passed: 10 with 0008, 4 without it, and 10 with 0008 and a slow secondary (only no-Nagle and 0008 on), where the secondary spends most of each cycle loading, so most kills happen while it is loading.

### Fifth round: the part of the pause that was never measured

Measuring `vm_stop()` and `vm_start()` showed a gap in all the numbers above. The primary's downtime trace starts after `vm_stop()` returns. But the guest is already paused inside `vm_stop()`, which then runs every device's VM state handler and drains and flushes the disks. On the fourth-round build that took about 2 ms per checkpoint, and it was never counted. Earlier builds were measured the same way, including the 44 ms at the start, so their downtimes leave out the stop too; I only profiled the stop on the fourth-round build. The comparisons still hold, because every build was measured the same way, but from here on the tables show the whole pause: `stop` plus the old `downtime`.

Most of that stop time went to virtio. When the VM stops, each virtio device unregisters its ioeventfds from KVM; when it starts, it registers them again. An ioeventfd is how a guest's "there is new work in this queue" write reaches QEMU without a full exit to user space. virtio-blk also removes and re-adds its interrupt routes (irqfds). With one virtio-net and one virtio-blk, that is 16 `KVM_IOEVENTFD`, 4 `KVM_IRQFD` and 4 `KVM_SET_GSI_ROUTING` calls on every checkpoint, about 1.5 ms here. None of it is needed for a checkpoint: while the vCPUs are paused the guest cannot ring these doorbells anyway.

Patch 0010 keeps the registrations in KVM during a COLO checkpoint stop on the primary. QEMU only stops handling the notifications and handles one that was already pending, as the normal stop does. On start it attaches its handlers again and checks the queues. Things to get right:

- virtio-blk re-attaches its handlers after any disk drain, and `vm_stop()` drains right after the handlers run. While paused it has to stay detached, or it would take new requests while the VM is stopped.
- A device that gets reset in between (for example a guest reboot) is fully stopped by the reset, so it takes the normal start path.
- The secondary does not use this. It resets every device before each load, and that reset runs inside the one memory transaction from patch 0006. My first version also paused the secondary's devices; the reset then closed the ioeventfd files before the deferred transaction tried to unregister them, and QEMU aborted at the first checkpoint.
- If the secondary dies while the primary is stopped, the primary has to restart its devices after the failover. My first version only did the light restart while COLO was still running, which would have left the devices without handlers after a failover. `failover_test.py --kill secondary` now tests this direction too.

Patch 0009 adds the trace events used to find all this (`scripts/profile_stopstart.py`).

Same setup, everything from the earlier rounds on in both builds (including 0008), same run, mean of 2 runs. Pause includes `vm_stop()`:

| Checkpoint interval | Workload | Fourth round, all on | + keep ioeventfds |
|---|---|---:|---:|
| 5 ms | Idle, pause | 3.6 ms | 2.1 ms |
| 5 ms | Apache, requests/s | 463 | 519 |
| 5 ms | Redis (memtier), ops/s | 12,336 | 14,096 |
| 100 ms | Idle, pause | 3.9 ms | 2.6 ms |
| 100 ms | Apache, requests/s | 1,844 | 1,918 |
| 100 ms | Redis (memtier), ops/s | 22,386 | 22,617 |

At 100 ms most of the pause under load is copying RAM, so the gain there is small.

All checks passed with 0010 on: two 10-minute soaks with failover (with virtio-serial, virtio-rng, virtio-balloon and virtio-scsi added to the VM), the reboot and VGA toggle test (the loop finished in 386 s), and 30 failover rounds at 5 ms checkpoints: 10 killing the primary, 10 killing the secondary, and 10 killing the secondary with early resume off. In that last set the primary stays stopped while the secondary loads, so most kills land while the primary's devices are paused. In every round of the last two sets the guest kept writing after the primary took over alone, so its virtqueues were working again.

### Sixth round: no disk flush on checkpoint stops

After the fifth round, the largest part of the primary's stop was `bdrv_flush_all()`, about 0.46 ms. `vm_stop()` flushes every disk to stable storage, which on the primary also sends a flush over NBD to the secondary. A checkpoint needs the drain that comes right before it, so every write has finished on both sides, but not the flush. The guest's own flush requests are still flushed as usual, so what the guest was promised does not change. And the side that survives a failure reads its disk through its own page cache, so it sees every finished write without a flush. Patch 0011 skips the flush for stops to the COLO checkpoint state.

Same setup, everything from the earlier rounds on in both builds, same run, mean of 2 runs:

| Checkpoint interval | Workload | Fifth round, all on | + no flush on stop |
|---|---|---:|---:|
| 5 ms | Idle, pause | 2.1 ms | 1.6 ms |
| 5 ms | Apache, requests/s | 520 | 542 |
| 5 ms | Redis (memtier), ops/s | 14,641 | 15,291 |
| 100 ms | Idle, pause | 2.6 ms | 2.1 ms |
| 100 ms | Apache, requests/s | 1,778 | 1,809 |
| 100 ms | Redis (memtier), ops/s | 22,778 | 22,956 |

Two 10-minute soaks with failover and 20 failover rounds at 5 ms checkpoints (10 killing each side) passed, including every disk check.

### Seventh round: the thesis idea, one layer down

With the stop down to about 0.26 ms, saving the device state (about 0.6 ms) was the largest step left in the primary's pause. QEMU's own `vmstate_downtime_save` trace event gives the time per section (`scripts/profile_save.py`): virtio-net and virtio-blk took about 0.2 ms each, two thirds of the save, while every other device took under 0.02 ms.

The thesis patch (0002) already stopped virtio from saving the virtqueue state of all 1024 possible queues. But the PCI transport under each virtio device has its own copy of per-queue state (size, enabled, ring addresses), and it still saved all 1024 entries, about 28 KB per device, field by field. Patch 0012 applies the thesis idea to that state: a new subsection carries only the queues that exist (all queues before the first one with size 0), and the full one is no longer sent. On the receiving side the other queues keep their reset values, which is also what an unused queue has on the sending side. This only holds if the guest never programs a queue that does not exist; Linux does not. It is sent only with the thesis's `x-compact-vq-state` on and `QEMU_VIRTIO_COMPACT_EXTRA=1`; the receiving side accepts either form.

Per-device save time went from about 200 µs to 6 µs (virtio-net) and 2 µs (virtio-blk). Same setup, everything from the earlier rounds on in both builds, same run, mean of 2 runs:

| Checkpoint interval | Workload | Sixth round, all on | + compact transport state |
|---|---|---:|---:|
| 5 ms | Idle, pause | 1.60 ms | 1.21 ms |
| 5 ms | Idle, device-state save | 0.58 ms | 0.19 ms |
| 5 ms | Apache, requests/s | 543 | 550 |
| 5 ms | Redis (memtier), ops/s | 15,062 | 15,715 |
| 100 ms | Idle, pause | 2.17 ms | 1.77 ms |
| 100 ms | Redis (memtier), ops/s | 22,950 | 23,049 |

Two 10-minute soaks with failover, 20 failover rounds (10 killing each side) and the reboot and VGA toggle test passed. A reboot makes the guest set up every queue again, so the test covers queue state changing between checkpoints.

What is left of the idle pause at 5 ms, about 1.2 ms: the stop (0.25 ms, mostly pausing the vCPUs), reading the vCPU state from KVM before the save (about 0.15 ms, needed every time), the rest of the device save (about 0.03 ms), RAM (0.21 ms), waiting for the secondary's "received" (0.18 ms), `vm_start()` (0.16 ms), and sending the state and notifying colo-compare (about 0.07 ms each). Each is small now, so further gains will be small too.

### Eighth round: a dead end on the secondary

The secondary's own stop took about 6.5 ms per checkpoint, almost all of it unregistering virtio ioeventfds from KVM, which is much slower there than on the primary. I thought this might be what limits throughput, because the secondary sends no packets while it is stopped. Patch 0010's approach does not work on the secondary (it resets every device before each load), so I tried running the secondary's virtio devices without ioeventfds (`COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off"`, a harness option; no code change). The secondary's stop dropped to about 0.3 ms.

It made things worse. With the same 5 ms delay, checkpoints came about 2.7 times as often, because the secondary's stop had been stretching every cycle while the primary kept running, and memtier dropped from 14,460 to 3,719 ops/s. Compared at about the same checkpoint rate (5 ms delay for the normal build, 13 ms with ioeventfds off), it was still slower: memtier 14,133 vs 12,878 ops/s, Apache 467 vs 342 requests/s. Without ioeventfds the secondary handles every guest notification through a full exit to QEMU, so it falls behind and colo-compare holds the primary's packets longer. So the secondary's stop was not the limit, and this change is not part of the final setup. The runs are in `results/phase8/` and `results/phase8-rate/`; soaks, failovers and the risk test passed with it.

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
| `results/risk/` | Reboot and VGA toggle test for one transaction |
| `results/phase3/` | Third round (skip emptying the replication disks), and its soak test logs |
| `results/phase4/` | Fourth round (primary does not wait for "loaded"), soak and risk test logs |
| `results/phase5/` | Fifth round (keep ioeventfds), `vm_stop()`/`vm_start()` profiles, soak, failover and risk test logs |
| `results/phase6/` | Sixth round (no flush on checkpoint stops), soak and failover logs |
| `results/phase7/` | Seventh round (compact transport state), per-section save profiles, soak, failover and risk test logs |
| `results/phase8/`, `results/phase8-rate/` | Eighth round (secondary without ioeventfds, not adopted) |

The patches:

| Patch | What it does |
|---|---|
| 0001 | Trace each checkpoint's device-state size, save/load time and downtime |
| 0002 | Thesis method: send virtqueue state only for queues in use |
| 0003 | Trace each step of a checkpoint on both sides, and per-section stats on the secondary (only while that trace event is on) |
| 0004 | vapic: keep the ROM mapping when it does not move (turn on with `QEMU_VAPIC_KEEP_ROM=1`) |
| 0005 | Turn off Nagle on the COLO connection (turn on with `QEMU_COLO_NODELAY=1`) |
| 0006 | Run the secondary's reset + load in one memory transaction (turn on with `QEMU_COLO_BATCH_MR=1`), and count memory map rebuilds per checkpoint |
| 0007 | Skip emptying the secondary's replication overlays when nothing was written since the last checkpoint (turn on with `QEMU_REPLICATION_SKIP_EMPTY=1`) |
| 0008 | Let the primary resume once the secondary has received the state, without waiting for it to load; the secondary drains its disks until its disk checkpoint is done (turn on with `QEMU_COLO_EARLY_RESUME=1` on both sides) |
| 0009 | Trace events that time `vm_stop()`, `vm_start()`, each VM state handler, virtio's ioeventfd changes and each KVM VM ioctl |
| 0010 | Keep virtio ioeventfds and irqfds registered with KVM across the primary's checkpoint stops (turn on with `QEMU_COLO_LIGHT_STOP=1`) |
| 0011 | Skip `vm_stop()`'s disk flush for COLO checkpoint stops (turn on with `QEMU_COLO_NO_STOP_FLUSH=1`) |
| 0012 | Send the virtio-pci per-queue transport state only for queues that exist (turn on with `QEMU_VIRTIO_COMPACT_EXTRA=1`, needs the thesis's `x-compact-vq-state`) |

0004 to 0008 and 0010 to 0012 are switched by environment variables so one binary can be compared with and without them.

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
   `scripts/run_phase1.sh`, `run_phase1b.sh`, `run_throughput.sh`, `run_phase2.sh`, `run_risk.sh`, `run_phase3.sh`, `run_phase4.sh`, `run_phase5.sh`, `run_phase6.sh` and `run_phase7.sh` run the full sets. They also wait for and take a host lock (`/root/colo/HOST_BUSY`), because only one COLO pair can run on a host at a time: the pair uses fixed ports, tap devices and the guest IP.

The raw trace logs (`results/raw/`, about 85 MB) are not in the repo. The scripts write them again.

## Limits

- Everything ran on one PC inside WSL2 with nested KVM. Absolute times are higher than on a real server, so compare numbers within a table. The primary and secondary talk over loopback, so a real network would add transfer time.
- Patches 0004 to 0012 are experiments for this study, not reviewed QEMU changes.
- 0012, like the thesis patch, assumes the guest never programs a queue the device does not have. Such a write would not be copied to the secondary.
- 0011 assumes COLO's failure model: one host fails and the other one carries on. If both hosts lose power at once, writes the guest never flushed can be lost, which a guest has to expect anyway, but the disk images are also not flushed at each checkpoint any more. The reboot and VGA toggle test for 0006 covers the cases I could think of, not every device.
- Downtimes in the first four rounds leave out `vm_stop()` (see the fifth round). On the fourth-round build that was about 2 ms per checkpoint; with patch 0010 it is about 0.7 ms.
- 0008 changes when the primary runs relative to the secondary. `scripts/failover_test.py` kills the primary at random moments and then checks the disk, but it cannot choose the exact moment. With everything on, the window where the primary already runs and the secondary is still loading is about 2 ms of a roughly 7 ms checkpoint cycle. That is why it also ran with a slow secondary, where the window covers most of the cycle. 24 random failovers with 0008 passed, which makes a problem in that window unlikely, but it does not prove there is none.
- 0010 is only implemented for devices that use virtio's generic ioeventfd handling and for virtio-blk. Others, such as virtio-scsi, keep the normal stop. It was tested with virtio-net, virtio-blk, virtio-serial, virtio-rng, virtio-balloon and virtio-scsi present, not with vhost or iothreads.
- 0007 relies on every write to an overlay going through that overlay's block node, which bumps its write counter. Writes made below the node, or a future change to how the counter works, would break that.
- The guest image has Ubuntu's automatic updates turned on. They can restart Redis in the middle of a run, which drops memtier's connections. The harness now stops them after each boot (`quiet_guest()` in `scripts/harness/colo.py`), but they may have run during some earlier measurements.

## License

Scripts: MIT. The patches change QEMU and follow its license, GPL-2.0-or-later.
