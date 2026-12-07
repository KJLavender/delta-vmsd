# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-noflush | 5 | ab | 2093 | 3,931 | 17 | 595 | 2,602 | 83 | 240 | 70 | 0 |
| 1-noflush | 5 | idle | 2684 | 1,348 | 13 | 575 | 213 | 75 | 172 | 70 | 0 |
| 1-noflush | 5 | memtier8 | 2337 | 2,484 | 16 | 592 | 1,004 | 89 | 185 | 71 | 0 |
| 1-noflush | 100 | ab | 300 | 12,790 | 23 | 688 | 10,627 | 90 | 334 | 72 | 0 |
| 1-noflush | 100 | idle | 301 | 1,900 | 14 | 623 | 659 | 90 | 185 | 75 | 0 |
| 1-noflush | 100 | memtier8 | 300 | 3,144 | 18 | 672 | 1,492 | 92 | 195 | 70 | 0 |
| 2-compact | 5 | ab | 2142 | 3,610 | 16 | 203 | 2,677 | 74 | 247 | 72 | 0 |
| 2-compact | 5 | idle | 3076 | 951 | 13 | 187 | 214 | 66 | 175 | 69 | 0 |
| 2-compact | 5 | memtier8 | 2266 | 2,139 | 15 | 201 | 1,038 | 76 | 192 | 71 | 0 |
| 2-compact | 100 | ab | 300 | 12,328 | 20 | 269 | 10,235 | 64 | 619 | 71 | 0 |
| 2-compact | 100 | idle | 301 | 1,499 | 15 | 225 | 696 | 78 | 181 | 71 | 0 |
| 2-compact | 100 | memtier8 | 300 | 2,618 | 17 | 243 | 1,395 | 77 | 205 | 70 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-noflush | 5 | ab | 2093 | 6,506 | 723 | 3,296 | 47 | 53 | 591 | 346 | 728 | 22 | 1 | 556 |
| 1-noflush | 5 | idle | 2684 | 3,454 | 480 | 825 | 41 | 47 | 550 | 119 | 730 | 25 | 1 | 497 |
| 1-noflush | 5 | memtier8 | 2337 | 4,882 | 908 | 1,637 | 53 | 53 | 601 | 161 | 735 | 26 | 1 | 570 |
| 1-noflush | 100 | ab | 300 | 20,384 | 3,202 | 11,495 | 54 | 54 | 777 | 2,961 | 927 | 70 | 1 | 665 |
| 1-noflush | 100 | idle | 301 | 4,498 | 521 | 1,325 | 54 | 57 | 720 | 333 | 798 | 44 | 1 | 496 |
| 1-noflush | 100 | memtier8 | 300 | 6,108 | 1,005 | 2,222 | 57 | 53 | 728 | 499 | 776 | 74 | 1 | 545 |
| 2-compact | 5 | ab | 2142 | 6,003 | 723 | 2,984 | 36 | 52 | 608 | 345 | 528 | 27 | 1 | 554 |
| 2-compact | 5 | idle | 3076 | 2,846 | 485 | 439 | 31 | 48 | 549 | 122 | 528 | 23 | 1 | 483 |
| 2-compact | 5 | memtier8 | 2266 | 4,374 | 914 | 1,285 | 39 | 54 | 605 | 166 | 554 | 25 | 1 | 588 |
| 2-compact | 100 | ab | 300 | 19,371 | 3,077 | 10,969 | 28 | 53 | 767 | 2,896 | 694 | 61 | 1 | 641 |
| 2-compact | 100 | idle | 301 | 3,857 | 528 | 961 | 41 | 54 | 670 | 333 | 585 | 49 | 1 | 490 |
| 2-compact | 100 | memtier8 | 300 | 5,358 | 928 | 1,706 | 40 | 49 | 704 | 507 | 590 | 76 | 1 | 603 |

## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)

`downtime` above starts after `vm_stop_force_state()` returns, so it leaves out the stop itself (pausing the vCPUs, VM state handlers, draining and flushing the disks). `pause` = `stop` + `downtime`; `start` (`vm_start()`) is already inside `downtime`.

| label | epoch ms | workload | ckpts | pause | stop | downtime | start |
|---|---:|---|---:|---:|---:|---:|---:|
| 1-noflush | 5 | ab | 2093 | 4,248 | 317 | 3,931 | 253 |
| 1-noflush | 5 | idle | 2684 | 1,603 | 255 | 1,348 | 166 |
| 1-noflush | 5 | memtier8 | 2337 | 2,831 | 347 | 2,484 | 458 |
| 1-noflush | 100 | ab | 300 | 13,441 | 651 | 12,790 | 847 |
| 1-noflush | 100 | idle | 301 | 2,166 | 266 | 1,900 | 179 |
| 1-noflush | 100 | memtier8 | 300 | 3,543 | 400 | 3,144 | 531 |
| 2-compact | 5 | ab | 2142 | 3,937 | 327 | 3,610 | 252 |
| 2-compact | 5 | idle | 3076 | 1,205 | 254 | 951 | 162 |
| 2-compact | 5 | memtier8 | 2266 | 2,483 | 344 | 2,139 | 476 |
| 2-compact | 100 | ab | 300 | 12,953 | 625 | 12,328 | 932 |
| 2-compact | 100 | idle | 301 | 1,765 | 266 | 1,499 | 163 |
| 2-compact | 100 | memtier8 | 300 | 2,987 | 369 | 2,618 | 534 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-noflush | 5 | ab | 2093 | 0 | 0 | 144 | 591 | 728 | 6,506 | 3,931 |
| 1-noflush | 5 | idle | 2684 | 0 | 0 | 137 | 550 | 730 | 3,454 | 1,348 |
| 1-noflush | 5 | memtier8 | 2337 | 0 | 0 | 137 | 601 | 735 | 4,882 | 2,484 |
| 1-noflush | 100 | ab | 300 | 0 | 0 | 177 | 777 | 927 | 20,384 | 12,790 |
| 1-noflush | 100 | idle | 301 | 0 | 0 | 149 | 720 | 798 | 4,498 | 1,900 |
| 1-noflush | 100 | memtier8 | 300 | 0 | 0 | 145 | 728 | 776 | 6,108 | 3,144 |
| 2-compact | 5 | ab | 2142 | 0 | 0 | 145 | 608 | 528 | 6,003 | 3,610 |
| 2-compact | 5 | idle | 3076 | 0 | 0 | 135 | 549 | 528 | 2,846 | 951 |
| 2-compact | 5 | memtier8 | 2266 | 0 | 0 | 143 | 605 | 554 | 4,374 | 2,139 |
| 2-compact | 100 | ab | 300 | 0 | 0 | 183 | 767 | 694 | 19,371 | 12,328 |
| 2-compact | 100 | idle | 301 | 0 | 0 | 144 | 670 | 585 | 3,857 | 1,499 |
| 2-compact | 100 | memtier8 | 300 | 0 | 0 | 154 | 704 | 590 | 5,358 | 2,618 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get). `pause` includes vm_stop() (table 1e).

| epoch ms | workload | 1-noflush value | 1-noflush pause ms | 2-compact value | 2-compact pause ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 542.7 | 4.2 | 550.3 | 3.9 |
| 5 | memtier8 (ops) | 15,061.9 | 2.8 | 15,715.0 | 2.5 |
| 100 | ab (rps) | 1,885.0 | 13.4 | 1,932.4 | 13.0 |
| 100 | memtier8 (ops) | 22,950.1 | 3.5 | 23,048.7 | 3.0 |
