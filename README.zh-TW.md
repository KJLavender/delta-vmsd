# delta-vmsd

[English](README.md) | **繁體中文**

這個 repo 量測 QEMU COLO 每次 checkpoint 的時間花在哪裡，並測試怎麼縮短。COLO 是 QEMU 的容錯模式：主要（primary）和備援（secondary）兩台虛擬機同時在跑，每隔幾毫秒 primary 就暫停一下，把這段時間的變化複製給 secondary，再繼續執行。這個暫停就是 guest 感受到的停機時間，停得越短，guest 跑得越快。

它是我碩士論文《優化虛擬機之虛擬設備同步機制以降低 NCU-MFTVM 虛擬機之停機時間》（中央大學，2025）的延伸。論文把每次 checkpoint 裡「裝置狀態」那一塊縮小了。裝置狀態在 QEMU 裡叫 VMSD，指的是網卡、硬碟這些虛擬裝置存下來的狀態。原本的想法是再往前一步：只送跟上一次 checkpoint 相比有變的 bytes。量完發現這樣幾乎省不到時間，真正的成本在別的地方。

## 結果

環境：一台電腦（Ryzen 7 9800X3D），Windows 11 + WSL2 巢狀 KVM，QEMU v11.1.3 加上論文的 patch，primary 和 secondary 在同一台機器上。Guest 是 Ubuntu 24.04，1 vCPU、1 GB 記憶體，virtio-net + virtio-blk。

每次 checkpoint 的 primary 停機時間（guest 閒置，checkpoint 間隔 5 ms）：

| 版本 | 停機時間 | 30 秒內 checkpoint 數 |
|---|---:|---:|
| 論文的 patch | 44.2 ms | 557 |
| + COLO 連線關掉 Nagle | 11.5 ms | 1360 |
| + 關掉 Nagle + vapic 修正 | 9.7 ms | 1514 |

Guest 裡服務的吞吐量（2 次平均）：

| checkpoint 間隔 | Workload | 論文的 patch | + 關掉 Nagle | + 關掉 Nagle + vapic 修正 |
|---|---|---:|---:|---:|
| 100 ms | Apache，每秒請求數 | 822 | 1,520 | 1,593 |
| 100 ms | Redis（memtier），每秒操作數 | 11,906 | 19,250 | 19,780 |
| 5 ms | Apache，每秒請求數 | 2.5 | 208 | 237 |
| 5 ms | Redis（memtier），每秒操作數 | 0.5 | 5,778 | 6,566 |

1. **固定 44 ms 的停機來自 TCP，不是裝置狀態。** COLO 透過 migration 連線傳一些很小的控制訊息，而這條連線沒有關掉 Nagle 演算法（只有 multifd 有關）。secondary 先送「收到了」，大約 14 ms 後再送「載入完成」。第二則訊息要等 primary 回覆第一則的 ACK 才送得出去，而 Linux 會把這個 ACK 延遲最多 40 ms。所以不管裝置數、checkpoint 間隔，有沒有加論文的 patch，停機都卡在約 44 ms。關掉 Nagle（`TCP_NODELAY`）後降到 11.5 ms。
2. **修好之後，裝置狀態變成停機時間裡最大的一塊**（save 0.9 ms + load 3.8 ms，約 41%）。這跟論文「checkpoint 間隔很短時，裝置狀態最關鍵」的結論一致，但在 COLO 上要先解決 TCP 的問題才看得到。
3. **只送有變的 bytes 不值得做。** 36 個裝置 section 裡約 30 個在兩次 checkpoint 之間完全沒變，每次 73.5 KB 可以縮到 1 KB 以下。但整包 73.5 KB 本來就不到 0.1 ms 就送完，不到停機時間的 1%。
4. **沒變的裝置不要重新載入，這件事值得做。** secondary 每次載入前會先 reset 所有裝置。36 個 section 裡約 29 個，送來的 bytes 跟 secondary 自己存出來的一模一樣，而這些 section 佔了約 80% 的載入時間。
5. **載入時間大部分來自同一個裝置。** vapic 裝置（`kvm-tpr-opt`）每次載入都會把自己的 ROM 映射拿掉再加回同一個位置，等於重建兩次記憶體映射。位置沒變就保留映射之後，secondary 的裝置載入從 4.1 ms 降到 2.1 ms，停機從 11.5 ms 降到 9.7 ms。

