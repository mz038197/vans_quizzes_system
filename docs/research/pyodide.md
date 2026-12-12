# Pyodide 在 Web Worker 中執行學生的 Python 程式

Jira：VC-154（map：VC-152）。日期：2026-12-12。

這份文件只記事實，不做決定。每個事實後面有來源。
標「實測」的數字是在一台 Windows 11 電腦上，用 Node.js v24.19.0 跑 npm 套件 `pyodide@314.0.8` 一次得到的。
它不是瀏覽器裡的數字，也不是正式 benchmark。正式計時是後面的票。
標「未驗證」的項目，文件沒有寫，我也沒有測。

## 版本

- 目前穩定版是 Pyodide **314.0.8**，日期 2026-11-13。來源：https://pyodide.org/en/stable/project/changelog.html
- 314.x 的 changelog 沒有提到 stdin、interrupt 或 snapshot 的變更。314.0.1 加快了 PyProxy 和字串轉換。來源：同上。
- 314.0.8 用 Python 3.14（traceback 路徑是 `/lib/python314.zip`）。來源：實測。

## Worker 的基本做法

- Pyodide 要用 module worker：`new Worker("./webworker.mjs", { type: "module" })`。用 `importScripts()` 的 classic worker 不支援。來源：https://pyodide.org/en/stable/usage/webworker.html
- 官方範例在 worker 啟動時呼叫一次 `loadPyodide()`，之後每個訊息用 `runPythonAsync(code, { globals })` 執行。來源：同上。
- 官方 worker 頁沒有談中斷或終止 worker。來源：同上。

## 1. 送測資到 `input()` / `sys.stdin`，收集 `print()` 的輸出

### stdin

- 用 `pyodide.setStdin()` 設定 stdin。在瀏覽器中，預設行為是 `prompt()`。來源：https://pyodide.org/en/stable/usage/streams.html
- 第一種方法是 `{ stdin }` callback。它沒有參數，回傳一行字串、`Uint8Array`、一個 byte（0 到 255），或用 `undefined` / `null` 表示 EOF。來源：同上。
- 文件說回傳的字串是「一整行」，沒有結尾換行時會自動加一個。來源：同上。
- 第二種方法是 `{ read(buffer) }` handler。它把資料寫進 `Uint8Array`，回傳寫入的 byte 數。回傳 0 表示 EOF。來源：同上。
- `input()` 讀到 EOF 會丟出 `EOFError`。`input()` 會去掉結尾換行。來源：同上。
- **注意（實測）：** 用 `stdin` callback 一次回傳很大的字串（全部測資）時，資料會遺失。
  - 1,000 行（約 7.8 KB）正確。
  - 5,000 行（約 48 KB）只讀到 1,041 行。`sys.stdin.read()` 只讀到 1,859 行。
  - 回傳 `Uint8Array` 也一樣。
  - 原因未驗證。數字接近 8 KB 和 16 KB 的邊界。
- **`read(buffer)` handler 正確（實測）：** 200,000 行全部讀到。Pyodide 每次給的 buffer 最大是 8,192 bytes（逐行讀時）。用 `sys.stdin.buffer.read()` 時 buffer 會變大（看到 288,178 bytes）。
- 實測用的 handler：

```js
const bytes = new TextEncoder().encode(testInput);
let off = 0;
pyodide.setStdin({
  read(buf) {
    const n = Math.min(buf.length, bytes.length - off);
    buf.set(bytes.subarray(off, off + n));
    off += n;
    return n; // 0 = EOF
  },
});
```

### stdout

- 用 `pyodide.setStdout()` 設定 stdout。`setStderr()` 用法一樣。來源：https://pyodide.org/en/stable/usage/streams.html
- `batched` handler 收到一行字串，沒有換行。被 flush 的半行也會傳來。handler 不知道它是整行還是半行。來源：同上。
- 所以 `batched` 不能分辨「最後一行有沒有換行」。這個系統比對時忽略結尾空白，所以影響可能不大（未驗證）。
- `raw` handler 一次收一個字元，文件說它不方便也沒效率。來源：同上。
- `write(buf)` handler 收 `Uint8Array`，回傳寫入的 byte 數。API 文件說它「最有彈性，效能最好」。來源：https://pyodide.org/en/stable/usage/api/js-api.html
- 實測：`write` handler 在 `print()` 迴圈中仍是每行呼叫一次（200,000 行，200,000 次）。

## 2. 時間到時怎麼停止程式

### `worker.terminate()`

- `terminate()` 立刻停止 worker。worker 沒有機會收尾。來源：https://developer.mozilla.org/en-US/docs/Web/API/Worker/terminate
- 停止後，下一次要開新 worker，再呼叫一次 `loadPyodide()`。
- 重新載入時間：
  - Node 實測，從本機檔案載入：約 2.7 到 3.0 秒。
  - 瀏覽器有 HTTP cache 時的時間：**未驗證**。
