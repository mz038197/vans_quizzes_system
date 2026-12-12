"""VC-161 native baseline: CPython and zig cc (-O2 and -O0), wall time incl. process start, median of 3."""
import json, os, statistics, subprocess, sys, time
from pathlib import Path
M = Path(os.environ.get("MOCK_DIR", "..")).resolve()
ZIG = os.environ.get("ZIG_CC", "python -m ziglang cc").split()
bins = Path("bin"); bins.mkdir(exist_ok=True)
def t(cmd, data, n=3):
    ts = []
    for _ in range(n):
        a = time.perf_counter(); r = subprocess.run(cmd, input=data, capture_output=True); ts.append(time.perf_counter() - a)
    return round(statistics.median(ts) * 1000, 1), r.stdout.replace(b"\r\n", b"\n")
rows = []
base = t([sys.executable, "-c", "pass"], b"")[0]
rows.append({"problem": "-", "case": "-", "runner": "cpython -c pass", "median": base, "ok": True})
for p in "ENS":
    for opt in ("O2", "O0"):
        exe = bins / f"{p}-{opt}.exe"
        a = time.perf_counter(); subprocess.run(ZIG + [f"-{opt}", "-o", str(exe), str(M / p / "sol.c")], check=True)
        rows.append({"problem": p, "case": "-", "runner": f"zig cc -{opt} compile", "median": round((time.perf_counter() - a) * 1000, 1), "ok": True})
    for c in ["small-1", "small-2", "small-3", "large-1", "large-2"]:
        inp = (M / p / "tests" / f"{c}.in").read_bytes(); exp = (M / p / "tests" / f"{c}.out").read_bytes().rstrip()
        for name, cmd in [("cpython sol.py", [sys.executable, str(M / p / "sol.py")]),
                          ("cpython sol_input.py", [sys.executable, str(M / p / "sol_input.py")]),
                          ("native C -O2", [str(bins / f"{p}-O2.exe")]),
                          ("native C -O0", [str(bins / f"{p}-O0.exe")])]:
            ms, out = t(cmd, inp)
            rows.append({"problem": p, "case": c, "runner": name, "median": ms, "ok": out.rstrip() == exp})
            print(json.dumps(rows[-1]), file=sys.stderr)
json.dump({"python": sys.version, "rows": rows}, open("results-native.json", "w"), indent=1)