### 第二輪：記憶體映射從更新 23 次變成 1 次

追 reset 和載入為什麼慢的時候，找到一個更通用的修法。reset 會把每個 PCI 裝置的記憶體窗口（BAR）、ROM 映射和 ioeventfd 拆掉，載入時再裝回去，而且大多裝回原本的位置。每拆或裝一次，QEMU 就要重建一次記憶體映射並通知 KVM：每次 checkpoint 的 reset 會做 10 次，載入會做 13 次。Patch 0006 把 reset、RAM flush 和載入包在同一個記憶體交易裡，QEMU 只在最後套用一次前後真正的差異。

這一輪也關掉了 vmdesc。那是 primary 每次 checkpoint 都會產生、但 COLO 從來不會送出的一份所有裝置的 JSON 描述（`-machine pc,suppress-vmdesc=on`，不用改程式）。

環境相同，guest 閒置，checkpoint 間隔 5 ms。這一輪的對照組比第一輪慢一點，請在這張表裡比較：

| 版本 | 停機時間 | secondary reset | secondary 裝置載入 |
|---|---:|---:|---:|
| 關掉 Nagle | 13.0 ms | 2.6 ms | 4.1 ms |
| 關掉 Nagle + vapic 修正 + 關掉 vmdesc | 10.2 ms | 2.6 ms | 2.1 ms |
| 關掉 Nagle + 單一交易 | 6.6 ms | 0.6 ms | 0.8 ms |
| 以上全部 | 6.2 ms | 0.6 ms | 0.7 ms |

最後那一次套用大約 0.12 ms。它也涵蓋了 vapic 修正省下的大部分時間，因為 vapic 的成本正是同一種記憶體映射重建。全部開啟時，checkpoint 間隔 5 ms 下 Redis（memtier）從每秒 4,774 次操作變成 7,425 次。關掉 vmdesc 讓 primary 存裝置狀態的時間從 0.97 ms 降到 0.61 ms。

跑了三次 10 分鐘的負載測試（Apache、Redis、fio 加資料驗證），每次最後都做 failover，三次都通過：只開 vapic 修正、關掉 Nagle + vapic 修正、全部一起開。

用了單一交易之後，交易結束前裝置載入看到的是 reset 之前的記憶體映射。為了確認 guest 真的搬動映射時還是正確，`scripts/risk_test.py` 會在 COLO 下讓 guest 重開機 3 次（韌體會重新設定所有 PCI BAR 和 ROM），接著在 checkpoint 間隔 20 ms 下讓 guest 把 VGA 卡的記憶體解碼關掉再打開 6,000 次，最後做 failover。每一步之後都檢查 COLO 還在跑、Apache 和 Redis 有回應、fio 能寫入並驗證資料。有開單一交易和沒開的對照版本，全部檢查都通過（`results/risk/`）。

### 第三輪：沒寫入就不清空 replication 磁碟

第二輪之後，secondary 最大的一步是磁碟 replication 的 checkpoint，大約 2.2 ms。COLO 的 secondary 會把 guest 的磁碟寫入先放在兩個小的 qcow2 疊加檔裡，叫 active disk 和 hidden disk。每次 checkpoint QEMU 都會把兩個清空，每個大約 1 ms，就算 guest 從上次 checkpoint 到現在什麼都沒寫也一樣。checkpoint 間隔很短的時候，大部分 checkpoint 都是這種情況。

Patch 0007 在每個疊加檔清空後記下它的寫入計數（`write_gen`）。下次 checkpoint 時如果計數沒變，代表沒有寫入、檔案還是空的，就跳過這一步。

環境相同，兩個版本都開著第二輪的全部修改，2 次平均：