- Chrome 會快取編譯好的 WebAssembly。條件如下，來源：https://v8.dev/blog/wasm-code-caching
  - 只用在 `compileStreaming` / `instantiateStreaming`。
  - 回應要有 `Content-Type: application/wasm`。
  - 檔案要 128 kB 以上。
  - 用同一個 URL。
  - 第二次載入才會用快取。
- Pyodide 是否用 streaming API 載入 `pyodide.asm.wasm`：**未驗證**。

### Interrupt buffer

- WebAssembly 不支援 preemptive multitasking，所以 Pyodide 用 interrupt buffer 中斷。來源：https://pyodide.org/en/stable/usage/keyboard-interrupts.html
- 條件，來源同上：
  - Pyodide 要在 webworker 中。
  - 要用 `SharedArrayBuffer`，所以伺服器要設定安全 header。
- 用法，來源同上：
  - 建立 `new Uint8Array(new SharedArrayBuffer(1))`，傳給 worker。
  - 在 worker 中呼叫 `pyodide.setInterruptBuffer(buf)`。
  - 主執行緒寫入 `2`（SIGINT），Python 會丟出 `KeyboardInterrupt`。
  - 處理後 Pyodide 把值改回 `0`。
- 只有 Python 程式碼，和會呼叫 `PyErr_CheckSignals()` 的 C 程式碼可以被中斷。來源：同上。
- 從 Python 呼叫的 JS 函式要自己呼叫 `pyodide.checkInterrupt()`。來源：同上。
- **注意（實測）：** 學生的 `try: ... except: ...`（bare except）會接住 `KeyboardInterrupt`。中斷後程式繼續跑。所以只靠 interrupt 不能保證停止程式。
- **注意（實測）：** buffer 在 `runPython` 前已經是 `2` 時，中斷會在編譯階段觸發。每次執行前要把它設回 `0`。官方範例也這樣做。

### SharedArrayBuffer 和 COOP/COEP

- 要用 shared memory，文件要在 secure context，而且要 cross-origin isolated。用 `crossOriginIsolated` 檢查。來源：https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/SharedArrayBuffer
- 沒有隔離時，`postMessage()` 傳 `SharedArrayBuffer` 會丟出錯誤。來源：同上。
- 要設定的 header，來源：https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

- `require-corp` 的規則：跨來源 `no-cors` 資源要有允許的 `Cross-Origin-Resource-Policy` header，或改用 `cors` 模式載入。來源：同上。
- `credentialless` 的規則：跨來源 `no-cors` 資源可以載入，但請求不帶 cookie。來源：同上。各瀏覽器（特別是 Safari）是否支援：**未驗證**。
- jsDelivr CDN 的 Pyodide 檔案有 `cross-origin-resource-policy: cross-origin` 和 `access-control-allow-origin: *`。來源：對 `https://cdn.jsdelivr.net/pyodide/v314.0.8/full/` 的 HTTP 回應（實測）。
- 加上 COOP/COEP 會影響整個頁面，例如嵌入的第三方 iframe、圖片、script。對 VCQuiz 現有頁面的影響：**未驗證**。

## 3. 下載大小、第一次載入時間、快取

- CDN 網址：`https://cdn.jsdelivr.net/pyodide/v314.0.8/full/`。來源：https://pyodide.org/en/stable/usage/downloading-and-deploying.html
- core 檔案是：`pyodide.mjs`、`pyodide.asm.mjs`、`pyodide.asm.wasm`、`python_stdlib.zip`、`pyodide-lock.json`。完整版（全部套件）超過 200 MB。來源：同上。
- 自架時，伺服器要設定正確的 WASM MIME type 和 CORS header。來源：同上。
- 檔案大小（實測，jsDelivr，Brotli 壓縮後 / 未壓縮）：

| 檔案 | 壓縮後 | 未壓縮 |
|---|---|---|
| pyodide.asm.wasm | 3.44 MB | 9.60 MB |
| python_stdlib.zip | 2.51 MB | 2.55 MB |
| pyodide.asm.mjs | 0.26 MB | 1.25 MB |
| pyodide-lock.json | 0.02 MB | 0.12 MB |
| pyodide.mjs | 0.01 MB | 0.02 MB |
| 合計 | 約 6.2 MB | 約 13.5 MB |

