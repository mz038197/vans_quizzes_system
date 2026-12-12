// Build results.md tables from the results-*.json files.
import fs from "node:fs";
const rd = (f) => fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null;
const nat = rd("results-native.json"), nu = rd("results-node-unkernel.json")?.unkernel, np = rd("results-node-pyodide.json")?.pyodide;
const bu = rd("results-browser-unkernel.json"), bp = rd("results-browser-pyodide-run2.json");
const get = (src, p, c, r) => { const x = src?.rows.find((o) => o.problem === p && o.case === c && o.runner === r); return x ? (x.ok ? x.median : `${x.median}✗`) : "—"; };
const L = [];
const f = (v) => typeof v === "number" ? (v >= 100 ? Math.round(v).toLocaleString("en") : v) : v;
L.push("## C（毫秒，3 次的中位數）", "", "| 題目 | 測資 | 本機 -O2 | 本機 -O0 | Node tcc 執行 | Node tcc -run | Chrome tcc 執行 | Chrome tcc -run |", "|---|---|---:|---:|---:|---:|---:|---:|");
for (const p of "ENS") {
  L.push(`| ${p} | 編譯 | ${f(get(nat,p,"-","zig cc -O2 compile"))} | ${f(get(nat,p,"-","zig cc -O0 compile"))} | ${f(get(nu,p,"-","unkernel tcc compile"))} | | ${f(get(bu,p,"-","unkernel tcc compile"))} | |`);
  for (const c of ["small-1","small-2","small-3","large-1","large-2"]) L.push(`| ${p} | ${c} | ${f(get(nat,p,c,"native C -O2"))} | ${f(get(nat,p,c,"native C -O0"))} | ${f(get(nu,p,c,"unkernel tcc run"))} | ${f(get(nu,p,c,"unkernel tcc -run"))} | ${f(get(bu,p,c,"unkernel tcc run"))} | ${f(get(bu,p,c,"unkernel tcc -run"))} |`);
}
L.push("", "## Python（毫秒，3 次的中位數）", "", "| 題目 | 測資 | 本機 sol.py | 本機 sol_input.py | Node Pyodide sol.py | Node Pyodide sol_input.py | Chrome Pyodide sol.py | Chrome Pyodide sol_input.py | Node unkernel sol.py | Node unkernel sol_input.py | Chrome unkernel sol.py | Chrome unkernel sol_input.py |", "|---|---|" + "---:|".repeat(10));
for (const p of "ENS") for (const c of ["small-1","small-2","small-3","large-1","large-2"]) {
  const v = [[nat,"cpython sol.py"],[nat,"cpython sol_input.py"],[np,"pyodide sol.py"],[np,"pyodide sol_input.py"],[bp,"pyodide sol.py"],[bp,"pyodide sol_input.py"],[nu,"unkernel python3 sol.py"],[nu,"unkernel python3 sol_input.py"],[bu,"unkernel python3 sol.py"],[bu,"unkernel python3 sol_input.py"]].map(([s,r]) => f(get(s,p,c,r)));
  L.push(`| ${p} | ${c} | ${v.join(" | ")} |`);
}
L.push("", `開機：Node unkernel ${nu?.boot} ms，Chrome unkernel ${bu?.boot} ms，Node Pyodide ${np?.boot} ms，Chrome Pyodide（worker 內）${bp?.boot} ms。本機 \`python -c pass\` ${get(nat,"-","-","cpython -c pass")} ms。`);
fs.writeFileSync("tables.md", L.join("\n") + "\n");
console.log(L.join("\n"));