| checkpoint 間隔 | workload | 第二輪全開 | + 沒寫入就不清空 |
|---|---|---:|---:|
| 5 ms | 閒置，停機時間 | 6.1 ms | 3.9 ms |
| 5 ms | Apache，每秒請求數 | 235 | 303 |
| 5 ms | Redis（memtier），每秒操作數 | 7,823 | 9,078 |
| 100 ms | Apache，每秒請求數 | 1,554 | 1,666 |
| 100 ms | Redis（memtier），每秒操作數 | 20,220 | 21,901 |

replication 這一步從 2.2 ms 降到 0.1 ms 以下。跑 Apache 或 Redis 時寫入比較頻繁，疊加檔比較常需要清空，所以 100 ms 間隔下的改善比較小。

因為 0007 跳過的是磁碟的步驟，我在全部開啟的情況下跑了 7 次 10 分鐘負載測試加 failover。每次 failover 後的磁碟檢查都通過：failover 前寫進去的 Redis key 和檔案都完整，fio 也能寫入並驗證新資料。其中 3 次還是被判定失敗，原因是 memtier 跑到一半跟 Redis 的連線斷掉。後來查到是 guest 裡 Ubuntu 的自動更新重啟了 Redis（見「限制」），不是 patch 造成的。harness 改成開機後關掉自動更新之後，接下來 2 次都通過，連線也沒有斷（`results/phase3/soak-all-skipempty-7.log` 和 `-8.log`）。

### 第四輪：secondary 載入時，primary 先繼續跑

第三輪之後，primary 停機時間的大部分是在等 secondary 回「載入完成」，大約 2.5 ms。這段時間 secondary 要 reset 裝置、載入新狀態、做磁碟 checkpoint，然後重新開始執行。primary 其實不用等這些做完。只要 secondary 已經收到完整的狀態（「已收到」），primary 就可以繼續跑。客戶端也不會提早看到任何東西：colo-compare 會把 primary 新送出的網路封包扣住，等 secondary 送出一樣的封包才放行，而 secondary 要重新開始執行後才會送封包。Patch 0008 讓 primary 收到「已收到」就繼續跑，「載入完成」改到下一次 checkpoint 開始時再讀。

磁碟的部分要特別小心。primary 一開始跑，它的磁碟寫入就會透過 NBD（COLO 用來同步磁碟寫入的網路區塊裝置協定）送到 secondary。secondary 在清空疊加檔之前不能套用這些寫入，不然 failover 需要的舊資料備份就會不見。我第一版讓 secondary 拿著 QEMU 的主鎖，以為這樣就能擋住 NBD，結果擋不住：清空疊加檔時會跑同一個事件迴圈來等 I/O，而 NBD 的請求就是在這個迴圈裡處理的。短的測試一跑就抓到了，因為 qcow2 回報疊加檔在清空的同時被寫入。修正後的版本從送出「已收到」之前開始 drain 整個 block layer，直到磁碟 checkpoint 做完。drain 的期間，NBD server 不會接新的請求。

環境相同，兩個版本都開著前幾輪的全部修改，同一次執行，2 次平均：

| checkpoint 間隔 | workload | 第三輪全開 | + primary 不等「載入完成」 |
|---|---|---:|---:|
| 5 ms | 閒置，停機時間 | 4.6 ms | 1.8 ms |
| 5 ms | Apache，每秒請求數 | 199 | 347 |
| 5 ms | Redis（memtier），每秒操作數 | 6,295 | 11,081 |
| 100 ms | 閒置，停機時間 | 5.7 ms | 2.3 ms |
| 100 ms | Apache，每秒請求數 | 1,080 | 1,496 |
| 100 ms | Redis（memtier），每秒操作數 | 16,762 | 21,108 |

這天主機比第三輪時慢（同一個版本，這裡是 6,295，第三輪是 9,078），請在這張表裡比較。

兩次 10 分鐘負載測試加 failover 都通過，磁碟檢查全部通過，memtier 也沒有斷線。重開機和 VGA 切換的測試也通過了。這個測試第一次跑的時候有一項沒過，因為 guest 裡的切換迴圈沒在 2 分鐘內跑完。加上進度計數後再跑，開這個 patch 的版本 467 秒跑完，沒開的版本 658 秒跑完，兩次所有檢查都通過。兩邊的 guest 都一直有進度，只是比第二輪時慢，所以第一次的失敗來自時間限制，不是 patch 造成的。

