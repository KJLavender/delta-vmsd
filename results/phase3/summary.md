# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1636 | 8,063 | 18 | 593 | 1,924 | 86 | 189 | 71 | 4,413 |
| 1-all | 5 | idle | 1890 | 6,117 | 18 | 575 | 282 | 90 | 153 | 70 | 4,173 |
| 1-all | 5 | memtier8 | 1786 | 7,198 | 18 | 592 | 992 | 89 | 167 | 72 | 4,276 |
| 1-all | 100 | ab | 300 | 19,780 | 18 | 645 | 9,782 | 89 | 429 | 79 | 7,182 |
| 1-all | 100 | idle | 300 | 6,897 | 18 | 624 | 645 | 91 | 169 | 72 | 4,665 |
| 1-all | 100 | memtier8 | 306 | 8,851 | 18 | 651 | 1,443 | 96 | 213 | 75 | 5,311 |
| 2-all-skipempty | 5 | ab | 1854 | 6,008 | 18 | 590 | 2,019 | 84 | 151 | 74 | 2,325 |
| 2-all-skipempty | 5 | idle | 2224 | 3,943 | 18 | 575 | 241 | 79 | 145 | 71 | 2,085 |
| 2-all-skipempty | 5 | memtier8 | 2080 | 4,861 | 18 | 583 | 989 | 84 | 137 | 71 | 2,089 |
| 2-all-skipempty | 100 | ab | 300 | 18,201 | 18 | 668 | 10,396 | 89 | 262 | 75 | 5,104 |
| 2-all-skipempty | 100 | idle | 300 | 6,685 | 18 | 611 | 2,356 | 83 | 165 | 76 | 2,655 |
| 2-all-skipempty | 100 | memtier8 | 300 | 5,796 | 17 | 615 | 1,317 | 87 | 143 | 72 | 2,601 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1636 | 10,067 | 2,984 | 2,594 | 50 | 12 | 625 | 256 | 724 | 2,195 | 1 | 501 |
| 1-all | 5 | idle | 1890 | 8,190 | 3,044 | 893 | 54 | 9 | 604 | 112 | 711 | 2,161 | 1 | 482 |
| 1-all | 5 | memtier8 | 1786 | 8,988 | 2,996 | 1,631 | 53 | 12 | 613 | 157 | 707 | 2,174 | 1 | 522 |
| 1-all | 100 | ab | 300 | 22,207 | 4,213 | 10,733 | 52 | 15 | 801 | 2,460 | 824 | 2,390 | 2 | 544 |
| 1-all | 100 | idle | 300 | 7,990 | 1,932 | 1,310 | 55 | 10 | 713 | 292 | 772 | 2,267 | 2 | 497 |
| 1-all | 100 | memtier8 | 306 | 10,016 | 2,434 | 2,181 | 59 | 12 | 775 | 679 | 806 | 2,383 | 1 | 523 |
| 2-all-skipempty | 5 | ab | 1854 | 8,097 | 3,046 | 2,661 | 49 | 11 | 627 | 315 | 719 | 17 | 1 | 512 |
| 2-all-skipempty | 5 | idle | 2224 | 5,246 | 2,237 | 851 | 43 | 9 | 610 | 156 | 713 | 14 | 1 | 471 |
| 2-all-skipempty | 5 | memtier8 | 2080 | 6,726 | 2,957 | 1,611 | 50 | 11 | 596 | 167 | 700 | 17 | 1 | 491 |
| 2-all-skipempty | 100 | ab | 300 | 20,620 | 4,243 | 11,227 | 52 | 13 | 833 | 2,630 | 851 | 41 | 2 | 563 |
| 2-all-skipempty | 100 | idle | 300 | 7,648 | 1,904 | 3,012 | 48 | 9 | 686 | 520 | 765 | 92 | 1 | 474 |
| 2-all-skipempty | 100 | memtier8 | 300 | 6,925 | 2,286 | 1,978 | 54 | 11 | 709 | 431 | 769 | 42 | 1 | 500 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1636 | 0 | 0 | 123 | 625 | 724 | 10,067 | 8,063 |
| 1-all | 5 | idle | 1890 | 0 | 0 | 119 | 604 | 711 | 8,190 | 6,117 |
| 1-all | 5 | memtier8 | 1786 | 0 | 0 | 120 | 613 | 707 | 8,988 | 7,198 |
| 1-all | 100 | ab | 300 | 0 | 0 | 173 | 801 | 824 | 22,207 | 19,780 |
| 1-all | 100 | idle | 300 | 0 | 0 | 141 | 713 | 772 | 7,990 | 6,897 |
| 1-all | 100 | memtier8 | 306 | 0 | 0 | 162 | 775 | 806 | 10,016 | 8,851 |
| 2-all-skipempty | 5 | ab | 1854 | 0 | 0 | 137 | 627 | 719 | 8,097 | 6,008 |
| 2-all-skipempty | 5 | idle | 2224 | 0 | 0 | 142 | 610 | 713 | 5,246 | 3,943 |
| 2-all-skipempty | 5 | memtier8 | 2080 | 0 | 0 | 126 | 596 | 700 | 6,726 | 4,861 |
| 2-all-skipempty | 100 | ab | 300 | 0 | 0 | 165 | 833 | 851 | 20,620 | 18,201 |
| 2-all-skipempty | 100 | idle | 300 | 0 | 0 | 137 | 686 | 765 | 7,648 | 6,685 |
| 2-all-skipempty | 100 | memtier8 | 300 | 0 | 0 | 141 | 709 | 769 | 6,925 | 5,796 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get).

| epoch ms | workload | 1-all value | 1-all downtime ms | 2-all-skipempty value | 2-all-skipempty downtime ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 235.2 | 8.1 | 302.8 | 6.0 |
| 5 | memtier8 (ops) | 7,822.6 | 7.2 | 9,078.2 | 4.9 |
| 100 | ab (rps) | 1,554.2 | 19.8 | 1,666.1 | 18.2 |
| 100 | memtier8 (ops) | 20,220.0 | 8.9 | 21,900.8 | 5.8 |
