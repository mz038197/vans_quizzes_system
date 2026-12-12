// VC-161: time the mock E, N and S reference solutions in unkernel (tcc, python3) and Pyodide.
// Works in Node and in the browser. The caller gives the file loader and the runtimes.

export const PROBLEMS = ["E", "N", "S"];
export const CASES = ["small-1", "small-2", "small-3", "large-1", "large-2"];

const norm = (s) => s.replace(/\r\n/g, "\n").replace(/\s+$/, "");
const ms = (t) => Math.round(t * 10) / 10;
const median = (a) => { const b = [...a].sort((x, y) => x - y); return b[Math.floor(b.length / 2)]; };

export async function loadProblems(readText) {
  const out = {};
  for (const p of PROBLEMS) {
    const cases = {};
    for (const c of CASES) cases[c] = { input: await readText(`${p}/tests/${c}.in`), expected: await readText(`${p}/tests/${c}.out`) };
    out[p] = { c: await readText(`${p}/sol.c`), py: await readText(`${p}/sol.py`), pyInput: await readText(`${p}/sol_input.py`), cases };
  }
  return out;
}

async function timeRuns(n, fn) {
  const times = []; let ok = true, err = "";
  for (let i = 0; i < n; i++) {
    const t0 = performance.now();
    const r = await fn();
    times.push(performance.now() - t0);
    if (!r.ok) { ok = false; err = r.err; }
  }
  return { median: ms(median(times)), min: ms(Math.min(...times)), ok, ...(ok ? {} : { err: err.slice(0, 300) }) };
}

// unkernel: tcc and python3 in one VM (alpine-tccpy image).
export async function benchUnkernel(createKernel, distro, problems, { repeat = 3, log = () => {}, worker = false, python = true } = {}) {
  const res = { boot: null, rows: [] };
  const t0 = performance.now();
  const vm = await createKernel({ distro, memoryMiB: 512, worker });
  await vm.exec("true");
  res.boot = ms(performance.now() - t0);
  log({ boot: res.boot });
  const write = (path, text) => vm.exec("sh", ["-c", `cat > ${path}`], { input: text });
  for (const [p, prob] of Object.entries(problems)) {
    await write(`/tmp/${p}.c`, prob.c);
    await write(`/tmp/${p}.py`, prob.py);
    await write(`/tmp/${p}_input.py`, prob.pyInput);
    const comp = await timeRuns(repeat, async () => {
      const r = await vm.exec("tcc", ["-o", `/tmp/${p}`, `/tmp/${p}.c`]);
      return { ok: r.exitCode === 0, err: r.stderr };
    });
    res.rows.push({ problem: p, case: "-", runner: "unkernel tcc compile", ...comp });
    log(res.rows.at(-1));
    for (const [cname, tc] of Object.entries(prob.cases)) {
      const check = (r) => ({ ok: r.exitCode === 0 && norm(r.stdout) === norm(tc.expected), err: r.stderr || `exit ${r.exitCode}` });
      const runners = [
        ["unkernel tcc run", () => vm.exec(`/tmp/${p}`, [], { input: tc.input })],
        ["unkernel tcc -run", () => vm.exec("tcc", ["-run", `/tmp/${p}.c`], { input: tc.input })],
      ];
      if (python) runners.push(
        ["unkernel python3 sol.py", () => vm.exec("python3", [`/tmp/${p}.py`], { input: tc.input })],
        ["unkernel python3 sol_input.py", () => vm.exec("python3", [`/tmp/${p}_input.py`], { input: tc.input })],
      );
      for (const [name, fn] of runners) {
        const r = await timeRuns(repeat, async () => check(await fn()));
        res.rows.push({ problem: p, case: cname, runner: name, ...r });
        log(res.rows.at(-1));
      }
    }
  }
  await vm.stop();
  return res;
}

// Pyodide: one instance, a fresh globals dict for each run, stdin through read(buf).
export async function benchPyodide(loadPyodide, loadOpts, problems, { repeat = 3, log = () => {} } = {}) {
  const res = { boot: null, rows: [] };
  const t0 = performance.now();
  const py = await loadPyodide(loadOpts);
  res.boot = ms(performance.now() - t0);
  log({ boot: res.boot });
  const dec = new TextDecoder();
  const run = (code, input) => {
    const bytes = new TextEncoder().encode(input);
    let off = 0;
    py.setStdin({ read(buf) { const n = Math.min(buf.length, bytes.length - off); buf.set(bytes.subarray(off, off + n)); off += n; return n; } });
    const chunks = [];
    py.setStdout({ write(buf) { chunks.push(buf.slice()); return buf.length; } });
    let err = "";
    py.setStderr({ write(buf) { err += dec.decode(buf); return buf.length; } });
    const g = py.toPy({ __name__: "__main__" });
    try {
      py.runPython(code, { globals: g });
      py.runPython("import sys; sys.stdout.flush()");
    } catch (e) { err += String(e); } finally { g.destroy(); }
    let total = 0; for (const c of chunks) total += c.length;
    const all = new Uint8Array(total); let o = 0; for (const c of chunks) { all.set(c, o); o += c.length; }
    return { stdout: dec.decode(all), err };
  };
  for (const [p, prob] of Object.entries(problems)) {
    for (const [cname, tc] of Object.entries(prob.cases)) {
      for (const [name, code] of [["pyodide sol.py", prob.py], ["pyodide sol_input.py", prob.pyInput]]) {
        const r = await timeRuns(repeat, async () => { const x = run(code, tc.input); return { ok: !x.err && norm(x.stdout) === norm(tc.expected), err: x.err }; });
        res.rows.push({ problem: p, case: cname, runner: name, ...r });
        log(res.rows.at(-1));
      }
    }
  }
  return res;
}