為了測在新的這段時間裡 failover 的情況，`scripts/failover_test.py` 在 checkpoint 間隔 5 ms 下讓 guest 一直寫磁碟，隨機等 5 到 15 秒後 kill primary，讓 secondary 接手，再檢查寫入程式用到的每一個區塊。每個區塊的內容是序號、奈秒時間和亂數，所以死掉的 primary 在較新 epoch 寫的資料，不會被誤認成 secondary 自己寫的。寫入程式在每次寫之前和寫完各在 guest 記憶體裡記一筆 log，這份 log 會跟著 checkpoint 一起回滾。磁碟上的每個區塊都必須和這份 log 對得上。故意寫壞一個區塊時，檢查程式抓得到。所有輪次都通過：開 0008 跑 10 輪、沒開跑 4 輪，以及開 0008 加上比較慢的 secondary（只開 NODELAY 和 0008）跑 10 輪。後面這組的 secondary 大部分時間都在載入，所以大部分的 kill 會發生在它載入的時候。

### 第五輪：一直沒量到的那段暫停

量了 `vm_stop()` 和 `vm_start()` 之後，發現上面所有數字都漏了一段。primary 的停機時間 trace 是在 `vm_stop()` 回傳之後才開始算，但 guest 在 `vm_stop()` 裡面就已經停了，之後 `vm_stop()` 還要跑每個裝置的 VM 狀態 handler、drain 並 flush 磁碟。在第四輪的版本上，這段每次 checkpoint 大約 2 ms，一直沒被算進去。更早的版本也是用同樣的方式量的，包括一開始的 44 ms，所以它們的停機時間也都沒算到 stop；只是我只在第四輪的版本上實際量過 stop 的長度。各版本之間的比較仍然成立，因為每個版本都用同樣的方式量。從這裡開始，表格改成顯示完整的暫停時間：`stop` 加上原本的 `downtime`。

stop 的時間大部分花在 virtio 上。VM 停止時，每個 virtio 裝置都會把自己的 ioeventfd 從 KVM 拆掉，啟動時再註冊回去。ioeventfd 是 guest 寫入「這個 queue 有新工作了」的通知，不用整個退出到使用者空間就能傳到 QEMU。virtio-blk 另外還會拆掉再裝回它的中斷路徑（irqfd）。一個 virtio-net 加一個 virtio-blk，每次 checkpoint 就要呼叫 16 次 `KVM_IOEVENTFD`、4 次 `KVM_IRQFD`、4 次 `KVM_SET_GSI_ROUTING`，在這台機器上大約 1.5 ms。checkpoint 其實不需要這些：vCPU 停住時，guest 本來就沒辦法發出這些通知。

Patch 0010 讓 primary 在 COLO checkpoint 停止時，把這些註冊留在 KVM 裡。QEMU 只是先不處理通知，並把停止前已經進來的那個通知處理掉，跟原本的 stop 一樣。啟動時再把 handler 接回去，檢查一次每個 queue。要注意的地方：

- virtio-blk 在每次磁碟 drain 結束後都會把 handler 接回去，而 `vm_stop()` 在跑完 handler 之後馬上就會 drain。暫停期間它必須保持拆開，不然 VM 停著的時候它還會接新的請求。
- 中間被 reset 的裝置（例如 guest 重開機）會被 reset 完整停止，所以啟動時走原本的流程。
- secondary 不用這個做法。它每次載入前都會 reset 所有裝置，而這個 reset 是在 patch 0006 的單一記憶體交易裡跑的。我第一版也讓 secondary 暫停裝置，結果 reset 先把 ioeventfd 的檔案關掉，延後的交易才去拆除註冊，QEMU 在第一次 checkpoint 就 abort 了。
- 如果 primary 停著的時候 secondary 死掉，failover 之後 primary 要能把裝置重新啟動。我第一版只在 COLO 還在跑的時候才走這個簡化的啟動流程，failover 之後裝置就會沒有 handler。現在 `failover_test.py --kill secondary` 也會測這個方向。

Patch 0009 是用來找出這些問題的 trace event（`scripts/profile_stopstart.py`）。

