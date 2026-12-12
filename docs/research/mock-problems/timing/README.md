# 用 mock 的 E、N、S 題目量 Python 和 C 的執行時間

Jira：VC-161（map：VC-152）。日期：2026-12-12。

這份文件只記錄數字和建議，不做最後決定。
數字是在一台 Windows 11 電腦上實測的結果。學校電腦可能比較慢，所以只能當參考。

## 一句話結論

- **C（unkernel + tcc）**：可以用。最慢的測資（N large）在 Chrome 中約 2–2.4 秒，比本機 C 慢約 20–43 倍。
- **Python（Pyodide）**：可以用。最慢的測資（`input()` 迴圈）在 Chrome 中約 1.2–2.4 秒，比本機 CPython 慢約 4–8 倍。
- **Python（unkernel 中的 python3）**：大型測資太慢。`input()` 迴圈在 Chrome 中要 23–35 秒，比本機慢約 80–125 倍。
- **time_limit_ms 預設值的建議**：每一筆測資 5,000 ms，只算學生程式的執行時間（見第 6 節）。

## 1. 環境

| 項目 | 版本 |
|---|---|
| 作業系統 | Windows 11 Pro |
| 瀏覽器 | Chrome 158（Windows），localhost，頁面沒有 cross-origin isolated |
| Node | v24.19.0，加 `--experimental-wasm-jspi` |
| unkernel | `0.3.0-261211-8c60aa6`，映像檔 `alpine-tccpy.erofs`（VC-159 建的 tcc + python3 映像檔），`memoryMiB: 512`，inline 模式 |
| Pyodide | `314.0.8`（Python 3.14）。在 Chrome 中放在 module Web Worker 中執行 |
| 本機 Python | CPython 3.13.0 |
| 本機 C 編譯器 | zig 0.17.1 的 `zig cc`（clang）。這台電腦沒有 gcc，所以用它代替 gcc |

## 2. 量法

- 測資是 `mock-problems` 的 15 筆（E、N、S 各 5 筆）。大型測資用 `make_tests.py` 產生，sha256 和 `manifest.md` 相同。
- 每一個組合執行 3 次，記錄中位數（毫秒）。
- 每一次都比對輸出和 `.out`。全部 3 × 5 × 14 個組合的輸出都正確。
- unkernel 的時間是一次 `vm.exec()` 的時間：從送出 stdin 到收完 stdout。VM 已經開機，所以不含開機時間。
- unkernel 的 C 先用 `tcc -o` 編譯一次，再執行編譯好的檔案（「tcc 執行」）。也量了 `tcc -run`（每次編譯加執行）。
- Pyodide 的時間是一次 `runPython()` 的時間，每次用新的 globals。stdin 用 `read(buf)` handler，stdout 用 `write(buf)` handler（VC-154）。不含 `loadPyodide()` 的時間。
- 本機的時間是從開行程到結束的時間，**包含行程啟動**：CPython 約 70 ms，C 約 7 ms。算倍數時先減掉這個時間。

## 3. C 的結果（毫秒）

| 題目 | 測資 | 本機 -O2 | 本機 -O0 | Node tcc 執行 | Node tcc -run | Chrome tcc 執行 | Chrome tcc -run |
|---|---|---:|---:|---:|---:|---:|---:|
| E | 編譯 | 235 | 9,781* | 35.8 | | 87.6 | |
| E | small-1 | 49.6 | 69 | 1.8 | 14.6 | 6.6 | 47.6 |
| E | small-2 | 7 | 8.7 | 2.6 | 16.7 | 5 | 38.6 |
| E | small-3 | 7.2 | 8.4 | 2.5 | 16.3 | 3.1 | 43.4 |
| E | large-1 | 6.8 | 7.3 | 5.1 | 18.7 | 13.8 | 53.3 |
| E | large-2 | 8.8 | 7.1 | 4.1 | 17.5 | 10.7 | 51 |
| N | 編譯 | 217 | 391 | 25.2 | | 80.5 | |
| N | small-1 | 50.6 | 47.5 | 1.6 | 20.2 | 6.7 | 62.2 |
| N | small-2 | 7.7 | 7 | 1.8 | 21.8 | 4.7 | 47.9 |
| N | small-3 | 7 | 7.9 | 2 | 22.9 | 6.2 | 64 |
| N | large-1 | 75.9 | 86.5 | 807 | 821 | 2,155 | 2,135 |
| N | large-2 | 54.5 | 64 | 841 | 976 | 2,029 | 2,365 |
| S | 編譯 | 229 | 460 | 34.6 | | 105 | |
| S | small-1 | 50.6 | 65.2 | 3.5 | 31.7 | 7.5 | 63.2 |
| S | small-2 | 7.7 | 9.3 | 1.4 | 24.9 | 8.4 | 69.9 |
| S | small-3 | 6.8 | 7.5 | 1.5 | 22.9 | 5.4 | 84 |
| S | large-1 | 52.8 | 59.4 | 343 | 384 | 898 | 1,029 |
| S | large-2 | 51.4 | 59.6 | 361 | 376 | 879 | 979 |

