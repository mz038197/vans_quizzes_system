"""產生 E、N、S 的測資，並用參考解答產生預期輸出。

用法：
    python make_tests.py [--cc "<C 編譯器指令>"]

步驟：
1. 用每一題 gen.py 的 CASES（固定的 seed）產生 tests/<名稱>.in。
2. 用 sol.py 產生 tests/<名稱>.out。
3. 用 sol_input.py 和編譯後的 sol.c 執行同一個輸入，確認輸出和 .out 完全相同。
4. 把每一個測資的行數、bytes 和 sha256 寫到 manifest.md。

輸出一律用 LF。Windows 上的 CRLF 會先換成 LF 再比對。
預設的 C 編譯器是 `gcc`。沒有 gcc 時，可以用 `--cc "python -m ziglang cc"`。
"""
import argparse
import hashlib
import importlib.util
import random
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROBLEMS = ["E", "N", "S"]


def load_gen(problem):
    spec = importlib.util.spec_from_file_location(f"gen_{problem}", ROOT / problem / "gen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(cmd, data):
    t0 = time.perf_counter()
    res = subprocess.run(cmd, input=data, capture_output=True)
    dt = time.perf_counter() - t0
    if res.returncode != 0:
        raise SystemExit(f"{cmd} failed ({res.returncode}): {res.stderr.decode(errors='replace')}")
    return res.stdout.replace(b"\r\n", b"\n"), dt


def stats(data):
    return data.count(b"\n"), len(data), hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc", default="gcc")
    args = ap.parse_args()
    py = [sys.executable]
    bin_dir = ROOT / "bin"
    bin_dir.mkdir(exist_ok=True)
    rows = []
    for p in PROBLEMS:
        exe = bin_dir / (p + (".exe" if sys.platform == "win32" else ""))
        subprocess.run(shlex.split(args.cc) + ["-O2", "-o", str(exe), str(ROOT / p / "sol.c")], check=True)
        gen = load_gen(p)
        tests = ROOT / p / "tests"
        tests.mkdir(exist_ok=True)
        for name, seed, param in gen.CASES:
            inp = gen.make(name, seed, param, random.Random).encode()
            out, t_py = run(py + [str(ROOT / p / "sol.py")], inp)
            out_in, t_in = run(py + [str(ROOT / p / "sol_input.py")], inp)
            out_c, t_c = run([str(exe)], inp)
            for label, other in (("sol_input.py", out_in), ("sol.c", out_c)):
                if other != out:
                    raise SystemExit(f"{p} {name}: {label} differs from sol.py")
            (tests / f"{name}.in").write_bytes(inp)
            (tests / f"{name}.out").write_bytes(out)
            rows.append((p, name, seed, stats(inp), stats(out), (t_py, t_in, t_c)))
            print(f"{p} {name}: in {len(inp):>9} B, out {len(out):>9} B, "
                  f"sol.py {t_py:.2f}s, sol_input.py {t_in:.2f}s, sol.c {t_c:.2f}s  OK")
    write_manifest(rows, args.cc)


def write_manifest(rows, cc):
    lines = [
        "# 測資清單",
        "",
        "這個檔案由 `make_tests.py` 產生。不要手動修改。",
        "",
        "三個參考解答（`sol.py`、`sol_input.py`、`sol.c`）的輸出都和 `.out` 完全相同。",
        "",
        "| 題目 | 測資 | seed | 輸入行數 | 輸入 bytes | 輸出行數 | 輸出 bytes |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for p, name, seed, (il, ib, _), (ol, ob, _), _ in rows:
        lines.append(f"| {p} | {name} | {seed if seed is not None else '範例'} | {il:,} | {ib:,} | {ol:,} | {ob:,} |")
    lines += [
        "",
        "## sha256",
        "",
        "重新產生測資之後，用這些值確認內容相同。",
        "",
        "| 檔案 | sha256 |",
        "|---|---|",
    ]
    for p, name, _, (_, _, ih), (_, _, oh), _ in rows:
        lines.append(f"| {p}/tests/{name}.in | `{ih}` |")
        lines.append(f"| {p}/tests/{name}.out | `{oh}` |")
    (ROOT / "manifest.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