環境相同，兩個版本都開著前幾輪的全部修改（包括 0008），同一次執行，2 次平均。暫停時間包含 `vm_stop()`：

| checkpoint 間隔 | workload | 第四輪全開 | + 保留 ioeventfd |
|---|---|---:|---:|
| 5 ms | 閒置，暫停時間 | 3.6 ms | 2.1 ms |
| 5 ms | Apache，每秒請求數 | 463 | 519 |
| 5 ms | Redis（memtier），每秒操作數 | 12,336 | 14,096 |
| 100 ms | 閒置，暫停時間 | 3.9 ms | 2.6 ms |
| 100 ms | Apache，每秒請求數 | 1,844 | 1,918 |
| 100 ms | Redis（memtier），每秒操作數 | 22,386 | 22,617 |

間隔 100 ms 且有負載時，暫停主要花在複製 RAM，所以那裡的改善很小。

開著 0010 的所有檢查都通過：兩次 10 分鐘負載測試加 failover（VM 另外加了 virtio-serial、virtio-rng、virtio-balloon、virtio-scsi）、重開機和 VGA 切換測試（迴圈 386 秒跑完），以及 checkpoint 間隔 5 ms 下 30 輪 failover：10 輪 kill primary、10 輪 kill secondary、10 輪關掉 early resume 再 kill secondary。最後這組的 primary 會停著等 secondary 載入，所以大部分的 kill 會發生在 primary 的裝置暫停的時候。後兩組的每一輪，primary 自己接手之後 guest 都繼續在寫，代表它的 virtqueue 有恢復正常運作。

### 第六輪：checkpoint 停止時不 flush 磁碟

第五輪之後，primary 的 stop 裡最大的一塊是 `bdrv_flush_all()`，大約 0.46 ms。`vm_stop()` 會把每個磁碟 flush 到穩定儲存，在 primary 上還會透過 NBD 送一個 flush 給 secondary。checkpoint 需要的是 flush 前面那一步 drain，讓每個寫入在兩邊都完成，但不需要 flush。guest 自己發出的 flush 請求還是照常處理，所以對 guest 承諾的事情沒有改變。而故障後倖存的那一邊是透過自己的 page cache 讀磁碟，不用 flush 也看得到每個已完成的寫入。Patch 0011 在停止到 COLO checkpoint 狀態時跳過這個 flush。

環境相同，兩個版本都開著前幾輪的全部修改，同一次執行，2 次平均：

| checkpoint 間隔 | workload | 第五輪全開 | + 停止時不 flush |
|---|---|---:|---:|
| 5 ms | 閒置，暫停時間 | 2.1 ms | 1.6 ms |
| 5 ms | Apache，每秒請求數 | 520 | 542 |
| 5 ms | Redis（memtier），每秒操作數 | 14,641 | 15,291 |
| 100 ms | 閒置，暫停時間 | 2.6 ms | 2.1 ms |
| 100 ms | Apache，每秒請求數 | 1,778 | 1,809 |
| 100 ms | Redis（memtier），每秒操作數 | 22,778 | 22,956 |

兩次 10 分鐘負載測試加 failover，以及 checkpoint 間隔 5 ms 下 20 輪 failover（兩邊各 kill 10 次）都通過，所有磁碟檢查也都通過。

### 第七輪：論文的做法，往下一層用

stop 降到約 0.26 ms 之後，primary 暫停時間裡最大的一步變成存裝置狀態（約 0.6 ms）。QEMU 內建的 `vmstate_downtime_save` trace event 可以看到每個 section 花多少時間（`scripts/profile_save.py`）：virtio-net 和 virtio-blk 各約 0.2 ms，佔了 save 的三分之二，其他裝置都在 0.02 ms 以下。

