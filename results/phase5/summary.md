# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-early | 5 | ab | 1797 | 4,310 | 18 | 605 | 2,677 | 87 | 186 | 71 | 0 |
| 1-early | 5 | idle | 2170 | 1,760 | 18 | 583 | 250 | 84 | 170 | 71 | 0 |
| 1-early | 5 | memtier8 | 2132 | 2,809 | 18 | 598 | 1,022 | 89 | 171 | 71 | 0 |
| 1-early | 100 | ab | 300 | 13,189 | 19 | 652 | 10,674 | 91 | 242 | 73 | 0 |
| 1-early | 100 | idle | 300 | 2,207 | 18 | 635 | 652 | 94 | 160 | 71 | 0 |
| 1-early | 100 | memtier8 | 300 | 3,346 | 18 | 635 | 1,425 | 92 | 172 | 72 | 0 |
| 2-early-light | 5 | ab | 1982 | 4,164 | 18 | 588 | 2,865 | 89 | 215 | 72 | 0 |
| 2-early-light | 5 | idle | 2234 | 1,383 | 18 | 576 | 247 | 86 | 163 | 69 | 0 |
| 2-early-light | 5 | memtier8 | 2268 | 2,539 | 18 | 586 | 1,043 | 92 | 189 | 70 | 0 |
| 2-early-light | 100 | ab | 300 | 14,167 | 19 | 663 | 11,583 | 87 | 479 | 71 | 0 |
| 2-early-light | 100 | idle | 301 | 1,889 | 19 | 632 | 669 | 95 | 167 | 71 | 0 |
| 2-early-light | 100 | memtier8 | 300 | 3,113 | 18 | 631 | 1,463 | 100 | 206 | 72 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-early | 5 | ab | 1797 | 8,397 | 2,459 | 3,336 | 50 | 52 | 629 | 376 | 768 | 24 | 1 | 558 |
| 1-early | 5 | idle | 2170 | 5,176 | 2,091 | 872 | 45 | 51 | 592 | 152 | 735 | 21 | 1 | 481 |
| 1-early | 5 | memtier8 | 2132 | 6,623 | 2,615 | 1,658 | 53 | 51 | 595 | 168 | 750 | 22 | 1 | 567 |
| 1-early | 100 | ab | 300 | 21,141 | 4,293 | 11,431 | 54 | 54 | 777 | 2,744 | 903 | 56 | 1 | 654 |
| 1-early | 100 | idle | 300 | 5,833 | 1,918 | 1,323 | 57 | 51 | 679 | 317 | 798 | 47 | 1 | 494 |
| 1-early | 100 | memtier8 | 300 | 7,613 | 2,492 | 2,102 | 57 | 50 | 738 | 485 | 813 | 50 | 1 | 679 |
| 2-early-light | 5 | ab | 1982 | 7,236 | 1,156 | 3,540 | 52 | 48 | 603 | 360 | 731 | 23 | 1 | 578 |
| 2-early-light | 5 | idle | 2234 | 3,994 | 961 | 863 | 46 | 49 | 559 | 133 | 751 | 21 | 1 | 480 |
| 2-early-light | 5 | memtier8 | 2268 | 5,390 | 1,343 | 1,681 | 55 | 54 | 596 | 165 | 738 | 24 | 1 | 597 |
| 2-early-light | 100 | ab | 300 | 21,347 | 3,304 | 12,587 | 52 | 52 | 764 | 2,800 | 902 | 66 | 1 | 646 |
| 2-early-light | 100 | idle | 301 | 4,956 | 1,012 | 1,345 | 58 | 51 | 670 | 324 | 797 | 40 | 1 | 507 |
| 2-early-light | 100 | memtier8 | 300 | 6,487 | 1,374 | 2,166 | 62 | 50 | 741 | 518 | 800 | 48 | 1 | 579 |

## 1e. Primary: the whole pause, including vm_stop() (µs, mean over reps)

`downtime` above starts after `vm_stop_force_state()` returns, so it leaves out the stop itself (pausing the vCPUs, VM state handlers, draining and flushing the disks). `pause` = `stop` + `downtime`; `start` (`vm_start()`) is already inside `downtime`.

| label | epoch ms | workload | ckpts | pause | stop | downtime | start |
|---|---:|---|---:|---:|---:|---:|---:|
| 1-early | 5 | ab | 1797 | 6,381 | 2,070 | 4,310 | 600 |
| 1-early | 5 | idle | 2170 | 3,615 | 1,855 | 1,760 | 521 |
| 1-early | 5 | memtier8 | 2132 | 4,851 | 2,042 | 2,809 | 773 |
| 1-early | 100 | ab | 300 | 15,273 | 2,085 | 13,189 | 1,299 |
| 1-early | 100 | idle | 300 | 3,872 | 1,665 | 2,207 | 511 |
| 1-early | 100 | memtier8 | 300 | 5,237 | 1,891 | 3,346 | 863 |
| 2-early-light | 5 | ab | 1982 | 4,932 | 768 | 4,164 | 250 |
| 2-early-light | 5 | idle | 2234 | 2,103 | 720 | 1,383 | 161 |
| 2-early-light | 5 | memtier8 | 2268 | 3,330 | 791 | 2,539 | 473 |
| 2-early-light | 100 | ab | 300 | 15,359 | 1,191 | 14,167 | 1,117 |
| 2-early-light | 100 | idle | 301 | 2,636 | 747 | 1,889 | 159 |
| 2-early-light | 100 | memtier8 | 300 | 3,966 | 853 | 3,113 | 556 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-early | 5 | ab | 1797 | 0 | 0 | 144 | 629 | 768 | 8,397 | 4,310 |
| 1-early | 5 | idle | 2170 | 0 | 0 | 133 | 592 | 735 | 5,176 | 1,760 |
| 1-early | 5 | memtier8 | 2132 | 0 | 0 | 142 | 595 | 750 | 6,623 | 2,809 |
| 1-early | 100 | ab | 300 | 0 | 0 | 172 | 777 | 903 | 21,141 | 13,189 |
| 1-early | 100 | idle | 300 | 0 | 0 | 148 | 679 | 798 | 5,833 | 2,207 |
| 1-early | 100 | memtier8 | 300 | 0 | 0 | 144 | 738 | 813 | 7,613 | 3,346 |
| 2-early-light | 5 | ab | 1982 | 0 | 0 | 144 | 603 | 731 | 7,236 | 4,164 |
| 2-early-light | 5 | idle | 2234 | 0 | 0 | 131 | 559 | 751 | 3,994 | 1,383 |
| 2-early-light | 5 | memtier8 | 2268 | 0 | 0 | 136 | 596 | 738 | 5,390 | 2,539 |
| 2-early-light | 100 | ab | 300 | 0 | 0 | 171 | 764 | 902 | 21,347 | 14,167 |
| 2-early-light | 100 | idle | 301 | 0 | 0 | 150 | 670 | 797 | 4,956 | 1,889 |
| 2-early-light | 100 | memtier8 | 300 | 0 | 0 | 147 | 741 | 800 | 6,487 | 3,113 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get). `pause` includes vm_stop() (table 1e).

| epoch ms | workload | 1-early value | 1-early pause ms | 2-early-light value | 2-early-light pause ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 462.5 | 6.4 | 518.8 | 4.9 |
| 5 | memtier8 (ops) | 12,335.5 | 4.9 | 14,096.4 | 3.3 |
| 100 | ab (rps) | 1,844.1 | 15.3 | 1,917.9 | 15.4 |
| 100 | memtier8 (ops) | 22,385.8 | 5.2 | 22,616.5 | 4.0 |
