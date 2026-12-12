# 預先裝好 tcc 的 unkernel 映像檔，在瀏覽器中測試

Jira：VC-159（map：VC-152）。日期：2026-12-12。

這份文件只寫事實，不做決定。
數字是在一台 Windows 11 電腦上實測的結果，只能當參考。

## 一句話結論

可以做到。預先裝好 `tcc`、`tcc-libs-static` 和 `musl-dev` 的 Alpine 映像檔，在 Chrome 158 中不連網也能編譯和執行 C。

## 1. 怎麼做這個映像檔

unkernel 自己的建置腳本（`guest/build.sh distro`）要先建出整個 base bundle 和 zig 工具鏈。這個做法比較短，只需要 Docker：

1. 建一個有 erofs-utils 1.9.4 和 zstd 的 Docker 映像檔（`img/Dockerfile`）。Alpine 套件中的 erofs-utils 沒有 zstd 解壓器，所以解不開發行版的 `alpine.erofs`。Docker Desktop 的核心也不能 mount erofs。
2. 執行 `img/build.sh`。步驟是：
   1. 用 `fsck.erofs --extract` 解出發行版的 `alpine.erofs`（`unkernel@0.3.0-261211-8c60aa6`）。
   2. 用 `apk --root <stage> --arch aarch64 --no-scripts add tcc tcc-libs-static musl-dev` 裝套件。套件庫是 `main` 加上 `/etc/kw-apk-lazy` 中的 `community`。
   3. 改寫 `/usr/lib/kw-distro` 和 `/usr/lib/kw-image`。
   4. 用 `mkfs.erofs -zzstd,level=15 -C131072 -Efragments -Lkwroot -T0` 打包。
   5. 在前 128 bytes 寫入 KWDISTRO header，`prefetch` 設成整個映像檔的大小（一次下載整個映像檔）。

指令：

```sh
docker build -t vc159-erofs img/
docker run --rm -v "<這個資料夾>:/w" vc159-erofs sh /w/img/build.sh
```

`img/alpine.orig.erofs` 是 `~/.cache/unkernel/v0.3.0-261211-8c60aa6/alpine.erofs` 的複本，不在 git 中。

**已知問題，正式建置要修正**：`build.sh` 用 `tar --sort=name` 算映像檔 id 的 hash。busybox tar 沒有 `--sort`，所以 hash 永遠是空字串的 SHA-256（`e3b0c44298fc`）。這不影響執行，但不同內容的映像檔會有相同的 id。正式建置要換一個方法算 hash，例如 unkernel 的 `guest/tools/mktree.py`。

## 2. 大小

| 檔案 | 大小 | gzip -9 |
| --- | --- | --- |
| `unkernel.wasm` | 13.3 MB | 5.0 MB |
| `web.mjs` + `_chunks/core.mjs` | 1.6 MB | 0.47 MB |
| `alpine.orig.erofs`（發行版） | 4.0 MB | 3.97 MB |
| `alpine-tcc.erofs` | 6.4 MB | 6.3 MB |
| `alpine-py.erofs`（python3） | 18.8 MB | 18.6 MB |
| `alpine-tccpy.erofs`（tcc + python3） | 21.2 MB | 20.9 MB |

- 映像檔已經用 zstd 壓縮，gzip 只再小約 1%。
- 用 tcc 映像檔時，瀏覽器第一次要下載約 11.7 MB（wasm 5.0 + JS 0.47 + 映像檔 6.4 加一次 256 KiB 的探測請求）。
- 測試 server 送 `Cache-Control: no-store`，所以每次都是第一次下載的量。

## 3. Chrome 的時間

環境：Chrome 158（Windows），localhost（沒有網路延遲），`memoryMiB: 512`，頁面沒有 cross-origin isolated。

| 映像檔 | 模式 | 開機到第一個 `exec()` 完成 | 第一次執行 | 之後每次執行 |
| --- | --- | --- | --- | --- |
| alpine-tcc | inline | 515–535 ms | `tcc -run` 120–125 ms | 48–63 ms |
| alpine-tcc | worker | 483–517 ms | `tcc -run` 82–106 ms | 50–61 ms |
| alpine-py | inline | 532–560 ms | `python3` 892–895 ms | 698–715 ms |
| alpine-py | worker | 693 ms | `python3` 1030 ms | 674 ms |
| alpine-tccpy | inline / worker | 479–566 ms | tcc 92–98 ms，python3 883–905 ms | tcc 57–58 ms，python3 714–783 ms |
| alpine.orig | inline | 402 ms | `tcc`：No such file or directory | — |

- 頁面載入後的第一次（冷啟動，含 wasm 編譯）：`createKernel()` 841 ms，第一個 `exec()` 完成 1454 ms。
- 「第一次執行」包含用 `exec("sh", ["-c", "cat > /tmp/a.c"])` 寫入原始檔。
- 輸出正確：輸入 `2 5` 得到 `7`，輸入 `40 2` 得到 `42`，exit code 0。
- `worker: true` 在沒有 COOP/COEP 的頁面上也能跑。

## 4. Node 的時間（參考）

Node 24.19.0 加 `--experimental-wasm-jspi`，不連網：

| 映像檔 | 第一個 `exec()` 完成 | 執行 |
| --- | --- | --- |
| alpine-tcc | 302 ms | `tcc -run` 32 ms |
| alpine-py | 303 ms | `python3` 286 ms |
| alpine-tccpy | 356 ms | tcc 39 ms，python3 303 ms |

結束時 Node 印出 libuv 的 `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING)`。這是 Windows 上結束程序時的問題，在輸出之後才發生。

## 5. 和 Pyodide 比較用的事實

- python3 映像檔比 tcc 映像檔多約 12.4 MB 下載。
- 在 unkernel 中，每次 `python3` 啟動約 0.7 秒（Chrome）。
- 在 unkernel 中，逾時可以用 AbortSignal 停止程式，VM 不用重開（VC-153）。Pyodide 逾時要 `worker.terminate()` 並重新載入，約 3 秒（VC-154）。
- 這裡只量了啟動，沒有量計算速度。E、N、S 題的執行時間由 VC-161 量。

## 檔案

- `img/Dockerfile`：erofs-utils 1.9.4 加 zstd。
- `img/build.sh`：建出三個映像檔。
- `test/node-test.mjs`：Node 測試。
- `test/server.mjs`：支援 Range 請求、會計算下載量的靜態 server（port 8159）。
- `test/page.html`：瀏覽器測試頁，`window.__run(img, worker)`。