\* 第一次用 zig 時要建快取，所以 E 的 -O0 編譯特別慢。本機的編譯時間含 zig 的啟動，只供參考。

- tcc 編譯一題約 25–35 ms（Node），80–105 ms（Chrome）。
- 每一筆測資各跑一次 `tcc -run`，比先編譯再執行多約 15–60 ms。測資多時，先編譯一次比較快。
- 只送 stdin 再收 stdout（`cat`，2.1 MB）只要約 24 ms。`wc -c` 約 100 ms。所以大型測資的時間主要是計算，不是 stdin/stdout 的傳送（`node-diag.mjs`）。
- 把輸入檔放在 VM 中，輸出到 `/dev/null`：N large-1 641 ms，S large-1 215 ms（Node）。這是不含傳送的計算時間。

## 4. Python 的結果（毫秒）

| 題目 | 測資 | 本機 sol.py | 本機 sol_input.py | Node Pyodide sol.py | Node Pyodide sol_input.py | Chrome Pyodide sol.py | Chrome Pyodide sol_input.py | Node unkernel sol.py | Node unkernel sol_input.py | Chrome unkernel sol.py | Chrome unkernel sol_input.py |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E | small-1 | 71.3 | 84.8 | 2.9 | 2.4 | 3 | 2.5 | 259 | 218 | 700 | 642 |
| E | small-2 | 77 | 66.6 | 2 | 1.3 | 6.5 | 5.2 | 192 | 194 | 578 | 608 |
| E | small-3 | 68.1 | 64.8 | 1.6 | 1.1 | 2.7 | 2.3 | 201 | 192 | 574 | 561 |
| E | large-1 | 79.1 | 69.4 | 2.6 | 2.6 | 7.6 | 8.1 | 201 | 243 | 619 | 750 |
| E | large-2 | 72.9 | 63.9 | 1.9 | 3.8 | 6.5 | 6.1 | 206 | 225 | 645 | 662 |
| N | small-1 | 77.9 | 66.8 | 1.3 | 0.9 | 2.3 | 1.5 | 185 | 183 | 610 | 584 |
| N | small-2 | 69.1 | 68.6 | 1.2 | 0.8 | 2.7 | 1.5 | 194 | 191 | 581 | 565 |
| N | small-3 | 71.2 | 69.8 | 1.2 | 0.9 | 5.3 | 3.8 | 185 | 184 | 562 | 599 |
| N | large-1 | 184 | 358 | 156 | 453 | 637 | 1,721 | 1,822 | 6,606 | 5,300 | 23,137 |
| N | large-2 | 148 | 300 | 143 | 440 | 549 | 1,452 | 2,018 | 6,996 | 6,243 | 22,695 |
| S | small-1 | 93.4 | 74.5 | 2.8 | 1.5 | 5.2 | 4.2 | 245 | 237 | 696 | 725 |
| S | small-2 | 66.9 | 75.4 | 1.7 | 1.6 | 6.4 | 4.4 | 249 | 238 | 705 | 693 |
| S | small-3 | 66.3 | 70.6 | 1.8 | 1.6 | 6.4 | 3.4 | 228 | 244 | 681 | 684 |
| S | large-1 | 190 | 350 | 139 | 481 | 384 | 1,297 | 2,881 | 9,389 | 9,286 | 34,994 |
| S | large-2 | 239 | 359 | 153 | 453 | 389 | 1,177 | 2,758 | 9,604 | 9,843 | 30,743 |

Chrome Pyodide 跑了兩次。上表是第一次。第二次的大型測資如下，差很多：

| 測資 | sol.py | sol_input.py |
|---|---:|---:|
| N large-1 | 507 | 2,358 |
| N large-2 | 906 | 1,708 |
| S large-1 | 567 | 1,893 |
| S large-2 | 630 | 2,133 |

- 在 unkernel 中，`python3 -c pass` 約 0.2 秒（Node），0.6 秒（Chrome）。所以每一筆小測資也要 0.6–0.7 秒。
- Pyodide 不用為每一筆測資開新的行程，所以小測資只要幾毫秒。

