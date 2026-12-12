# 第一版比對規則（逐行、忽略行尾空白）對技藝競賽題目夠不夠

Jira：VC-162（map：VC-152）。日期：2026-12-12。

這份文件只記事實，不做決定。每個事實後面有來源。
「第一版規則」在這份文件中的意思是：用 stdin/stdout 判題，逐行比對，每一行忽略行尾空白，沒有特殊判題。
標「實測」的結果，是我用 Node.js 寫一個小腳本跑出來的。腳本的比對方法寫在第 2 節。

## 結論摘要（事實）

- 我讀了 5 份正式術科試題（110 到 114 學年度），共 95 個題目項目（去掉重複版本後是 92 題）。
- 這 92 題中，**0 題**需要浮點誤差，**0 題**有多組正確答案，**0 題**需要特殊判題。
- 有 **2 題**要求輸出空行（110 L、111 J）。學生照題目輸出，第一版規則可以判對。
- 正式比賽用 DOMjudge 8.3.1。它的預設比對比第一版規則**寬鬆**：它用 token 比對，不管空白的數量與空行，也不分大小寫。
- 所以風險不是「第一版規則太鬆」，而是「學生輸出和正式裁判機會判對的輸出，第一版規則可能判錯」。

## 0. 正式比賽怎麼判題

- 商業類程式設計職種的術科用 DOMjudge 判題，裁判機是 Linux。來源：https://hackmd.io/@biz-pg/rule
- 規則寫：「試題之輸出入資料均有其格式及範圍之要求，選手應依指定之格式及範圍作答。」規則沒有寫空白、空行或浮點誤差怎麼處理。來源：同上。
- 2026 年裁判機的 DOMjudge 版本是 8.3.1，Python 是 3.9.18。來源：https://hackmd.io/@biz-pg/2026versions
- 正式比賽的裁判機網址是 https://zerojudge.ntub.tw/ 。來源：https://hackmd.io/@biz-pg/scoreboard
- 歷屆比賽日期：114 學年度 12/02（臺南高商）、113 學年度 12/04（基隆商工）、112 學年度 11/29（高雄高商）、111 學年度（三重商工）、110 學年度（彰化高商）。來源：同上。

### DOMjudge 8.3.1 的預設比對程式

- 預設比對程式是 `compare.cc`。來源：https://github.com/DOMjudge/domjudge/blob/8.3.1/sql/files/defaultdata/compare/compare.cc
- 它的參數預設值是 `case_sensitive = false`、`space_change_sensitive = false`（第 142–143 行）。來源：同上。
- 它用 `std::isspace` 跳過空白，再一個 token 一個 token 比對（第 177–194 行）。所以空白的數量、行首空白、空行都不影響結果。來源：同上。
- 沒有 `case_sensitive` 時，它用不分大小寫的比對（第 234–240 行）。來源：同上。
- 浮點誤差只有在題目設定 `float_tolerance`、`float_absolute_tolerance` 或 `float_relative_tolerance` 時才有效。來源：同上（第 153–161 行）；規格說明：https://www.kattis.com/problem-package-format/spec/legacy.html
- 規格寫：沒有設定誤差時，「floating-point tokens are treated just like any other token and have to match exactly」。來源：同上。
- **未驗證：** 正式比賽的題目有沒有設定 `validator_flags` 或 `special_compare`。公開的題目頁只有 PDF 題本，看不到這個設定。

## 1. 公開的歷屆試題，以及每題的需求

### 找到的試題

- 以前的官方試題放在「全國高級中等學校技藝競賽資訊平臺」（`sci.me.ntnu.edu.tw`）。2026-12-12 這個網域查不到 DNS，無法下載。Wayback Machine 的存檔沒有程式設計的 zip。來源：https://web.archive.org/web/20220328112740/https://sci.me.ntnu.edu.tw/Contest/HistoryQuestionsList?c_class=2
- 正式裁判機的公開頁可以看到歷屆比賽的題目清單和 PDF 題本。我用的是下面 5 個比賽。來源：https://zerojudge.ntub.tw/public/problems （在頁面上方切換比賽）

