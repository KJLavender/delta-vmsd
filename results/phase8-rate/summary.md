# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2150 | 3,476 | 18 | 224 | 2,538 | 76 | 206 | 75 | 0 |
| 1-compact | 5 | idle | 3040 | 953 | 12 | 195 | 215 | 65 | 162 | 70 | 0 |
| 1-compact | 5 | memtier8 | 2318 | 2,230 | 17 | 221 | 1,085 | 78 | 184 | 75 | 0 |
| 2-sec-noioeventfd | 10 | ab | 2992 | 2,762 | 17 | 224 | 1,863 | 80 | 188 | 74 | 0 |
| 2-sec-noioeventfd | 10 | idle | 2998 | 1,030 | 15 | 197 | 273 | 71 | 165 | 73 | 0 |
| 2-sec-noioeventfd | 10 | memtier8 | 3096 | 2,188 | 17 | 213 | 1,065 | 80 | 182 | 73 | 0 |
| 2-sec-noioeventfd | 13 | ab | 2307 | 3,310 | 17 | 228 | 2,398 | 81 | 181 | 76 | 0 |
| 2-sec-noioeventfd | 13 | idle | 2306 | 954 | 16 | 201 | 194 | 70 | 165 | 73 | 0 |
| 2-sec-noioeventfd | 13 | memtier8 | 2346 | 2,280 | 17 | 225 | 1,131 | 82 | 179 | 77 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2150 | 6,013 | 732 | 2,830 | 37 | 54 | 646 | 380 | 563 | 27 | 1 | 588 |
| 1-compact | 5 | idle | 3040 | 2,955 | 498 | 446 | 30 | 49 | 577 | 131 | 552 | 25 | 1 | 503 |
| 1-compact | 5 | memtier8 | 2318 | 4,623 | 980 | 1,349 | 39 | 54 | 652 | 190 | 582 | 29 | 1 | 596 |
| 2-sec-noioeventfd | 10 | ab | 2992 | 4,818 | 636 | 2,131 | 42 | 58 | 639 | 389 | 577 | 26 | 1 | 158 |
| 2-sec-noioeventfd | 10 | idle | 2998 | 2,746 | 507 | 506 | 35 | 53 | 579 | 198 | 559 | 28 | 1 | 132 |
| 2-sec-noioeventfd | 10 | memtier8 | 3096 | 4,228 | 977 | 1,316 | 43 | 58 | 627 | 285 | 584 | 26 | 1 | 156 |
| 2-sec-noioeventfd | 13 | ab | 2307 | 5,532 | 686 | 2,670 | 43 | 52 | 656 | 507 | 568 | 30 | 1 | 156 |
| 2-sec-noioeventfd | 13 | idle | 2306 | 2,689 | 507 | 432 | 34 | 49 | 597 | 223 | 553 | 24 | 1 | 131 |
| 2-sec-noioeventfd | 13 | memtier8 | 2346 | 4,419 | 1,014 | 1,395 | 44 | 53 | 661 | 342 | 579 | 24 | 1 | 154 |

## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)

`downtime` above starts after `vm_stop_force_state()` returns, so it leaves out the stop itself (pausing the vCPUs, VM state handlers, draining and flushing the disks). `pause` = `stop` + `downtime`; `start` (`vm_start()`) is already inside `downtime`.

| label | epoch ms | workload | ckpts | pause | stop | downtime | start |
|---|---:|---|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2150 | 3,816 | 340 | 3,476 | 265 |
| 1-compact | 5 | idle | 3040 | 1,219 | 266 | 953 | 167 |
| 1-compact | 5 | memtier8 | 2318 | 2,607 | 376 | 2,230 | 498 |
| 2-sec-noioeventfd | 10 | ab | 2992 | 3,075 | 313 | 2,762 | 245 |
| 2-sec-noioeventfd | 10 | idle | 2998 | 1,302 | 272 | 1,030 | 170 |
| 2-sec-noioeventfd | 10 | memtier8 | 3096 | 2,568 | 381 | 2,188 | 485 |
| 2-sec-noioeventfd | 13 | ab | 2307 | 3,641 | 331 | 3,310 | 257 |
| 2-sec-noioeventfd | 13 | idle | 2306 | 1,226 | 272 | 954 | 168 |
| 2-sec-noioeventfd | 13 | memtier8 | 2346 | 2,665 | 385 | 2,280 | 495 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-compact | 5 | ab | 2150 | 0 | 0 | 156 | 646 | 563 | 6,013 | 3,476 |
| 1-compact | 5 | idle | 3040 | 0 | 0 | 142 | 577 | 552 | 2,955 | 953 |
| 1-compact | 5 | memtier8 | 2318 | 0 | 0 | 151 | 652 | 582 | 4,623 | 2,230 |
| 2-sec-noioeventfd | 10 | ab | 2992 | 0 | 0 | 159 | 639 | 577 | 4,818 | 2,762 |
| 2-sec-noioeventfd | 10 | idle | 2998 | 0 | 0 | 148 | 579 | 559 | 2,746 | 1,030 |
| 2-sec-noioeventfd | 10 | memtier8 | 3096 | 0 | 0 | 155 | 627 | 584 | 4,228 | 2,188 |
| 2-sec-noioeventfd | 13 | ab | 2307 | 0 | 0 | 160 | 656 | 568 | 5,532 | 3,310 |
| 2-sec-noioeventfd | 13 | idle | 2306 | 0 | 0 | 137 | 597 | 553 | 2,689 | 954 |
| 2-sec-noioeventfd | 13 | memtier8 | 2346 | 0 | 0 | 151 | 661 | 579 | 4,419 | 2,280 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get). `pause` includes vm_stop() (table 1e).

| epoch ms | workload | 1-compact value | 1-compact pause ms | 2-sec-noioeventfd value | 2-sec-noioeventfd pause ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 466.6 | 3.8 |  |  |
| 5 | memtier8 (ops) | 14,133.2 | 2.6 |  |  |
| 10 | ab (rps) |  |  | 254.3 | 3.1 |
| 10 | memtier8 (ops) |  |  | 10,727.4 | 2.6 |
| 13 | ab (rps) |  |  | 341.6 | 3.6 |
| 13 | memtier8 (ops) |  |  | 12,877.5 | 2.7 |