## 5. 和本機比較，慢幾倍

本機時間先減掉行程啟動的時間（CPython 約 70 ms，C 約 7 ms）。只用大型測資（N、S）。

| 執行方式 | Node | Chrome |
|---|---|---|
| C：unkernel tcc 對本機 -O2 | 7–18 倍 | 20–43 倍 |
| Python sol.py：Pyodide 對 CPython | 0.9–1.8 倍 | 2–12 倍 |
| Python sol_input.py：Pyodide 對 CPython | 1.6–1.9 倍 | 4–8 倍 |
| Python sol.py：unkernel python3 對 CPython | 16–26 倍 | 46–80 倍 |
| Python sol_input.py：unkernel python3 對 CPython | 23–34 倍 | 80–125 倍 |

`input()` 迴圈加 `print()` 和 `sys.stdin.read()` 加一次輸出相比：

| 執行方式 | `sol_input.py` 比 `sol.py` 慢 |
|---|---|
| 本機 CPython | 1.5–2.0 倍 |
| Pyodide（Node） | 2.9–3.5 倍 |
| Pyodide（Chrome） | 1.9–4.6 倍 |
| unkernel python3 | 3.1–4.4 倍 |

注意事項：

- Chrome 比 Node 慢約 2.5–4 倍，兩次之間的差也大。原因沒有查。可能的原因是 Chrome 擴充功能的 debugger 連在這個分頁上。學生的瀏覽器沒有它，所以可能比較快。這一點**未驗證**。
- 學生大多用 `input()` 迴圈。所以預設值要用 `sol_input.py` 的數字來算。

## 6. time_limit_ms 預設值的建議

建議（不是最後決定）：

1. 計時只算學生程式的執行時間。不算 unkernel 開機、Pyodide 載入和 tcc 編譯的時間。
2. 每一筆測資的預設值是 **5,000 ms**。C 和 Python（Pyodide）用相同的預設值。
3. 老師出題時用參考解答在瀏覽器中執行一次。最慢的一筆超過預設值的一半時，提醒老師加大時間限制。

理由：

- Chrome 中最慢的參考解答約 2.4 秒（C 的 N large-2 `tcc -run`，Pyodide 的 N large-1 `sol_input.py`）。5,000 ms 約是它的 2 倍。學校電腦比較慢時，還有空間。
- DOMjudge 的時間限制以本機的執行時間為準。瀏覽器中的 C 慢約 20–43 倍，所以不能直接用正式比賽的時間限制。
- 如果 Python 用 unkernel 中的 python3，`input()` 迴圈要 23–35 秒。這時要 60,000 ms 以上，學生要等很久。這是選擇 Python 執行環境時的一個事實。
- 這個值只用 3 題 mock 題目算出。拿到正式試卷後要再量一次。

## 檔案

全部在這個資料夾（`docs/research/mock-problems/timing/`）：

- `bench-core.mjs`：量測的共用程式，Node 和瀏覽器都用。
- `node-bench.mjs`：在 Node 中量 unkernel（`unkernel`）和 Pyodide（`pyodide`）。
- `node-diag.mjs`：分開 stdin/stdout 傳送和計算的時間。
- `native-bench.py`：本機 CPython 和 `zig cc`（-O2、-O0）。
- `server.mjs`、`page.html`、`py-worker.mjs`：瀏覽器測試（port 8161）。在頁面上按按鈕，結果用 `POST /save` 寫成 JSON。
- `summarize.mjs`：用 JSON 產生 `tables.md`。
- `results-*.json`：原始數字。`results-browser-pyodide-run2.json` 是 Chrome Pyodide 的第二次。第一次的數字在 `tables-run1.md`。

### 重新量測

1. 在 `mock-problems` 執行 `python make_tests.py`，產生大型測資。
2. 用 VC-159 的 `img/build.sh` 建 `alpine-tccpy.erofs`，放在 `timing/img/`。或設定 `UNKERNEL_IMG`（Node）和 `IMG_DIR`（server）。
3. 在 `timing/` 執行 `npm install unkernel@0.3.0-261211-8c60aa6 pyodide@314.0.8`。
4. 執行 `node --experimental-wasm-jspi node-bench.mjs unkernel` 和 `node --experimental-wasm-jspi node-bench.mjs pyodide`。
5. 執行 `python native-bench.py`。沒有 `python -m ziglang` 時，用 `ZIG_CC` 設定編譯器指令。
6. 執行 `node server.mjs`。在 Chrome 中開 `http://localhost:8161/`，按「unkernel inline」和「Pyodide worker」。
7. 執行 `node summarize.mjs`。
