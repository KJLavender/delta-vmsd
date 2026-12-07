# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-light | 5 | ab | 1986 | 3,986 | 18 | 590 | 2,730 | 89 | 172 | 70 | 0 |
| 1-light | 5 | idle | 2243 | 1,385 | 18 | 580 | 243 | 85 | 163 | 69 | 0 |
| 1-light | 5 | memtier8 | 2304 | 2,478 | 18 | 587 | 1,013 | 93 | 168 | 71 | 0 |
| 1-light | 100 | ab | 300 | 12,552 | 19 | 657 | 10,616 | 92 | 196 | 78 | 0 |
| 1-light | 100 | idle | 300 | 1,870 | 18 | 629 | 657 | 92 | 163 | 71 | 0 |
| 1-light | 100 | memtier8 | 300 | 2,975 | 18 | 642 | 1,381 | 96 | 165 | 77 | 0 |
| 2-light-noflush | 5 | ab | 2116 | 3,757 | 17 | 600 | 2,489 | 83 | 177 | 71 | 0 |
| 2-light-noflush | 5 | idle | 2674 | 1,345 | 12 | 581 | 217 | 76 | 161 | 69 | 0 |
| 2-light-noflush | 5 | memtier8 | 2332 | 2,436 | 15 | 599 | 954 | 86 | 168 | 71 | 0 |
| 2-light-noflush | 100 | ab | 300 | 12,116 | 21 | 684 | 10,279 | 89 | 213 | 72 | 0 |
| 2-light-noflush | 100 | idle | 300 | 1,875 | 14 | 635 | 639 | 93 | 174 | 74 | 0 |
| 2-light-noflush | 100 | memtier8 | 300 | 3,108 | 18 | 654 | 1,490 | 92 | 164 | 71 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-light | 5 | ab | 1986 | 7,074 | 1,158 | 3,364 | 53 | 51 | 607 | 360 | 736 | 22 | 1 | 575 |
| 1-light | 5 | idle | 2243 | 4,010 | 961 | 860 | 47 | 48 | 569 | 132 | 762 | 20 | 1 | 484 |
| 1-light | 5 | memtier8 | 2304 | 5,343 | 1,366 | 1,639 | 56 | 51 | 596 | 160 | 740 | 23 | 1 | 574 |
| 1-light | 100 | ab | 300 | 20,070 | 3,169 | 11,338 | 57 | 50 | 808 | 2,897 | 908 | 53 | 1 | 619 |
| 1-light | 100 | idle | 300 | 4,902 | 1,025 | 1,323 | 56 | 50 | 671 | 317 | 769 | 47 | 1 | 501 |
| 1-light | 100 | memtier8 | 300 | 6,406 | 1,459 | 2,060 | 62 | 50 | 724 | 489 | 788 | 52 | 1 | 572 |
| 2-light-noflush | 5 | ab | 2116 | 6,369 | 726 | 3,136 | 47 | 51 | 599 | 343 | 727 | 23 | 1 | 573 |
| 2-light-noflush | 5 | idle | 2674 | 3,463 | 483 | 833 | 41 | 48 | 552 | 119 | 727 | 24 | 1 | 498 |
| 2-light-noflush | 5 | memtier8 | 2332 | 4,827 | 909 | 1,590 | 50 | 51 | 599 | 162 | 739 | 24 | 1 | 567 |
| 2-light-noflush | 100 | ab | 300 | 19,772 | 3,060 | 11,048 | 51 | 52 | 781 | 2,996 | 917 | 55 | 1 | 636 |
| 2-light-noflush | 100 | idle | 300 | 4,477 | 528 | 1,313 | 57 | 52 | 694 | 329 | 790 | 61 | 1 | 508 |
| 2-light-noflush | 100 | memtier8 | 300 | 6,133 | 972 | 2,186 | 57 | 49 | 736 | 497 | 800 | 67 | 1 | 622 |

## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)

`downtime` above starts after `vm_stop_force_state()` returns, so it leaves out the stop itself (pausing the vCPUs, VM state handlers, draining and flushing the disks). `pause` = `stop` + `downtime`; `start` (`vm_start()`) is already inside `downtime`.

| label | epoch ms | workload | ckpts | pause | stop | downtime | start |
|---|---:|---|---:|---:|---:|---:|---:|
| 1-light | 5 | ab | 1986 | 4,746 | 760 | 3,986 | 249 |
| 1-light | 5 | idle | 2243 | 2,107 | 722 | 1,385 | 163 |
| 1-light | 5 | memtier8 | 2304 | 3,276 | 798 | 2,478 | 461 |
| 1-light | 100 | ab | 300 | 13,627 | 1,075 | 12,552 | 770 |
| 1-light | 100 | idle | 300 | 2,634 | 763 | 1,870 | 166 |
| 1-light | 100 | memtier8 | 300 | 3,857 | 881 | 2,975 | 529 |
| 2-light-noflush | 5 | ab | 2116 | 4,083 | 326 | 3,757 | 252 |
| 2-light-noflush | 5 | idle | 2674 | 1,601 | 256 | 1,345 | 164 |
| 2-light-noflush | 5 | memtier8 | 2332 | 2,785 | 349 | 2,436 | 473 |
| 2-light-noflush | 100 | ab | 300 | 12,749 | 634 | 12,116 | 657 |
| 2-light-noflush | 100 | idle | 300 | 2,145 | 269 | 1,875 | 171 |
| 2-light-noflush | 100 | memtier8 | 300 | 3,505 | 397 | 3,108 | 549 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-light | 5 | ab | 1986 | 0 | 0 | 146 | 607 | 736 | 7,074 | 3,986 |
| 1-light | 5 | idle | 2243 | 0 | 0 | 126 | 569 | 762 | 4,010 | 1,385 |
| 1-light | 5 | memtier8 | 2304 | 0 | 0 | 137 | 596 | 740 | 5,343 | 2,478 |
| 1-light | 100 | ab | 300 | 0 | 0 | 168 | 808 | 908 | 20,070 | 12,552 |
| 1-light | 100 | idle | 300 | 0 | 0 | 141 | 671 | 769 | 4,902 | 1,870 |
| 1-light | 100 | memtier8 | 300 | 0 | 0 | 147 | 724 | 788 | 6,406 | 2,975 |
| 2-light-noflush | 5 | ab | 2116 | 0 | 0 | 143 | 599 | 727 | 6,369 | 3,757 |
| 2-light-noflush | 5 | idle | 2674 | 0 | 0 | 137 | 552 | 727 | 3,463 | 1,345 |
| 2-light-noflush | 5 | memtier8 | 2332 | 0 | 0 | 134 | 599 | 739 | 4,827 | 2,436 |
| 2-light-noflush | 100 | ab | 300 | 0 | 0 | 173 | 781 | 917 | 19,772 | 12,116 |
| 2-light-noflush | 100 | idle | 300 | 0 | 0 | 143 | 694 | 790 | 4,477 | 1,875 |
| 2-light-noflush | 100 | memtier8 | 300 | 0 | 0 | 146 | 736 | 800 | 6,133 | 3,108 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get). `pause` includes vm_stop() (table 1e).

| epoch ms | workload | 1-light value | 1-light pause ms | 2-light-noflush value | 2-light-noflush pause ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 520.3 | 4.7 | 541.6 | 4.1 |
| 5 | memtier8 (ops) | 14,640.5 | 3.3 | 15,291.2 | 2.8 |
| 100 | ab (rps) | 1,778.2 | 13.6 | 1,808.7 | 12.7 |
| 100 | memtier8 (ops) | 22,778.1 | 3.9 | 22,955.9 | 3.5 |