- 只用標準函式庫時，不需要下載其他套件。這個推論的根據是：官方範例只在 `loadPackagesFromImports` 時下載套件。來源：https://pyodide.org/en/stable/usage/webworker.html
- 第一次載入時間（瀏覽器）：**未驗證**。Node 從本機載入約 2.7 到 3.0 秒（實測）。
- 快取：
  - jsDelivr 回應有 `Cache-Control: public, max-age=31536000`（實測）。版本號在網址中，所以瀏覽器 HTTP cache 可以長期保存。
  - 官方文件只說 release 版本「會被瀏覽器快取」，dev 版本不快取。來源：https://pyodide.org/en/stable/usage/downloading-and-deploying.html
  - 官方文件沒有寫 service worker 或 Cache API 的做法。
  - `loadPyodide` 的 `packageCacheDir` 只用在 Node。來源：https://pyodide.org/en/stable/usage/api/js-api.html
  - Chrome 的 WASM 編譯快取，見第 2 節。
- 2019 年 Mozilla 的文章說，套件只要下載一次，之後存在瀏覽器快取中。來源：https://hacks.mozilla.org/2019/04/pyodide-bringing-the-scientific-python-stack-to-the-browser/

## 4. 和 CPython 比的速度

- 官方文件（about、FAQ）沒有寫和 CPython 的速度比較。來源：https://pyodide.org/en/stable/project/about.html 和 https://pyodide.org/en/stable/usage/faq.html
- Pyodide 作者 2019 年的文章說：Firefox 上慢 1 到 12 倍，Chrome 上慢 1 到 16 倍。Python 內層迴圈多的程式慢得更多。來源：https://hacks.mozilla.org/2019/04/pyodide-bringing-the-scientific-python-stack-to-the-browser/ 。這是舊版本的數字。
- 實測（各跑一次，200,000 行 `"i i+1"`，不是正式 benchmark）：
  - Pyodide 314.0.8 跑在 Node v24。
  - CPython 3.14.7 跑在 Windows。CPython 的 stdin 用 `io.StringIO`，不是真的 pipe。

| 寫法 | Pyodide | CPython | 倍數 |
|---|---|---|---|
| `input()` 迴圈讀 20 萬行 | 545 ms | 193 ms | 約 2.8 倍 |
| `sys.stdin.readline` 迴圈 | 230 ms | 81 ms | 約 2.8 倍 |
| `sys.stdin.buffer.read().split()` | 94 ms | 70 ms（`sys.stdin.read()`） | 約 1.3 倍 |
| `print()` 20 萬行（batched handler） | 751 ms | 46 ms | 約 16 倍 |
| `sys.stdout.write("\n".join(...))` 20 萬行 | 156 ms | 未測 | |
| 純迴圈 `for i in range(10_000_000): s += i` | 1,793 ms | 557 ms | 約 3.2 倍 |

- 快速讀入的方法：`sys.stdin.buffer.read()` 或 `sys.stdin.read()` 一次讀全部，再 `split()`。實測比 `input()` 快約 5.8 倍。
- 輸出大量行時，`print()` 每行呼叫一次 JS handler，所以很慢。一次 `sys.stdout.write` 整段字串快約 4.8 倍。
- 改用不同 stdout handler 或 `isatty` 設定能不能讓 `print()` 變快：**未驗證**。
- 瀏覽器（Chrome、Firefox、Safari）中的倍數：**未驗證**。

## 5. 同一個 Worker 跑多筆測資時，重設全域狀態

- `runPython` / `runPythonAsync` 可以傳 `globals` 選項，它是一個 Python dict。預設是 `pyodide.globals`。來源：https://pyodide.org/en/stable/usage/api/js-api.html
- 每筆測資用新的 dict：`pyodide.globals.get("dict")()`。FAQ 也說自訂 namespace 要是 Python dict。來源：https://pyodide.org/en/stable/usage/faq.html
- 每筆測資前重新呼叫 `setStdin()`，換成新的測資。來源：https://pyodide.org/en/stable/usage/streams.html
- 新的 globals dict **只重設學生的全域變數**。下面的狀態會留下來（實測）：
  - `sys.setrecursionlimit(5000)` 的設定，下一筆還是 5000。
  - 學生改了已 import 的模組（例如 `json.foo = 1`），下一筆還看得到。
  - 推論：`sys.modules`、`sys.stdin` / `sys.stdout` 被重新指定、`random` 的 seed 等全部是行程層級的狀態，也會留下來（未逐一驗證）。
- Pyodide 314.0.8 的 JS API 文件中沒有公開的 memory snapshot / restore API。來源：https://pyodide.org/en/stable/usage/api/js-api.html
- 所以要完全乾淨的狀態，只能開新的 worker（每次約幾秒，見第 2、3 節）。
- 用 `terminate()` 停止超時的程式後，worker 本來就要重開。

## 未解問題（給後面的票）

1. 瀏覽器中第一次載入和有快取時的載入時間。
2. 瀏覽器中 Python 對 CPython 的速度倍數，用真的考題測。
3. `stdin` callback 回傳大字串時遺失資料的原因，以及是否是 bug。
4. COOP/COEP 對 VCQuiz 現有頁面的影響，以及 `credentialless` 的瀏覽器支援。
5. 讓 `print()` 大量輸出變快的 stdout 設定。
