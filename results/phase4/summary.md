# COLO checkpoint study: results

Single host, WSL2 + nested KVM, QEMU v11.1.3 + thesis compact-vq patch (branch `delta-study`). Absolute times are higher than on bare metal; compare within a table.

## 1a. Primary: where the stop time goes (µs, mean over reps)

The primary VM is stopped for the whole `downtime`. `compare` is `colo_notify_compares_event()`; `wait loaded` is the wait for the secondary's VMSTATE_LOADED.

| label | epoch ms | workload | ckpts | downtime | repl | dev save | RAM | send | wait recv | compare | wait loaded |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1728 | 6,703 | 19 | 690 | 2,117 | 101 | 166 | 76 | 2,738 |
| 1-all | 5 | idle | 2108 | 4,580 | 19 | 666 | 323 | 98 | 151 | 75 | 2,479 |
| 1-all | 5 | memtier8 | 1915 | 5,829 | 19 | 680 | 1,147 | 104 | 158 | 75 | 2,629 |
| 1-all | 100 | ab | 300 | 18,589 | 20 | 781 | 10,079 | 114 | 234 | 81 | 6,045 |
| 1-all | 100 | idle | 302 | 5,734 | 20 | 750 | 759 | 112 | 149 | 78 | 2,861 |
| 1-all | 100 | memtier8 | 299 | 7,229 | 20 | 768 | 1,636 | 104 | 192 | 94 | 3,330 |
| 2-all-early | 5 | ab | 1726 | 4,430 | 19 | 691 | 2,637 | 101 | 217 | 75 | 0 |
| 2-all-early | 5 | idle | 2146 | 1,841 | 18 | 614 | 277 | 90 | 185 | 73 | 0 |
| 2-all-early | 5 | memtier8 | 2052 | 3,009 | 19 | 654 | 1,099 | 98 | 186 | 81 | 0 |
| 2-all-early | 100 | ab | 300 | 12,944 | 19 | 725 | 10,622 | 95 | 280 | 76 | 0 |
| 2-all-early | 100 | idle | 301 | 2,338 | 18 | 649 | 727 | 97 | 180 | 75 | 0 |
| 2-all-early | 100 | memtier8 | 305 | 3,566 | 18 | 666 | 1,575 | 109 | 193 | 77 | 0 |

## 1b. Secondary: where its stop time goes (µs, mean over reps)

`wait` = stopped, waiting for the primary's RAM; `lock` = sending VMSTATE_RECEIVED + taking the BQL; `start` includes `vm_start()`. The secondary sends VMSTATE_LOADED after `start`.

| label | epoch ms | workload | ckpts | stopped | wait | RAM recv | dev recv | lock | reset | RAM flush | dev load | repl | filters | start |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1728 | 8,800 | 3,123 | 2,855 | 64 | 12 | 729 | 366 | 836 | 24 | 1 | 545 |
| 1-all | 5 | idle | 2108 | 6,017 | 2,431 | 1,027 | 61 | 9 | 698 | 192 | 811 | 14 | 1 | 518 |
| 1-all | 5 | memtier8 | 1915 | 8,072 | 3,487 | 1,869 | 68 | 13 | 722 | 238 | 815 | 20 | 1 | 581 |
| 1-all | 100 | ab | 300 | 20,723 | 3,619 | 10,968 | 73 | 16 | 937 | 2,969 | 990 | 57 | 2 | 670 |
| 1-all | 100 | idle | 302 | 6,568 | 2,055 | 1,548 | 75 | 9 | 849 | 402 | 858 | 30 | 2 | 508 |
| 1-all | 100 | memtier8 | 299 | 8,722 | 2,844 | 2,457 | 69 | 15 | 899 | 596 | 935 | 47 | 1 | 621 |
| 2-all-early | 5 | ab | 1726 | 8,931 | 2,586 | 3,397 | 63 | 55 | 730 | 439 | 838 | 30 | 1 | 614 |
| 2-all-early | 5 | idle | 2146 | 5,486 | 2,172 | 930 | 53 | 52 | 636 | 176 | 773 | 21 | 1 | 499 |
| 2-all-early | 5 | memtier8 | 2052 | 7,163 | 2,732 | 1,794 | 61 | 53 | 678 | 214 | 817 | 28 | 1 | 618 |
| 2-all-early | 100 | ab | 300 | 22,112 | 4,609 | 11,475 | 57 | 60 | 904 | 3,032 | 1,030 | 64 | 2 | 677 |
| 2-all-early | 100 | idle | 301 | 6,489 | 2,007 | 1,415 | 60 | 53 | 780 | 410 | 916 | 39 | 2 | 519 |
| 2-all-early | 100 | memtier8 | 305 | 7,899 | 2,467 | 2,289 | 72 | 53 | 799 | 562 | 841 | 61 | 1 | 593 |

## 1d. Secondary: memory map rebuilds per checkpoint (mean)

`reset` / `load` = commits that rebuilt the flat views or ioeventfds during the checkpoint reset / device load; with QEMU_COLO_BATCH_MR=1 both are 0 and the one deferred commit takes `commit` µs.

| label | epoch ms | workload | ckpts | reset rebuilds | load rebuilds | commit µs | reset µs | dev load µs | stopped µs | primary downtime µs |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-all | 5 | ab | 1728 | 0 | 0 | 243 | 729 | 836 | 8,800 | 6,703 |
| 1-all | 5 | idle | 2108 | 0 | 0 | 253 | 698 | 811 | 6,017 | 4,580 |
| 1-all | 5 | memtier8 | 1915 | 0 | 0 | 257 | 722 | 815 | 8,072 | 5,829 |
| 1-all | 100 | ab | 300 | 0 | 0 | 420 | 937 | 990 | 20,723 | 18,589 |
| 1-all | 100 | idle | 302 | 0 | 0 | 232 | 849 | 858 | 6,568 | 5,734 |
| 1-all | 100 | memtier8 | 299 | 0 | 0 | 237 | 899 | 935 | 8,722 | 7,229 |
| 2-all-early | 5 | ab | 1726 | 0 | 0 | 178 | 730 | 838 | 8,931 | 4,430 |
| 2-all-early | 5 | idle | 2146 | 0 | 0 | 172 | 636 | 773 | 5,486 | 1,841 |
| 2-all-early | 5 | memtier8 | 2052 | 0 | 0 | 168 | 678 | 817 | 7,163 | 3,009 |
| 2-all-early | 100 | ab | 300 | 0 | 0 | 200 | 904 | 1,030 | 22,112 | 12,944 |
| 2-all-early | 100 | idle | 301 | 0 | 0 | 285 | 780 | 916 | 6,489 | 2,338 |
| 2-all-early | 100 | memtier8 | 305 | 0 | 0 | 161 | 799 | 841 | 7,899 | 3,566 |

## 1c. Throughput and downtime (separate timing-only run)

Mean over reps; ab = requests/s (concurrency 100), memtier8 = ops/s (8 clients, 4 threads, 1:9 set/get).

| epoch ms | workload | 1-all value | 1-all downtime ms | 2-all-early value | 2-all-early downtime ms |
|---:|---|---:|---:|---:|---:|
| 5 | ab (rps) | 198.5 | 6.7 | 346.9 | 4.4 |
| 5 | memtier8 (ops) | 6,294.5 | 5.8 | 11,081.2 | 3.0 |
| 100 | ab (rps) | 1,080.2 | 18.6 | 1,495.6 | 12.9 |
| 100 | memtier8 (ops) | 16,762.3 | 7.2 | 21,108.2 | 3.6 |