| 學年度 | 裁判機上的比賽名稱 | 題目項目 | 去掉重複後 | 備註 |
| --- | --- | --- | --- | --- |
| 114 | `114_1202` | 19（A–S） | 19 | 日期和 114 學年度比賽日 12/02 相同 |
| 113 | `113_1204` | 19 | 17 | M2、P2 和 M、P 題本相同 |
| 112 | `112_1129` | 20 | 19 | K2 和 K 題本相同 |
| 111 | `111_1130` | 18（A1、A2、B–Q） | 18 | 題目和網友的 111 學年度解題相同 |
| 110 | `110_01` | 19（1102A–1102R，J1、J2） | 19 | J1、J2 時限不同，算 2 題 |

- 111、112 的 PDF 用 `pdftotext` 抽不出中文。我用英數字的範例輸出、題目名稱，以及直接讀 PDF 圖像的方式檢查。其他 3 份可以抽出文字。
- 111 的題目內容也和網友解題筆記相符。來源：https://hackmd.io/@huangtank/S10OFHSPp
- 110 的題目內容也和另一份解題筆記相符。來源：https://hackmd.io/lBp4jeOGQ2auBo1jDVXUag
- 裁判機上也有 103–109 年度的比賽（每份 8 題，共 56 題）。它們是舊格式（4 大題，每題 2 子題）。PDF 文字只抽出一部分，我只用關鍵字搜尋過，沒有逐題讀完。
- `111_1129`、`112_1128` 等其他比賽的身分不清楚（可能是練習或第一天測機）。我沒有算進統計。

### 需要浮點誤差的題目

在 5 份正式試題中：**沒有**。

- 113 K「四捨五入」要求「四捨五入至小數點以下第二位」，並寫明 `-0.00` 要輸出 `0.00`。輸出是固定格式的文字，不需要誤差。來源：https://zerojudge.ntub.tw/public/problems/406/statement （比賽 `113_1204`）
  - 注意：範例要求 `0.715` 輸出 `0.72`。實測：Node.js `(0.715).toFixed(2)` 得到 `0.71`。Python 的 `f"{0.715:.2f}"` 也是二進位捨入，結果相同（未在 Python 3.9 實測）。這是學生要照題目做十進位四捨五入的問題。浮點誤差也救不了它，因為差 0.01。
- 113 O「後序運算式求值」寫明「為避免小數誤差問題，運算結果必定為整數」。來源：https://zerojudge.ntub.tw/public/problems/411/statement
- 練習平台的「四則運算」也寫：「為了避免小數點誤差，所有的運算過程都不會產生小數點」。來源：https://hackmd.io/@biz-pg/example
- 103–109 年度：關鍵字搜尋沒有找到需要誤差的題目。108 F「循環小數」輸出的是字串（例如 `0.004(0)`），不是浮點數。來源：裁判機比賽 `108`。

**相關事實（練習題，不是正式試題）：** 裁判機管理者（臺北商業大學資管系）的 Python 教材有「公斤磅數」「磅數公斤」「BMI」題。題目寫「小數留2位，四捨五入」，但標準答案是 Python `round()` 的結果，例如 `45.4`、`454.0`、`100.0`。學生如果輸出 `45.40`，第一版規則和 DOMjudge 預設比對都會判錯。來源：https://hackmd.io/@biz-pg/python-in-out （「磅數公斤」對應 https://zerojudge.ntub.tw/public/problems/75 ）

### 有多組正確答案的題目

在 5 份正式試題中：**沒有**。出題者用以下方法讓答案唯一：

- 113 M「三個平方數的和」：「如果可能的答案不只一個，印出字典順序最小的」。來源：https://zerojudge.ntub.tw/public/problems/408/statement
- 113 E「眾數」：眾數可能不只一個，「需依照字典序從小到大排列」。來源：https://zerojudge.ntub.tw/public/problems/400/statement
- 113 L「手機之謎」：列出所有組合，「依照字典序降序排列」。來源：https://zerojudge.ntub.tw/public/problems/407/statement
- 114 K「電話客服中心」：可能的字母「依字母順序輸出於一列」。來源：https://zerojudge.ntub.tw/public/problems/484/statement
- 114 N「二維點排序」：先比 x 再比 y。來源：https://zerojudge.ntub.tw/public/problems/487/statement
- 111 I「字元出現次數」：次數相同時「ASCII值較大的先輸出」。來源：https://zerojudge.ntub.tw/public/problems/230/statement
- 112 P「魔術方陣」：3 個未知數有唯一解。來源：https://zerojudge.ntub.tw/public/problems/343/statement
- 109 G「錄音帶」：題目說要選歌，但只要求輸出總長度，不輸出選了哪些歌。來源：裁判機比賽 `109`，https://zerojudge.ntub.tw/public/problems （題號 10941）
- 108 E「出現次數最多的 DNA 序列」：「如果有多種，則輸出字典序最小」。來源：裁判機比賽 `108`。
- 非正式比賽 `111_1129` 的「兩索引相加等於目標」也寫「已經確保題目為只有唯一解」。來源：https://zerojudge.ntub.tw/public/problems/222/statement

