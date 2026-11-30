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

0004 到 0007 用環境變數開關，這樣同一個 binary 就能比較有開和沒開的差別。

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
   `scripts/run_phase1.sh`、`run_phase1b.sh`、`run_throughput.sh`、`run_phase2.sh`、`run_risk.sh`、`run_phase3.sh` 會跑完整的組合。它們也會等待並取得 host 鎖（`/root/colo/HOST_BUSY`），因為一台機器同時只能跑一組 COLO：這組 VM 用的是固定的 port、tap 裝置和 guest IP。

原始 trace log（`results/raw/`，約 85 MB）沒有放進 repo，重跑腳本就會重新產生。

## 限制

- 全部在一台電腦的 WSL2 巢狀 KVM 裡跑，絕對時間會比真正的伺服器高，請在同一張表裡比較。primary 和 secondary 之間走 loopback，換成真實網路會多出傳輸時間。
- Patch 0004 到 0007 是這個研究用的實驗，不是經過 QEMU 審查的修改。0006 的重開機和 VGA 切換測試涵蓋了我想得到的情況，不是每一種裝置都測過。
- 0007 的前提是：所有寫進疊加檔的資料都會經過那個疊加檔的 block 節點，並讓它的寫入計數增加。如果有寫入繞過這個節點，或以後 QEMU 改了這個計數的行為，這個前提就不成立。
- guest 映像檔開著 Ubuntu 的自動更新，它可能在量測途中重啟 Redis，讓 memtier 的連線斷掉。harness 現在會在每次開機後把它停掉（`scripts/harness/colo.py` 的 `quiet_guest()`），但之前有些量測可能有被它影響。

## 授權

腳本：MIT。patch 修改的是 QEMU，跟著 QEMU 的授權，GPL-2.0-or-later。