論文的 patch（0002）已經讓 virtio 不再存全部 1024 個可能 queue 的 virtqueue 狀態。但每個 virtio 裝置底下的 PCI transport 還有自己一份每個 queue 的狀態（大小、是否啟用、ring 位址），這份還是把 1024 個項目全部存下來，每個裝置約 28 KB，而且是一個欄位一個欄位地存。Patch 0012 把論文的做法用在這份狀態上：新的 subsection 只帶真正存在的 queue（第一個大小為 0 的 queue 之前的所有 queue），完整的那份就不再送。接收端其他 queue 維持 reset 後的值，而送出端沒用到的 queue 也是這個值。前提是 guest 不會去設定不存在的 queue；Linux 不會這樣做。只有在論文的 `x-compact-vq-state` 打開、並設定 `QEMU_VIRTIO_COMPACT_EXTRA=1` 時才會送；接收端兩種格式都能讀。

每個裝置的 save 時間從約 200 µs 降到 6 µs（virtio-net）和 2 µs（virtio-blk）。環境相同，兩個版本都開著前幾輪的全部修改，同一次執行，2 次平均：

| checkpoint 間隔 | workload | 第六輪全開 | + compact transport 狀態 |
|---|---|---:|---:|
| 5 ms | 閒置，暫停時間 | 1.60 ms | 1.21 ms |
| 5 ms | 閒置，存裝置狀態 | 0.58 ms | 0.19 ms |
| 5 ms | Apache，每秒請求數 | 543 | 550 |
| 5 ms | Redis（memtier），每秒操作數 | 15,062 | 15,715 |
| 100 ms | 閒置，暫停時間 | 2.17 ms | 1.77 ms |
| 100 ms | Redis（memtier），每秒操作數 | 22,950 | 23,049 |

兩次 10 分鐘負載測試加 failover、20 輪 failover（兩邊各 kill 10 次），以及重開機和 VGA 切換測試都通過。重開機時 guest 會重新設定每個 queue，所以這個測試也涵蓋了 queue 狀態在兩次 checkpoint 之間改變的情況。

間隔 5 ms、閒置時剩下約 1.2 ms 的暫停，分成：stop（0.25 ms，主要是暫停 vCPU）、save 前從 KVM 讀 vCPU 狀態（約 0.15 ms，每次都必須做）、其餘的裝置狀態（約 0.03 ms）、RAM（0.21 ms）、等 secondary 回「已收到」（0.18 ms）、`vm_start()`（0.16 ms），以及送出狀態和通知 colo-compare（各約 0.07 ms）。每一塊現在都很小，之後能再省的也會很有限。

### 第八輪：secondary 這條路走不通

secondary 自己的 stop 每次 checkpoint 約 6.5 ms，幾乎都花在把 virtio 的 ioeventfd 從 KVM 拆掉，而且這在 secondary 上比在 primary 上慢很多。我原本以為這可能是限制吞吐量的原因，因為 secondary 停著的時候不會送出任何封包。Patch 0010 的做法在 secondary 上行不通（它每次載入前都會 reset 所有裝置），所以我改成讓 secondary 的 virtio 裝置不使用 ioeventfd（`COLO_SEC_ARGS="-global virtio-pci.ioeventfd=off"`，是 harness 的選項，不用改程式）。secondary 的 stop 降到約 0.3 ms。

結果反而變差。同樣設 5 ms，checkpoint 變成約 2.7 倍那麼頻繁，因為原本 secondary 的 stop 一直在拉長每個週期，而 primary 在這段時間照常執行；memtier 從每秒 14,460 次降到 3,719 次。在 checkpoint 頻率差不多的情況下比較（一般版本 5 ms，關掉 ioeventfd 的版本 13 ms），還是比較慢：memtier 14,133 對 12,878 次/秒，Apache 467 對 342 個請求/秒。沒有 ioeventfd 時，secondary 處理 guest 的每個通知都要完整退出到 QEMU，所以它跟不上，colo-compare 扣住 primary 封包的時間就更長。所以 secondary 的 stop 並不是瓶頸，這個改動也不放進最後的設定。實驗結果在 `results/phase8/` 和 `results/phase8-rate/`；用這個設定跑的負載、failover 和風險測試都有通過。

## Repo 內容

