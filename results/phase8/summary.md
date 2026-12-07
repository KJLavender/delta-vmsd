# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2143 | 3,513 | 17 | 224 | 2,585 | 76 | 200 | 74 | 0 |
| 1-compact | 5 | idle | 3032 | 967 | 12 | 195 | 217 | 66 | 171 | 71 | 0 |
| 1-compact | 5 | memtier8 | 2315 | 2,200 | 16 | 216 | 1,072 | 78 | 184 | 73 | 0 |
| 1-compact | 100 | ab | 300 | 11,833 | 21 | 301 | 10,097 | 70 | 363 | 80 | 0 |
| 1-compact | 100 | idle | 301 | 1,564 | 19 | 261 | 713 | 79 | 174 | 74 | 0 |
| 1-compact | 100 | memtier8 | 300 | 2,865 | 19 | 276 | 1,576 | 82 | 189 | 73 | 0 |
| 2-sec-noioeventfd | 5 | ab | 5986 | 1,711 | 17 | 206 | 886 | 78 | 180 | 73 | 0 |
| 2-sec-noioeventfd | 5 | idle | 5930 | 1,024 | 15 | 195 | 270 | 70 | 171 | 71 | 0 |
| 2-sec-noioeventfd | 5 | memtier8 | 6172 | 1,708 | 17 | 204 | 796 | 79 | 179 | 73 | 0 |
| 2-sec-noioeventfd | 100 | ab | 300 | 12,556 | 22 | 281 | 10,854 | 79 | 295 | 75 | 0 |
| 2-sec-noioeventfd | 100 | idle | 301 | 1,618 | 19 | 264 | 785 | 86 | 159 | 74 | 0 |
| 2-sec-noioeventfd | 100 | memtier8 | 305 | 2,694 | 19 | 264 | 1,484 | 79 | 181 | 72 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2143 | 6,063 | 713 | 2,868 | 36 | 54 | 673 | 382 | 566 | 28 | 1 | 583 |
| 1-compact | 5 | idle | 3032 | 2,975 | 494 | 450 | 30 | 49 | 594 | 132 | 553 | 24 | 1 | 501 |
| 1-compact | 5 | memtier8 | 2315 | 4,618 | 992 | 1,330 | 39 | 54 | 666 | 188 | 574 | 25 | 1 | 598 |
| 1-compact | 100 | ab | 300 | 19,073 | 2,496 | 10,613 | 29 | 60 | 881 | 3,256 | 781 | 71 | 2 | 680 |
| 1-compact | 100 | idle | 301 | 4,207 | 582 | 1,016 | 41 | 53 | 755 | 389 | 624 | 59 | 2 | 522 |
| 1-compact | 100 | memtier8 | 300 | 6,034 | 1,025 | 1,900 | 44 | 55 | 830 | 607 | 664 | 70 | 1 | 662 |
| 2-sec-noioeventfd | 5 | ab | 5986 | 3,407 | 536 | 1,130 | 43 | 56 | 592 | 169 | 562 | 21 | 1 | 143 |
| 2-sec-noioeventfd | 5 | idle | 5930 | 2,707 | 534 | 500 | 35 | 52 | 565 | 160 | 547 | 36 | 1 | 130 |
| 2-sec-noioeventfd | 5 | memtier8 | 6172 | 3,469 | 695 | 1,038 | 43 | 55 | 594 | 152 | 570 | 23 | 1 | 144 |
| 2-sec-noioeventfd | 100 | ab | 300 | 19,452 | 2,752 | 11,264 | 39 | 63 | 863 | 3,247 | 740 | 74 | 2 | 212 |
| 2-sec-noioeventfd | 100 | idle | 301 | 3,848 | 566 | 1,089 | 48 | 52 | 733 | 385 | 622 | 63 | 1 | 130 |
| 2-sec-noioeventfd | 100 | memtier8 | 305 | 5,347 | 1,163 | 1,791 | 43 | 54 | 767 | 533 | 609 | 73 | 1 | 155 |

## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)

`downtime` above starts after `vm_stop_force_state()` returns, so it leaves out the stop itself (pausing the vCPUs, VM state handlers, draining and flushing the disks). `pause` = `stop` + `downtime`; `start` (`vm_start()`) is already inside `downtime`.

| label | epoch ms | workload | ckpts | pause | stop | downtime | start |
|---|---:|---|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2143 | 3,850 | 337 | 3,513 | 264 |
| 1-compact | 5 | idle | 3032 | 1,229 | 262 | 967 | 168 |
| 1-compact | 5 | memtier8 | 2315 | 2,573 | 373 | 2,200 | 487 |
| 1-compact | 100 | ab | 300 | 12,530 | 697 | 11,833 | 794 |
| 1-compact | 100 | idle | 301 | 1,857 | 293 | 1,564 | 167 |
| 1-compact | 100 | memtier8 | 300 | 3,276 | 411 | 2,865 | 572 |
| 2-sec-noioeventfd | 5 | ab | 5986 | 1,982 | 272 | 1,711 | 202 |
| 2-sec-noioeventfd | 5 | idle | 5930 | 1,323 | 299 | 1,024 | 169 |
| 2-sec-noioeventfd | 5 | memtier8 | 6172 | 2,016 | 309 | 1,708 | 291 |
| 2-sec-noioeventfd | 100 | ab | 300 | 13,184 | 627 | 12,556 | 838 |
| 2-sec-noioeventfd | 100 | idle | 301 | 1,912 | 294 | 1,618 | 165 |
| 2-sec-noioeventfd | 100 | memtier8 | 305 | 3,160 | 466 | 2,694 | 519 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2143 | 0 | 0 | 158 | 673 | 566 | 6,063 | 3,513 |
| 1-compact | 5 | idle | 3032 | 0 | 0 | 146 | 594 | 553 | 2,975 | 967 |
| 1-compact | 5 | memtier8 | 2315 | 0 | 0 | 151 | 666 | 574 | 4,618 | 2,200 |
| 1-compact | 100 | ab | 300 | 0 | 0 | 202 | 881 | 781 | 19,073 | 11,833 |
| 1-compact | 100 | idle | 301 | 0 | 0 | 165 | 755 | 624 | 4,207 | 1,564 |
| 1-compact | 100 | memtier8 | 300 | 0 | 0 | 175 | 830 | 664 | 6,034 | 2,865 |
| 2-sec-noioeventfd | 5 | ab | 5986 | 0 | 0 | 154 | 592 | 562 | 3,407 | 1,711 |
| 2-sec-noioeventfd | 5 | idle | 5930 | 0 | 0 | 146 | 565 | 547 | 2,707 | 1,024 |
| 2-sec-noioeventfd | 5 | memtier8 | 6172 | 0 | 0 | 152 | 594 | 570 | 3,469 | 1,708 |
| 2-sec-noioeventfd | 100 | ab | 300 | 0 | 0 | 195 | 863 | 740 | 19,452 | 12,556 |
| 2-sec-noioeventfd | 100 | idle | 301 | 0 | 0 | 157 | 733 | 622 | 3,848 | 1,618 |
| 2-sec-noioeventfd | 100 | memtier8 | 305 | 0 | 0 | 158 | 767 | 609 | 5,347 | 2,694 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get). `pause` includes vm_stop() (table 1e).

| epoch ms | workload | 1-compact value | 1-compact pause ms | 2-sec-noioeventfd value | 2-sec-noioeventfd pause ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 458.2 | 3.8 | 80.8 | 2.0 |
| 5 | memtier8 (ops) | 14,460.5 | 2.6 | 3,718.7 | 2.0 |
| 100 | ab (rps) | 1,589.7 | 12.5 | 1,611.2 | 13.2 |
| 100 | memtier8 (ops) | 21,224.9 | 3.3 | 21,831.8 | 3.2 |