### 需要不同空白處理的題目

| 學年度 | 題目 | 要求 | 來源 |
| --- | --- | --- | --- |
| 110 | L 質數 | 「每組測試資料後亦請空一列」；每個數前方有一空格 | https://zerojudge.ntub.tw/public/problems/182/statement |
| 111 | J 質數 | 「用空行分隔每列(組)的測試資料」（最後一組後面沒有空行） | https://zerojudge.ntub.tw/public/problems/241/statement |

- 學生照題目輸出空行時，第一版規則可以判對。
- 學生漏掉空行時，第一版規則判錯，DOMjudge 預設比對判對（見第 2 節）。
- 5 份試題中，沒有題目要求行首空白、靠右對齊、全形字元或全形空白。
- 多數題目寫「以空白分隔」或「每兩整數之間用一個空格隔開」。

## 2. 每一種需求的 mock 題目

### 實測方法

我用 Node.js 寫了三種比對：

- **第一版規則**：用 `\n` 分行（先把 `\r\n` 換成 `\n`），每行 `trimEnd()`，行數和每行都要相同。
- **第一版規則 + 刪掉結尾空行**：同上，但先刪掉最後面的空行。
- **DOMjudge 預設（模擬）**：用空白切 token，不分大小寫比對。這是依照 `compare.cc` 寫的簡化版，不是 DOMjudge 本身。

| 例子 | 第一版規則 | 第一版 + 刪結尾空行 | DOMjudge 預設（模擬） |
| --- | --- | --- | --- |
| A 浮點格式 | 錯 | 錯 | 錯 |
| B 多組答案 | 錯 | 錯 | 錯 |
| C 漏掉空行 | 錯 | 錯 | 對 |
| D 行首空白 | 錯 | 錯 | 對 |
| E 中間多一個空白 | 錯 | 錯 | 對 |
| F 結尾多一個換行 | 錯 | 對 | 對 |
| G 大小寫 | 錯 | 錯 | 對 |
| H 行尾全形空白 | 對 | 對 | 錯 |
| I 全形冒號 | 錯 | 錯 | 錯 |

來源：實測。

### A. 浮點誤差（mock：公斤換磅）

- 題目：輸入公斤數，輸出磅數，小數留 2 位。
- 輸入：`23.88`
- 標準答案：`52.6`（出題者用 `round(x, 2)` 產生）
- 學生輸出：`52.60`
- 第一版規則判錯，因為 `52.6` 和 `52.60` 是不同的字串。數值上兩者相同。
- 另一種情形：標準答案 `3.3333333333`，學生輸出 `3.333333333333333`。數值差小於 1e-9，字串仍然不同。

### B. 多組正確答案（mock：兩數和）

- 題目：給 n 個數和目標 t，輸出任意一組和為 t 的兩個數。
- 輸入：

```
4 5
1 2 3 4
```

- 標準答案：`1 4`
- 學生輸出：`2 3`
- 第一版規則判錯。兩組都是正確答案，要用程式檢查答案才能判對（特殊判題）。

### C. 空行（mock：仿 110 L）

- 題目：每組測試資料後空一列。
- 標準答案：

```
21 2: 5 7 11

18 2: 3 5 7 11

```

- 學生輸出（漏掉空行）：

```
21 2: 5 7 11
18 2: 3 5 7 11
```

- 第一版規則判錯，因為行數不同。DOMjudge 預設比對判對。

### D. 行首空白（mock：靠右對齊）

- 題目：把 1、12、123 靠右對齊，寬度 3。
- 標準答案：`␣␣1`、`␣12`、`123`（`␣` 是空白）
- 學生輸出：`1`、`12`、`123`
- 第一版規則判錯。這個例子中，題目真的要求對齊，所以判錯符合題意。DOMjudge 預設比對會判對。