| 路徑 | 內容 |
|---|---|
| `patches/` | 以 QEMU v11.1.3 為基礎的修改，用 `git am` 套用 |
| `scripts/delta_study.py` | 啟動一組 COLO、跑 workload、收集計時用的 trace |
| `scripts/analyze.py` | 把 trace 整理成 `results/summary.md` 和 CSV |
| `scripts/run_*.sh` | 上面那些數字的完整執行流程 |
| `scripts/harness/` | `colo.py`（啟動、關閉 COLO 和 failover）、`measure.py`（workload） |
| `results/` | 第一輪：彙整表、每次 checkpoint 的 CSV、負載測試的 log |
| `results/phase2/` | 第二輪（單一交易、關掉 vmdesc） |
| `results/risk/` | 單一交易的重開機和 VGA 切換測試 |
| `results/phase3/` | 第三輪（沒寫入就不清空 replication 磁碟）和它的負載測試 log |
| `results/phase4/` | 第四輪（primary 不等「載入完成」），負載測試和風險測試的 log |
| `results/phase5/` | 第五輪（保留 ioeventfd）、`vm_stop()`/`vm_start()` 的 profile、負載、failover 和風險測試的 log |
| `results/phase6/` | 第六輪（checkpoint 停止時不 flush）、負載和 failover 測試的 log |
| `results/phase7/` | 第七輪（compact transport 狀態）、每個 section 的 save profile、負載、failover 和風險測試的 log |
| `results/phase8/`、`results/phase8-rate/` | 第八輪（secondary 不用 ioeventfd，沒有採用） |

各個 patch：

| Patch | 做什麼 |
|---|---|
| 0001 | 記錄每次 checkpoint 的裝置狀態大小、save/load 時間和停機時間 |
| 0002 | 論文的方法：virtqueue 狀態只送有在用的 queue |
| 0003 | 記錄兩邊 checkpoint 的每一個步驟，以及 secondary 上每個 section 的統計（只有在那個 trace event 打開時才做） |
| 0004 | vapic：ROM 位置沒變就保留映射（用 `QEMU_VAPIC_KEEP_ROM=1` 打開） |
| 0005 | COLO 連線關掉 Nagle（用 `QEMU_COLO_NODELAY=1` 打開） |
| 0006 | secondary 的 reset + 載入包成單一記憶體交易（用 `QEMU_COLO_BATCH_MR=1` 打開），並記錄每次 checkpoint 重建記憶體映射的次數 |
| 0007 | 從上次 checkpoint 到現在沒有寫入時，不清空 secondary 的 replication 疊加檔（用 `QEMU_REPLICATION_SKIP_EMPTY=1` 打開） |
| 0008 | secondary 收到狀態後 primary 就繼續跑，不等它載入完；secondary 在磁碟 checkpoint 做完前 drain 磁碟（兩邊都要設 `QEMU_COLO_EARLY_RESUME=1`） |
| 0009 | 計時用的 trace event：`vm_stop()`、`vm_start()`、每個 VM 狀態 handler、virtio 的 ioeventfd 變動、每個 KVM VM ioctl |
| 0010 | primary 在 checkpoint 停止時，把 virtio 的 ioeventfd 和 irqfd 留在 KVM 裡（用 `QEMU_COLO_LIGHT_STOP=1` 打開） |
| 0011 | COLO checkpoint 停止時跳過 `vm_stop()` 的磁碟 flush（用 `QEMU_COLO_NO_STOP_FLUSH=1` 打開） |
| 0012 | virtio-pci 每個 queue 的 transport 狀態只送存在的 queue（用 `QEMU_VIRTIO_COMPACT_EXTRA=1` 打開，需要論文的 `x-compact-vq-state`） |

0004 到 0008、0010 到 0012 用環境變數開關，這樣同一個 binary 就能比較有開和沒開的差別。

## 怎麼跑

需要 Linux（或 WSL2）加 KVM、root 權限，host 上要有 `ab`（apache2-utils）和 `memtier_benchmark`。

1. 編譯加了 patch 的 QEMU：
   ```bash
   git clone https://gitlab.com/qemu-project/qemu.git && cd qemu
   git checkout v11.1.3 && git am /path/to/delta-vmsd/patches/*.patch
   ./configure --target-list=x86_64-softmmu --enable-kvm --enable-slirp \
       --enable-replication --enable-trace-backends=log --disable-docs
   make -j$(nproc)
   ```
