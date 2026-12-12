# Mock 的 E、N、S 題目和測資產生器（VC-160）

114 學年度的試卷檔案還沒有拿到。這個資料夾用 3 題 mock 題目代替 E、N、S，給計時測試（VC-161）使用。
題目內容是自己出的。只有輸入的大小和試卷相同。

## 題目

| 題目 | 內容 | 大小 | 測什麼 |
|---|---|---|---|
| [E. 成績統計](E/statement.md) | 找最高分、及格人數、總分 | n ≤ 1,000 行 | 一般大小的題目 |
| [N. 二維點排序](N/statement.md) | 先比 x 再比 y，排序後輸出 | 10 萬個點，輸出也是 10 萬行 | 大型輸入和大型輸出 |
| [S. 連通區塊](S/statement.md) | 連通區塊的數目和最大區塊的點數 | 10 萬個點，20 萬條邊 | 大型輸入，小輸出 |

全部是整數或固定文字輸出，和 114 學年度的 19 題相同（見 VC-162）。

## 每一題的檔案

- `statement.md`：題目、輸入輸出格式、範例。
- `sol.py`：Python 參考解答。用 `sys.stdin.buffer.read()` 一次讀入，用一次 `sys.stdout.write()` 輸出。
- `sol_input.py`：同一個解法，用 `input()` 迴圈加 `print()`。VC-161 要比較這兩種寫法。
- `sol.c`：C 參考解答。用 `scanf` 和 `printf`。
- `gen.py`：測資產生器。`CASES` 列出每一筆測資的名稱、seed 和參數。
- `tests/`：產生的測資。`small-*` 有 commit。`large-*` 沒有 commit，要用 `make_tests.py` 產生。

每一題有 5 筆測資：

- `small-1`：題目的範例。
- `small-2`、`small-3`：小型的隨機測資，包含邊界（n = 1 或 m = 0）。
- `large-1`、`large-2`：大型測資，大小是題目的上限。
  - N `large-2` 的座標範圍是 -50 到 50，所以有很多相同的 x 和相同的點。
  - S `large-2` 是一條打亂順序的長鏈加上隨機的邊，所以 union-find 的樹比較深。

## 產生測資

1. 安裝一個 C 編譯器。預設用 `gcc`。
2. 在這個資料夾執行 `python make_tests.py`。
3. 沒有 gcc 時，執行 `python make_tests.py --cc "python -m ziglang cc"`（先 `pip install ziglang`）。
4. 用 [manifest.md](manifest.md) 中的 sha256 確認測資相同。

`make_tests.py` 用每一題的 seed 產生 `.in`，用 `sol.py` 產生 `.out`。
然後它執行 `sol_input.py` 和 `sol.c`，確認輸出和 `.out` 完全相同。不同時，它停下來並顯示錯誤。

產生器用 `random.Random(seed)` 和 `randint`、`choice`、`shuffle`。這些函式在 Python 3.2 以後的結果不變。

## 已確認的事

- 2026-12-12 在 Windows 11 執行：Python 3.13.0，C 編譯器是 zig 0.17.1（`zig cc -O2`）。
- 15 筆測資中，三個參考解答的輸出都相同。
- 測資的行數和 bytes 見 [manifest.md](manifest.md)。

本機的執行時間（只供參考，含啟動行程的時間，不是 VC-161 的正式量測）：

| 測資 | sol.py | sol_input.py | sol.c |
|---|---:|---:|---:|
| N large-1 | 0.22 s | 0.38 s | 0.09 s |
| N large-2 | 0.16 s | 0.34 s | 0.06 s |
| S large-1 | 0.21 s | 0.34 s | 0.06 s |
| S large-2 | 0.19 s | 0.36 s | 0.05 s |

E 的每一筆都在 0.12 s 以下。
