# 程式題 programs run and are judged in the student's browser

Status: proposed.

A 程式題 (`program_code`) is a C or Python program that reads stdin and writes stdout. Its first use is class practice for the 114 business vocational contest (程式設計). Students use Chrome on school computers. We run and judge the program only in the student's browser (plan A). The server runs no student program.

- **C**: unkernel (a Linux VM in WebAssembly) with our own Alpine image that has tcc already installed. The browser compiles once with `tcc -o prog`, then runs `./prog` for each Test Case.
- **Python**: Pyodide 314.0.8. One Web Worker runs all the Test Cases of one question, with new globals and a new stdin for each Test Case.
- **One runner interface**: `prepare(language)` and `run({ language, source, cases, ... })` in `static/js/runner/`. A judging service on Node (plan B) can use the same interface later.
- **Files**: this app serves every runtime file (unkernel, the tcc image, Pyodide, CodeMirror 6). The URLs have a version number and a long cache time. We use no CDN.
- **Browser check**: only a C question checks for JSPI (Chrome 137 or later). We add no COOP/COEP headers, because nothing needs SharedArrayBuffer.

The reason is the same trade-off as ADR 0001. This is class practice, not a contest, so we accept a weaker trust model for a simpler system. The server needs no sandbox, and the load stays low when the whole class judges at the same time. ADR 0017 tells what the server still checks.

## Considered Options

- **Plan B, a judging service on Node**: not now. It needs a sandbox on the server and capacity for a whole class. The runner interface keeps it possible.
- **python3 in unkernel**: rejected. The slowest mock Test Case took 23–35 s in Chrome. Pyodide took 1.2–2.4 s.
- **gcc in unkernel**: rejected. gcc with its packages is more than 57 MiB. tcc and musl-dev are about 2.6 MiB.
- **Install tcc at run time through a Wisp proxy**: rejected. It needs a proxy service. Our own image needs no network after the download.
- **Pyodide from jsDelivr**: rejected. We control the version and the cache when this app serves the files.

## Consequences

- The first download is large: about 11.7 MB for C, and about 6.2 MB for Pyodide. A whole class downloads at the same time at the first lesson.
- Chrome before 137 cannot run a C question. Then only that question stops: its "執行" and "送出評分" buttons are disabled, and it scores 0. The Take can still hand in, also by Time-up Hand-in.
- The Case Time Limit applies to each Test Case and counts only the student program, not the boot, the Pyodide load or the compile. The default is 5,000 ms; the Teacher can set 1,000–30,000 ms. A slow school computer can give 逾時 to a correct program.
- To stop a program at the Case Time Limit, C uses an AbortSignal and the VM stays alive. Python needs `worker.terminate()`, because a bare `except:` catches an interrupt. Then Pyodide loads again (about 3 s).
- The output limit is 1 MiB for each Test Case, and the stderr limit is 64 KiB.
- unkernel is a 0.x project, one month old, with one main author. If it stops, C questions need a new runtime behind the same runner interface.
- The image build must fix the image id hash. The research script always hashes an empty string (busybox `tar` has no `--sort`).
- The school computers were not tested. Their Chrome version, memory and network speed are not known.