2. 準備 guest 映像檔放在 `/root/colo/img/golden.qcow2`（或用 `COLO_IMG` 指定）：Ubuntu 24.04，`redis-server` 監聽所有位址，裝好 `apache2` 和 `fio`，固定 IP 192.168.100.10，root 可以用 `/root/.ssh/id_ed25519` 這把金鑰 SSH 登入。
3. 用 root 跑量測：
   ```bash
   export QEMU_BUILD=/path/to/qemu/build
   python3 scripts/delta_study.py --label study --epochs 5,100 \
       --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir results
   QEMU_COLO_NODELAY=1 python3 scripts/delta_study.py --label nodelay --no-stats \
       --epochs 5,100 --workloads idle,ab,memtier8 --reps 3 --duration 30 --out-dir results
   python3 scripts/analyze.py results
   ```
   `scripts/run_phase1.sh`、`run_phase1b.sh`、`run_throughput.sh`、`run_phase2.sh`、`run_risk.sh`、`run_phase3.sh`、`run_phase4.sh`、`run_phase5.sh`、`run_phase6.sh`、`run_phase7.sh` 會跑完整的組合。它們也會等待並取得 host 鎖（`/root/colo/HOST_BUSY`），因為一台機器同時只能跑一組 COLO：這組 VM 用的是固定的 port、tap 裝置和 guest IP。

原始 trace log（`results/raw/`，約 85 MB）沒有放進 repo，重跑腳本就會重新產生。

## 限制

- 全部在一台電腦的 WSL2 巢狀 KVM 裡跑，絕對時間會比真正的伺服器高，請在同一張表裡比較。primary 和 secondary 之間走 loopback，換成真實網路會多出傳輸時間。
- Patch 0004 到 0012 是這個研究用的實驗，不是經過 QEMU 審查的修改。
- 0012 和論文的 patch 一樣，假設 guest 不會去設定裝置沒有的 queue。這種寫入不會被複製到 secondary。
- 0011 的前提是 COLO 的故障模型：一台主機故障，另一台繼續跑。如果兩台主機同時斷電，guest 沒 flush 過的寫入可能會遺失（這本來就是 guest 要預期的），但磁碟映像檔也不會再在每次 checkpoint 時 flush。0006 的重開機和 VGA 切換測試涵蓋了我想得到的情況，不是每一種裝置都測過。
- 前四輪的停機時間都沒算到 `vm_stop()`（見第五輪）。在第四輪的版本上這段大約是每次 checkpoint 2 ms；開了 patch 0010 之後大約 0.7 ms。
- 0010 只對使用 virtio 通用 ioeventfd 處理的裝置和 virtio-blk 實作，其他裝置（例如 virtio-scsi）還是走原本的 stop。測試時有 virtio-net、virtio-blk、virtio-serial、virtio-rng、virtio-balloon 和 virtio-scsi，沒有測 vhost 或 iothread。
- 0008 改變了 primary 和 secondary 執行的先後。`scripts/failover_test.py` 會在隨機時間點 kill primary 再檢查磁碟，但沒辦法指定剛好在哪一刻。全部開啟時，「primary 已經在跑、secondary 還在載入」這段時間在大約 7 ms 的 checkpoint 週期裡只佔約 2 ms，所以另外用比較慢的 secondary 跑了一組，讓這段時間佔週期的大部分。開著 0008 的 24 次隨機 failover 都通過，代表這段時間出問題的可能性很低，但不能證明完全沒有。
- 0007 的前提是：所有寫進疊加檔的資料都會經過那個疊加檔的 block 節點，並讓它的寫入計數增加。如果有寫入繞過這個節點，或以後 QEMU 改了這個計數的行為，這個前提就不成立。
- guest 映像檔開著 Ubuntu 的自動更新，它可能在量測途中重啟 Redis，讓 memtier 的連線斷掉。harness 現在會在每次開機後把它停掉（`scripts/harness/colo.py` 的 `quiet_guest()`），但之前有些量測可能有被它影響。

## 授權

腳本：MIT。patch 修改的是 QEMU，跟著 QEMU 的授權，GPL-2.0-or-later。
