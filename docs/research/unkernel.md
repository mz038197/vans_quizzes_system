# unkernel 在瀏覽器和 Node 中能做什麼

Jira：VC-153（map：VC-152）。日期：2026-12-12。

這份文件只寫事實，不做決定。
每個事實後面有來源。
標「實測」的數字是我在一台 Windows 11 電腦上跑的結果，只能當參考。
標「未驗證」的事情，我沒有找到一手來源，也沒有實測。

## 一句話結論

unkernel 能在瀏覽器和 Node 中跑真的 Alpine Linux（aarch64）。
用 `apk` 裝上 `tcc` 和 `musl-dev` 之後，可以編譯和執行 C，也可以用 `exec()` 送 stdin、拿 stdout、stderr 和 exit code，還可以用 AbortSignal 停掉跑太久的程式。
它在瀏覽器中需要 JSPI（Chrome/Edge 137+、Firefox 153+、Safari 27+）。
COOP/COEP 和 SharedArrayBuffer 不是必要條件，只有多 CPU 和共享記憶體傳輸才需要。

## 背景

- unkernel 把 Linux 7.x 核心編譯成一個 wasm 模組。使用者程式是 aarch64 的 Linux 執行檔，由 kwemu 模擬執行。來源：https://github.com/pithings/unkernel#readme
- 它預設的發行版是 Alpine Linux 3.24。來源：README「What you can do with it」。
- 本文件看的版本：npm `unkernel@0.3.0-261211-8c60aa6`，原始碼 commit `60e46a0`（2026-12-11）。來源：https://github.com/pithings/unkernel/releases/tag/v0.3.0-261211-8c60aa6

## 1. Alpine 有沒有 tcc？加上 tcc 或 gcc 後要下載多少？

### 有沒有 tcc

- 有。Alpine v3.24 的 `community` 倉庫有 aarch64 的 `tcc`，版本 `0.9.27_git20250619-r1`，授權 LGPL-2.1-or-later。來源：https://pkgs.alpinelinux.org/package/v3.24/community/aarch64/tcc
- `tcc` 在 `community`，不在 `main`。來源：同上。
- unkernel 的 Alpine 映像檔一開始只開 `main`。`community` 被移到 `/etc/kw-apk-lazy`，要先跑 `/etc/kw-apk-enable` 才會加回來。原因是 `community` 的索引讓 apk 變慢（約 2.7 秒對 0.65 秒）。來源：https://github.com/pithings/unkernel/blob/main/guest/distro/alpine/build.sh 和 `guest/distro/alpine/rootfs/etc/kw-apk-enable`
- 實測：只跑 `apk add tcc` 會失敗（no such package）。先跑 `/etc/kw-apk-enable`，再跑 `sudo apk add tcc tcc-libs-static musl-dev`，就成功了。
- 映像檔中沒有 `python3`。實測：`exec("python3")` 回傳 `kwtty: exec python3: No such file or directory`。README 說 `apk add python3` 約 3.4 秒。來源：README「Performance」。

### 下載大小

unkernel 本身（release 檔案大小）：

| 檔案 | 大小 | 說明 |
| --- | --- | --- |
| `unkernel.wasm` | 13.3 MB（gzip 5.0 MB） | SDK 內附的核心，包含 SMP patch |
| `unkernel-up.wasm` | 11.1 MB（gzip 4.0 MB） | 單 CPU 核心 |
| `alpine.erofs` | 4.0 MB | Alpine 映像檔，瀏覽器用 range request 按需讀取 |
| `debian.erofs` | 77.8 MB | Debian 映像檔 |
| npm 套件 `dist/` | 約 18 MB（實測 `du`） | 含 virgl、Vulkan 用的 wasm |

來源：https://github.com/pithings/unkernel/releases/tag/v0.3.0-261211-8c60aa6 。README 說網頁版第一次大約下載 10 MB。

Alpine v3.24 aarch64 套件大小（壓縮後下載大小 / 安裝後大小）：

| 套件 | 下載 | 安裝後 |
| --- | --- | --- |
| `tcc` | 10.6 KiB | 65.7 KiB |
| `tcc-libs` | 148.5 KiB | 321.8 KiB |
| `tcc-libs-static` | 14.1 KiB | 60.4 KiB |
| `musl-dev`（C 標頭檔） | 2.4 MiB | 11.1 MiB |
| `gcc` | 50.1 MiB | 130.3 MiB |
| `binutils`（gcc 需要） | 3.2 MiB | 14.2 MiB |
| `python3` | 8.1 MiB | 25.3 MiB |

來源：https://pkgs.alpinelinux.org/packages?branch=v3.24&arch=aarch64 （各套件頁）。