### E. 中間的空白數量（mock：仿 113 J 3n+1）

- 標準答案：`3 10 5`
- 學生輸出：`3␣␣10 5`
- 第一版規則判錯。DOMjudge 預設比對判對。

### F. 結尾多一個空行

- 標準答案：`5` 後面一個換行。
- 學生輸出：`5` 後面兩個換行（例如 Python `print(x, end="\n\n")`）。
- 第一版規則如果不刪結尾空行，就判錯。第一版規則沒有寫結尾空行怎麼處理。

### G. 大小寫（mock：仿 114 F hello）

- 標準答案：`YES`
- 學生輸出：`yes`
- 第一版規則判錯。DOMjudge 預設比對**判對**，因為預設不分大小寫。題目要求的是 `YES`。

### H. 全形空白（U+3000）

- 標準答案：`OK`
- 學生輸出：`OK` 後面一個全形空白。
- 實測：JavaScript `trimEnd()` 會刪掉 U+3000，所以第一版規則判對。
- DOMjudge 用 C 的 `isspace`，它不把 U+3000 當成空白，所以判錯。
- Python `str.rstrip()` 也會刪掉 U+3000（未實測）。

### I. 全形標點

- 標準答案：`第1名：A`（全形冒號）
- 學生輸出：`第1名:A`（半形冒號）
- 三種比對都判錯。5 份正式試題的輸出都沒有全形字元，所以沒有實例。

## 3. 多少比例的題目需要特殊判題或較寬鬆的規則

| 範圍 | 題數 | 需要浮點誤差 | 多組答案 | 要求空行 | 需要特殊判題 |
| --- | --- | --- | --- | --- | --- |
| 110–114 正式試題（逐題讀過） | 92 | 0 | 0 | 2 | 0 |
| 103–109（只用關鍵字搜尋） | 56 | 0（未完全驗證） | 0（未完全驗證） | 未驗證 | 0（未完全驗證） |

- 依 110–114 的 92 題：需要特殊判題的比例是 **0 / 92**。
- 要求空行的題目是 **2 / 92（約 2%）**。學生照題目輸出時，第一版規則可以判對。
- 114 學年度的 19 題（A–S）：全部是整數或固定文字輸出，沒有浮點數、多組答案或空行。來源：https://zerojudge.ntub.tw/public/problems （比賽 `114_1202`，題號 474–492）
- 「第一版規則比正式裁判機嚴格」影響的是學生的輸出，不是題目。這個比例要看學生寫法，這份研究沒有資料可以估計。

### 資料的限制

- 正式試題的空白、大小寫處理，以正式裁判機的設定為準。我看不到每題的 `validator_flags`。
- 我沒有看到正式的測資檔，只看了題本的範例。測資裡有沒有行尾空白或多餘空行，未驗證。
- 111、112 的 PDF 中文抽不出來。我讀了其中幾題的 PDF 圖像，其他題靠範例輸出、題名和網友解題判斷。
- 103–109 只做了關鍵字搜尋。

## 來源清單

1. 比賽規則（110 學年度）：https://hackmd.io/@biz-pg/rule
2. 裁判機版本：https://hackmd.io/@biz-pg/2026versions
3. 成績公告與裁判機網址：https://hackmd.io/@biz-pg/scoreboard
4. 正式裁判機公開題目：https://zerojudge.ntub.tw/public/problems
5. DOMjudge 8.3.1 `compare.cc`：https://github.com/DOMjudge/domjudge/blob/8.3.1/sql/files/defaultdata/compare/compare.cc
6. Kattis 題目包格式（預設 output validator）：https://www.kattis.com/problem-package-format/spec/legacy.html
7. 練習平台 Python 教材：https://hackmd.io/@biz-pg/python-in-out
8. 練習平台語言範例：https://hackmd.io/@biz-pg/example
9. 111 學年度解題筆記：https://hackmd.io/@huangtank/S10OFHSPp
10. 110 學年度解題筆記：https://hackmd.io/lBp4jeOGQ2auBo1jDVXUag
11. 舊官方平台存檔：https://web.archive.org/web/20220328112740/https://sci.me.ntnu.edu.tw/Contest/HistoryQuestionsList?c_class=2
