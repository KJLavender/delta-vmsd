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

開著修正跑了兩次 10 分鐘的負載測試（Apache、Redis、fio 加資料驗證），最後再做 failover，兩次都通過。

另外看到但這裡沒有改的：primary 存裝置狀態時，約 0.3 ms 花在產生一份所有裝置的 JSON 描述（vmdesc），但 COLO 從來不會送出它。

## Repo 內容

| 路徑 | 內容 |
|---|---|
| `patches/` | 以 QEMU v11.1.3 為基礎的修改，用 `git am` 套用 |
| `scripts/delta_study.py` | 啟動一組 COLO、跑 workload、收集計時用的 trace |
| `scripts/analyze.py` | 把 trace 整理成 `results/summary.md` 和 CSV |
| `scripts/run_*.sh` | 上面那些數字的完整執行流程 |
| `scripts/harness/` | `colo.py`（啟動、關閉 COLO 和 failover）、`measure.py`（workload） |
| `results/` | 彙整表、每次 checkpoint 的 CSV、負載測試的 log |

各個 patch：

| Patch | 做什麼 |
|---|---|
| 0001 | 記錄每次 checkpoint 的裝置狀態大小、save/load 時間和停機時間 |
| 0002 | 論文的方法：virtqueue 狀態只送有在用的 queue |
| 0003 | 記錄兩邊 checkpoint 的每一個步驟，以及 secondary 上每個 section 的統計（只有在那個 trace event 打開時才做） |
| 0004 | vapic：ROM 位置沒變就保留映射（用 `QEMU_VAPIC_KEEP_ROM=1` 打開） |
| 0005 | COLO 連線關掉 Nagle（用 `QEMU_COLO_NODELAY=1` 打開） |

0004 和 0005 用環境變數開關，這樣同一個 binary 就能比較有開和沒開的差別。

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
   `scripts/run_phase1.sh`、`run_phase1b.sh`、`run_throughput.sh` 會跑完整的組合。它們也會等待並取得 host 鎖（`/root/colo/HOST_BUSY`），因為一台機器同時只能跑一組 COLO：這組 VM 用的是固定的 port、tap 裝置和 guest IP。

原始 trace log（`results/raw/`，約 85 MB）沒有放進 repo，重跑腳本就會重新產生。

## 限制

- 全部在一台電腦的 WSL2 巢狀 KVM 裡跑，絕對時間會比真正的伺服器高，請在同一張表裡比較。primary 和 secondary 之間走 loopback，換成真實網路會多出傳輸時間。
- Patch 0004、0005 是這個研究用的實驗，不是經過 QEMU 審查的修改。

## 授權

腳本：MIT。patch 修改的是 QEMU，跟著 QEMU 的授權，GPL-2.0-or-later。