- `tcc` 加 `musl-dev`：約 2.6 MiB 下載。
- `gcc` 有 13 個相依套件（binutils、isl26、mpc1、mpfr4、gmp、libstdc++ 等）。加上 `musl-dev`，下載超過 57 MiB，安裝後超過 160 MiB。這是用上表加總估的，沒有實測。
- 另外，apk 第一次還要下載 `main` 和 `community` 的索引檔。索引大小我沒有量（未驗證）。
- 實測（Node，網路走主機 socket）：`kw-apk-enable` 加 `apk add tcc tcc-libs-static musl-dev` 共 13.3 秒。
- 沒有資料磁碟時，裝好的套件放在 guest 記憶體中，關機就不見。來源：README「Run it from the terminal」和「Boot options and helpers」。

### 在瀏覽器中怎麼拿到 tcc

瀏覽器沒有 raw TCP，所以 guest 的網路要走 Wisp proxy。預設的 proxy 只接受已知的 origin。來源：README「Try it in the browser」。
可能的做法（只列出，不做決定）：

1. 自己建一個已經裝好 tcc 的 erofs 映像檔，用 `createKernel({ distro: "/distros/xxx.erofs" })` 載入。README 說 `distro` 可以是自己的映像檔，參考 `guest/build.sh distro`。來源：README「Add disks」。這條路我沒有實測。
2. 用自己的 Wisp proxy（`wispBackend(...)`），在學生的瀏覽器中跑 `apk add`。來源：README「Add a network」。
3. 用 `fetchRoutes()`，把 guest 的 HTTP 請求轉給頁面自己的 `fetch()`。網頁版用這個方法從 CORS mirror 拿 Debian 套件。來源：README「Add a network」。Alpine 能不能這樣做，未驗證。
4. 用 OPFS 或 IndexedDB 的持久資料磁碟（`openDataDisk()`），裝一次之後重新整理也還在。來源：README「Add disks」。

## 2. 瀏覽器需要什麼

| 需求 | 必要嗎 | 說明 | 來源 |
| --- | --- | --- | --- |
| JSPI（`WebAssembly.Suspending`、`WebAssembly.promising`） | 必要 | 核心的工作切換用 JSPI。`checkSupport()` 只把 WebAssembly、BigInt 和 JSPI 當成必要條件。 | README「How it works」；`js/core/support.ts` |
| Web Worker | 不必要，但建議 | `createKernel({ worker: true })` 讓核心跑在 Web Worker，不卡住頁面。README 說這個模式是 experimental。 | README「Run it in a worker」 |
| SharedArrayBuffer | 不必要 | 有的話，worker 模式用共享記憶體傳輸，沒有就改用 message。 | `js/core/worker-shared.ts` 的 `sharedMemoryAvailable()` |
| COOP/COEP（cross-origin isolated） | 只有多 CPU 才必要 | 多 CPU（`cpus` > 1）需要 cross-origin isolated 頁面和 `worker: true`。錯誤訊息寫：COOP same-origin 和 COEP require-corp，要用 https 或 localhost。 | `js/web/cpu.ts` 的 `webCpuBlock()`；README「Run it in a worker」 |
| memory64 | 不必要 | 只有 wasm64 參考核心需要。 | `js/core/support.ts` |

JSPI 各瀏覽器的支援版本：

| 瀏覽器 | JSPI 從哪一版開始 |
| --- | --- |
| Chrome / Edge（含 Android） | 137 |
| Firefox（含 Android） | 153 |
| Safari（macOS 和 iOS） | 27 |

來源：MDN browser-compat-data `webassembly/api/Suspending.json`（https://github.com/mdn/browser-compat-data/blob/main/webassembly/api/Suspending.json）。unkernel README 的瀏覽器表格寫的版本一樣，另外寫 iOS/iPadOS 27 上的任何瀏覽器都可以。

SharedArrayBuffer 的支援版本（只有多 CPU 時才需要）：Chrome 68、Firefox 79、Safari 15.2。來源：MDN browser-compat-data `javascript/builtins/SharedArrayBuffer.json`。

其他事實：

- 瀏覽器中的 guest 記憶體預設由 `autoMemoryMiB()` 依 `navigator.deviceMemory` 決定：1 GB 以下 96 MiB，2 GB 以下 256 MiB，4 GB 以下或手機 512 MiB，其他 2048 MiB。來源：`js/web/memory.ts`。
- 主機只在 guest 第一次碰到某一頁時才配置那一頁，但不會還回去（沒有 balloon）。來源：README「Boot options and helpers」。
- 網頁版在頁面是 cross-origin isolated 時，預設把核心放進 Web Worker。來源：README 的 `?worker=0` 說明；`web/src/config.ts`。

