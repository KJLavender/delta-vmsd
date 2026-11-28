# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-nodelay | 5 | ab | 1158 | 15,420 | 18 | 976 | 2,009 | 92 | 168 | 75 | 11,245 |
| 1-nodelay | 5 | idle | 1311 | 13,020 | 18 | 969 | 331 | 95 | 158 | 73 | 10,677 |
| 1-nodelay | 5 | memtier8 | 1242 | 14,513 | 19 | 969 | 1,073 | 96 | 166 | 74 | 11,014 |
| 1-nodelay | 100 | ab | 300 | 28,589 | 20 | 1,006 | 8,296 | 96 | 235 | 78 | 17,607 |
| 1-nodelay | 100 | idle | 300 | 16,980 | 18 | 1,003 | 601 | 91 | 158 | 73 | 14,242 |
| 1-nodelay | 100 | memtier8 | 300 | 18,724 | 18 | 974 | 1,376 | 92 | 165 | 74 | 14,736 |
| 2-nodelay-batch | 5 | ab | 1544 | 8,910 | 19 | 955 | 2,106 | 96 | 147 | 75 | 4,740 |
| 2-nodelay-batch | 5 | idle | 1738 | 6,593 | 18 | 932 | 299 | 93 | 141 | 71 | 4,427 |
| 2-nodelay-batch | 5 | memtier8 | 1688 | 8,014 | 19 | 954 | 1,135 | 99 | 145 | 74 | 4,638 |
| 2-nodelay-batch | 100 | ab | 300 | 21,429 | 21 | 1,093 | 10,725 | 101 | 182 | 79 | 7,908 |
| 2-nodelay-batch | 100 | idle | 300 | 10,516 | 18 | 1,032 | 2,723 | 98 | 149 | 77 | 5,722 |
| 2-nodelay-batch | 100 | memtier8 | 305 | 9,305 | 18 | 1,048 | 1,594 | 104 | 150 | 74 | 5,270 |
| 3-fixes | 5 | ab | 1286 | 12,542 | 18 | 624 | 1,981 | 95 | 160 | 72 | 8,823 |
| 3-fixes | 5 | idle | 1445 | 10,176 | 18 | 613 | 301 | 93 | 160 | 71 | 8,324 |
| 3-fixes | 5 | memtier8 | 1395 | 11,630 | 18 | 615 | 1,085 | 96 | 157 | 71 | 8,627 |
| 3-fixes | 100 | ab | 300 | 26,867 | 19 | 670 | 9,699 | 96 | 182 | 74 | 15,144 |
| 3-fixes | 100 | idle | 301 | 13,593 | 18 | 646 | 631 | 97 | 156 | 74 | 11,196 |
| 3-fixes | 100 | memtier8 | 299 | 16,408 | 18 | 653 | 1,659 | 98 | 157 | 71 | 12,536 |
| 4-fixes-batch | 5 | ab | 1582 | 8,394 | 19 | 620 | 2,156 | 91 | 159 | 74 | 4,626 |
| 4-fixes-batch | 5 | idle | 1858 | 6,153 | 18 | 596 | 259 | 88 | 137 | 72 | 4,293 |
| 4-fixes-batch | 5 | memtier8 | 1706 | 7,430 | 18 | 616 | 1,080 | 94 | 141 | 72 | 4,478 |
| 4-fixes-batch | 100 | ab | 300 | 20,774 | 18 | 678 | 10,500 | 82 | 374 | 74 | 7,700 |
| 4-fixes-batch | 100 | idle | 301 | 7,312 | 18 | 683 | 583 | 86 | 145 | 74 | 4,980 |
| 4-fixes-batch | 100 | memtier8 | 300 | 10,238 | 19 | 667 | 2,535 | 92 | 189 | 73 | 5,678 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-nodelay | 5 | ab | 1158 | 17,504 | 3,138 | 3,038 | 57 | 11 | 2,805 | 1,402 | 4,204 | 2,293 | 2 | 553 |
| 1-nodelay | 5 | idle | 1311 | 14,814 | 2,745 | 1,342 | 58 | 9 | 2,615 | 1,136 | 4,094 | 2,292 | 2 | 522 |
| 1-nodelay | 5 | memtier8 | 1242 | 16,652 | 3,463 | 2,087 | 61 | 11 | 2,819 | 1,248 | 4,133 | 2,267 | 2 | 562 |
| 1-nodelay | 100 | ab | 300 | 30,957 | 3,875 | 9,419 | 58 | 15 | 6,293 | 3,851 | 4,340 | 2,466 | 2 | 638 |
| 1-nodelay | 100 | idle | 300 | 18,063 | 2,134 | 1,640 | 58 | 8 | 4,875 | 1,866 | 4,481 | 2,425 | 2 | 573 |
| 1-nodelay | 100 | memtier8 | 300 | 19,842 | 2,639 | 2,393 | 59 | 11 | 5,136 | 2,137 | 4,412 | 2,477 | 2 | 576 |
| 2-nodelay-batch | 5 | ab | 1544 | 11,145 | 3,223 | 3,104 | 62 | 11 | 689 | 338 | 781 | 2,278 | 1 | 521 |
| 2-nodelay-batch | 5 | idle | 1738 | 8,488 | 2,721 | 1,268 | 57 | 9 | 638 | 131 | 762 | 2,273 | 1 | 504 |
| 2-nodelay-batch | 5 | memtier8 | 1688 | 10,157 | 3,313 | 2,126 | 64 | 11 | 679 | 213 | 769 | 2,314 | 1 | 525 |
| 2-nodelay-batch | 100 | ab | 300 | 23,772 | 3,895 | 11,887 | 66 | 15 | 863 | 2,874 | 904 | 2,462 | 2 | 623 |
| 2-nodelay-batch | 100 | idle | 300 | 11,720 | 2,126 | 3,799 | 62 | 9 | 828 | 718 | 875 | 2,587 | 2 | 516 |
| 2-nodelay-batch | 100 | memtier8 | 305 | 10,603 | 2,563 | 2,683 | 70 | 13 | 817 | 553 | 830 | 2,384 | 2 | 537 |
| 3-fixes | 5 | ab | 1286 | 15,012 | 3,460 | 2,652 | 59 | 11 | 2,701 | 1,228 | 2,152 | 2,237 | 1 | 510 |
| 3-fixes | 5 | idle | 1445 | 12,496 | 3,149 | 956 | 55 | 9 | 2,596 | 892 | 2,130 | 2,213 | 1 | 495 |
| 3-fixes | 5 | memtier8 | 1395 | 14,142 | 3,695 | 1,739 | 60 | 11 | 2,713 | 1,062 | 2,122 | 2,222 | 1 | 518 |
| 3-fixes | 100 | ab | 300 | 28,629 | 2,980 | 10,434 | 61 | 14 | 6,029 | 3,923 | 2,267 | 2,342 | 2 | 576 |
| 3-fixes | 100 | idle | 301 | 14,614 | 2,043 | 1,316 | 62 | 10 | 4,467 | 1,725 | 2,176 | 2,296 | 2 | 518 |
| 3-fixes | 100 | memtier8 | 299 | 17,803 | 2,835 | 2,353 | 63 | 11 | 5,043 | 2,238 | 2,380 | 2,337 | 2 | 540 |
| 4-fixes-batch | 5 | ab | 1582 | 10,682 | 3,156 | 2,838 | 54 | 12 | 656 | 322 | 753 | 2,249 | 1 | 512 |
| 4-fixes-batch | 5 | idle | 1858 | 8,328 | 3,081 | 890 | 52 | 9 | 615 | 124 | 732 | 2,209 | 1 | 492 |
| 4-fixes-batch | 5 | memtier8 | 1706 | 9,593 | 3,311 | 1,738 | 57 | 12 | 645 | 196 | 743 | 2,243 | 1 | 523 |
| 4-fixes-batch | 100 | ab | 300 | 23,170 | 3,973 | 11,447 | 44 | 17 | 821 | 2,881 | 859 | 2,394 | 2 | 569 |
| 4-fixes-batch | 100 | idle | 301 | 8,347 | 2,027 | 1,304 | 52 | 10 | 772 | 362 | 826 | 2,335 | 2 | 509 |
| 4-fixes-batch | 100 | memtier8 | 300 | 11,423 | 2,388 | 3,297 | 54 | 13 | 788 | 992 | 838 | 2,378 | 2 | 522 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-nodelay | 5 | ab | 1158 | 10 | 13 | 0 | 2,805 | 4,204 | 17,504 | 15,420 |
| 1-nodelay | 5 | idle | 1311 | 10 | 13 | 0 | 2,615 | 4,094 | 14,814 | 13,020 |
| 1-nodelay | 5 | memtier8 | 1242 | 10 | 13 | 0 | 2,819 | 4,133 | 16,652 | 14,513 |
| 1-nodelay | 100 | ab | 300 | 10 | 13 | 0 | 6,293 | 4,340 | 30,957 | 28,589 |
| 1-nodelay | 100 | idle | 300 | 10 | 13 | 0 | 4,875 | 4,481 | 18,063 | 16,980 |
| 1-nodelay | 100 | memtier8 | 300 | 10 | 13 | 0 | 5,136 | 4,412 | 19,842 | 18,724 |
| 2-nodelay-batch | 5 | ab | 1544 | 0 | 0 | 136 | 689 | 781 | 11,145 | 8,910 |
| 2-nodelay-batch | 5 | idle | 1738 | 0 | 0 | 124 | 638 | 762 | 8,488 | 6,593 |
| 2-nodelay-batch | 5 | memtier8 | 1688 | 0 | 0 | 140 | 679 | 769 | 10,157 | 8,014 |
| 2-nodelay-batch | 100 | ab | 300 | 0 | 0 | 180 | 863 | 904 | 23,772 | 21,429 |
| 2-nodelay-batch | 100 | idle | 300 | 0 | 0 | 198 | 828 | 875 | 11,720 | 10,516 |
| 2-nodelay-batch | 100 | memtier8 | 305 | 0 | 0 | 150 | 817 | 830 | 10,603 | 9,305 |
| 3-fixes | 5 | ab | 1286 | 10 | 11 | 0 | 2,701 | 2,152 | 15,012 | 12,542 |
| 3-fixes | 5 | idle | 1445 | 10 | 11 | 0 | 2,596 | 2,130 | 12,496 | 10,176 |
| 3-fixes | 5 | memtier8 | 1395 | 10 | 11 | 0 | 2,713 | 2,122 | 14,142 | 11,630 |
| 3-fixes | 100 | ab | 300 | 10 | 11 | 0 | 6,029 | 2,267 | 28,629 | 26,867 |
| 3-fixes | 100 | idle | 301 | 10 | 11 | 0 | 4,467 | 2,176 | 14,614 | 13,593 |
| 3-fixes | 100 | memtier8 | 299 | 10 | 11 | 0 | 5,043 | 2,380 | 17,803 | 16,408 |
| 4-fixes-batch | 5 | ab | 1582 | 0 | 0 | 128 | 656 | 753 | 10,682 | 8,394 |
| 4-fixes-batch | 5 | idle | 1858 | 0 | 0 | 123 | 615 | 732 | 8,328 | 6,153 |
| 4-fixes-batch | 5 | memtier8 | 1706 | 0 | 0 | 124 | 645 | 743 | 9,593 | 7,430 |
| 4-fixes-batch | 100 | ab | 300 | 0 | 0 | 162 | 821 | 859 | 23,170 | 20,774 |
| 4-fixes-batch | 100 | idle | 301 | 0 | 0 | 147 | 772 | 826 | 8,347 | 7,312 |
| 4-fixes-batch | 100 | memtier8 | 300 | 0 | 0 | 152 | 788 | 838 | 11,423 | 10,238 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get).

| epoch ms | workload | 1-nodelay value | 1-nodelay downtime ms | 2-nodelay-batch value | 2-nodelay-batch downtime ms | 3-fixes value | 3-fixes downtime ms | 4-fixes-batch value | 4-fixes-batch downtime ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | ab (rps) | 151.9 | 15.4 | 227.2 | 8.9 | 166.8 | 12.5 | 252.6 | 8.4 |
| 5 | memtier8 (ops) | 4,774.1 | 14.5 | 6,942.9 | 8.0 | 5,245.9 | 11.6 | 7,425.2 | 7.4 |
| 100 | ab (rps) | 1,126.3 | 28.6 | 1,416.3 | 21.4 | 878.3 | 26.9 | 1,542.1 | 20.8 |
| 100 | memtier8 (ops) | 17,917.8 | 18.7 | 20,180.6 | 9.3 | 18,630.7 | 16.4 | 19,567.1 | 10.2 |