## 3. stdin、stdout、stderr 和 exit code

`vm.exec(file, args, options)` 用 pipe 執行程式，回傳 `{ stdout, stderr, exitCode, signal }`。程式回傳非零時，`exec()` 也是 resolve，不是 reject。來源：README「Run programs」；`js/core/tty.ts` 的 `ExecOptions` 和 `ExecResult`。

- stdin：`options.input`（字串或 `Uint8Array`），送完後送 EOF。沒有 `input` 就馬上 EOF。
- stdout、stderr：預設是 UTF-8 字串。`encoding: "buffer"` 給 bytes。
- exit code：`exitCode`。被訊號殺掉時，`exitCode` 是 `null`，`signal` 是訊號編號。
- 輸出上限：`maxBuffer`，stdout 和 stderr 各自預設 64 MiB。超過時程式收到 SIGKILL，`exec()` 以 `ENOBUFS` reject。
- 程式無法啟動（例如找不到檔案）時，`exec()` 以 `PtyError` reject，`code` 是 `"EREMOTE"`，`guestCode` 是像 `"ENOENT"` 的 errno 名稱。
- 另外有 `vm.spawn(file, args, { pty: false })`，給 `stdin`、`stdout`、`stderr` 三個 web stream，可以邊跑邊讀寫。來源：README「Run programs」。
- `cwd`、`env`、`user` 可以設定。在發行版映像檔中，程式預設用 `user`（uid 1000）執行。來源：同上。

實測（Node）：

```text
tcc -o /tmp/a /tmp/a.c   → exitCode 0
exec("/tmp/a", [], { input: "2 5\n" })
  → { stdout: "7\n", stderr: "err\n", exitCode: 3, signal: null }
exec("sh", ["-c", "tcc -run /tmp/a.c"], { input: "1 1\n" })
  → { stdout: "2\n", stderr: "err\n", exitCode: 3 }，約 25 ms
```

## 4. 怎麼停止跑太久的程式

有三層方法：

1. 只殺 guest 中的程式，VM 繼續活著：給 `exec()` 一個 `AbortSignal`。abort 時程式收到 SIGKILL，`exec()` 以 `ABORTED` reject。來源：`js/core/tty.ts` 的 `ExecOptions.signal`。
   - 實測：一個 `while :; do :; done` 無限迴圈，1000 ms 時 abort，`exec()` 在 1012 ms reject，訊息是 `kwtty: exec() was aborted; the program got SIGKILL`。之後同一個 VM 還能繼續用。
   - `spawn()` 回傳的物件有 `kill(signal)`。來源：README「Run programs」。
2. 用 guest 中的 `timeout` 指令（busybox）。實測：`timeout 1 sh -c 'while :; do :; done'` 在 1 秒後結束，回傳 143（SIGTERM）。
3. 停掉整個 VM：`vm.stop()` 馬上停住核心，但不是乾淨關機。README 建議用 `poweroff`。來源：README「Console and lifecycle」和「Boot options and helpers」。
   - 如果我們自己的 Web Worker 中跑 inline 核心，`worker.terminate()` 會把整個 worker 和 VM 一起丟掉。這是 Web Worker 的標準行為，不是 unkernel 的 API。下一次要重新開機。這條我沒有在瀏覽器實測（未驗證）。
   - `createKernel()` 的 `signal` 只能中止開機，對已經在跑的核心沒有作用。來源：`js/core/instance.ts` 的 `CreateKernelOptions.signal` 註解。

另外：inline 核心和頁面共用同一個執行緒，忙的 guest 和頁面程式碼會輪流跑。`worker: true` 讓核心有自己的執行緒。來源：README「Run it in a worker」。

## 5. Node 中的 API、開機時間和記憶體

### API

```js
import { createKernel, fetchDistro, directBackend } from "unkernel";
const vm = await createKernel({ distro: await fetchDistro("alpine"), net: directBackend() });
const { stdout, stderr, exitCode } = await vm.exec("sh", ["-c", "..."], { input: "..." });
await vm.stop();
```

- `fetchDistro("alpine")` 第一次從 GitHub release 下載映像檔，檢查 SHA-256，存在 `~/.cache/unkernel`。來源：README「Use it from JavaScript」。
- 網路預設關閉，要傳 `net`。來源：README「Add a network」。
- Node 版本：`package.json` 的 `engines` 是 `node >=24.20`。Node 24.20.0（2026-08-26）預設開啟 JSPI。來源：https://github.com/nodejs/node/blob/main/doc/changelogs/CHANGELOG_V24.md （「wasm: enable JSPI」#59941）。
- 實測：Node 24.19.0 沒有 `WebAssembly.Suspending`。加 `--experimental-wasm-jspi` 旗標後可以跑。
- `worker: true` 讓核心跑在 worker thread。README 說 `createKernel()` 會多約 150 ms，之後 `exec()` 來回約 2.5 ms，guest 速度和 inline 一樣。來源：README「Run it in a worker」。
- `cpus: 4` 在平行工作上約快 3 倍，每顆 CPU 多用 9 MiB guest 記憶體。來源：同上。
- Node 上的 `memoryMiB` 預設 2048。來源：README「Boot options and helpers」。

### 開機時間和記憶體（確認 VC-115 的數字）

- README 寫：核心約 70 ms 到 `/init`，`node` 啟動後 0.3 秒出現 Alpine 提示字元，Alpine 用 48 MiB 的 guest 記憶體開機。來源：README「Performance」。
- 所以 VC-115 的「0.3 秒、48 MiB」和 README 一致。要注意兩點：
  - 0.3 秒是到 shell 提示字元，不是到第一個 `exec()` 完成。
  - 48 MiB 是 guest 需要的記憶體，不是 Node 程序的 RSS。
- 實測（Windows 11、Node 24.19 加旗標、`memoryMiB: 512`、映像檔已快取）：

| 項目 | 第 1 次 | 第 2 次 |
| --- | --- | --- |
| `createKernel()` | 155 ms | 98 ms |
| 第一個 `exec("true")` 完成（等 guest init） | 405 ms | 355 ms |
| 開機後 Node RSS | 141 MiB | 115 MiB |
| 裝完 tcc 和 musl-dev、跑完測試後 Node RSS | — | 215 MiB |

- 計算速度：README 說直譯器約每秒 2.5 到 3 億條 guest 指令，JIT 再快 1.6 到 2.3 倍，但「仍遠慢於原生」。浮點數運算（FP 和 AdvSIMD）一律走直譯器。來源：README「Benchmarks」和「Known limits」。題目的實際執行時間要另一張票量。

## 6. 授權和維護狀態

### 授權

- 專案整體：GPL-2.0-or-later，除非檔案另外寫。來源：README「License」；https://github.com/pithings/unkernel/blob/main/LICENSE
- JavaScript SDK 和網頁（`js/`、`web/`）：MIT。來源：同上；`LICENSE-MIT`。
- npm 套件：`MIT AND GPL-2.0-only`，因為它附帶 Linux 核心（GPL-2.0）和 busybox（GPL-2.0）。來源：README「License」；`package.json`。
- 映像檔中的發行版套件保留自己的授權。`tcc` 是 LGPL-2.1-or-later，`gcc` 是 GPL-2.0-or-later AND LGPL-2.1-or-later。來源：Alpine 套件頁。
- 對我們的意思（事實，不是法律意見）：如果我們把 `unkernel.wasm` 放在自己的網站上給學生下載，就是在散布 GPL 的二進位檔。THIRD-PARTY.md 列出要附的授權聲明。來源：README「License」。

### 維護狀態

- repo 建立於 2026-11-12，最後 push 是 2026-12-11。來源：GitHub API `repos/pithings/unkernel`。
- 約 7,265 顆星、572 個 fork、98 個 open issue。沒有封存（archived）。來源：同上（2026-12-12 查詢）。
- 主要作者是 Pooya Parsa（pi0），由 Vercel 贊助。前兩名貢獻者是 `pi0`（272 commit）和 `pi0x`（61 commit）。來源：README「Credits」；GitHub API contributors。
- 最近 4 週每週約 72 到 119 個 commit。來源：GitHub API `stats/commit_activity`。
- release 很頻繁：11-25 到 12-11 之間有 10 個 release。版本號還是 0.x（0.2 → 0.3）。來源：https://github.com/pithings/unkernel/releases
- npm 的 `latest` 是 `0.3.0-261211-8c60aa6`。版本號是 pre-release 格式，所以 `npm i unkernel@0.3.0` 會失敗，要寫完整版本或 `@latest`。實測。
- README 說 worker 模式是 experimental。來源：README「Run it in a worker」。
- 風險（事實整理）：專案只有一個月大，幾乎只有一位主要作者，API 還在 0.x。

## 實測環境

- Windows 11 Pro，Node 24.19.0（加 `--experimental-wasm-jspi`），`unkernel@0.3.0-261211-8c60aa6`，Alpine 3.24 映像檔，`memoryMiB: 512`，`directBackend()` 網路。
- 我沒有在瀏覽器中實測。瀏覽器的部分全部來自原始碼和文件。
