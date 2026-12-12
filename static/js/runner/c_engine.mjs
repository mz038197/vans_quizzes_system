// The C engine for run.mjs (VC-184): unkernel (Linux in wasm) with the tcc image of tools/c_image/.
//   const engine = createCEngine({ moduleURL: '/runtime/unkernel/<ver>/web.mjs', imageURL: '/runtime/c-image/<id>/alpine-tcc.erofs' });
//   createRunner({ c: engine })
// One VM for the page. compile() writes the source to /tmp/p<n>/main.c and runs `tcc -o prog main.c` once;
// the source text is the cache key, and the cache lives while the page is open. execute() runs ./prog for one
// case. When the signal aborts (the time limit or 停止), the engine sends SIGKILL to the program; the VM stays.
// unkernel needs JSPI (Chrome and Edge 137+). hasJspi() tells if the browser has it; prepare() fails with
// NO_JSPI_MESSAGE when it does not, before any download.
// importModule and globalObject are for tests.
import { STDERR_LIMIT_BYTES } from './run.mjs';

export const NO_JSPI_MESSAGE = '這個瀏覽器不能執行 C 程式。請用新版 Chrome 或 Edge（137 版以上）。';

// The guest memory. The research (VC-153, VC-159, VC-161) used 512 MiB.
const MEMORY_MIB = 512;

const SIGNAL_NAMES = { 4: 'Illegal instruction', 6: 'Aborted', 7: 'Bus error', 8: 'Floating point exception',
                       9: 'Killed', 11: 'Segmentation fault' };

export function hasJspi(globalObject = globalThis) {
  const wasm = globalObject.WebAssembly;
  return typeof wasm?.Suspending === 'function' && typeof wasm?.promising === 'function';
}

function abortError() {
  return new DOMException('The program was stopped.', 'AbortError');
}

// Read a byte stream. Keep at most `keep` bytes; call onOver once when the stream has more.
async function collect(stream, keep, onOver) {
  const reader = stream.getReader();
  const chunks = [];
  let size = 0;
  let over = false;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    if (over) continue;
    if (size + value.length > keep) {
      chunks.push(value.subarray(0, keep - size));
      size = keep;
      over = true;
      onOver?.();
    } else {
      chunks.push(value);
      size += value.length;
    }
  }
  const bytes = new Uint8Array(size);
  let at = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, at);
    at += chunk.length;
  }
  return new TextDecoder().decode(bytes);
}

export function createCEngine({ moduleURL, imageURL, worker = false, importModule = (url) => import(url),
                                globalObject = globalThis }) {
  let booted = null;              // Promise of the VM
  const programs = new Map();     // source text -> Promise of { result, dir }
  let nextProgram = 1;

  function vm() {
    if (!booted) {
      const own = (async () => {
        if (!hasJspi(globalObject)) throw new Error(NO_JSPI_MESSAGE);
        const { createKernel } = await importModule(moduleURL);
        const kernel = await createKernel({ distro: imageURL, memoryMiB: MEMORY_MIB, worker });
        await kernel.exec('true');   // wait for the guest init
        return kernel;
      })();
      booted = own;
      own.catch(() => { if (booted === own) booted = null; });
    }
    return booted;
  }

  async function prepare() {
    await vm();
  }

  function compiled(source) {
    if (!programs.has(source)) {
      const own = (async () => {
        const kernel = await vm();
        const dir = `/tmp/p${nextProgram++}`;
        await kernel.exec('sh', ['-c', `mkdir -p ${dir} && cat > ${dir}/main.c`], { input: source });
        const r = await kernel.exec('tcc', ['-o', 'prog', 'main.c'], { cwd: dir });
        if (r.exitCode === 0) return { result: { ok: true }, dir };
        return { result: { ok: false, stderr: r.stderr || r.stdout || `tcc: exit code ${r.exitCode}` }, dir: null };
      })();
      programs.set(source, own);
      own.catch(() => { if (programs.get(source) === own) programs.delete(source); });
    }
    return programs.get(source);
  }

  async function compile(source) {
    return (await compiled(source)).result;
  }

  async function execute({ source, input, signal, outputLimitBytes }) {
    if (signal?.aborted) throw abortError();
    const { result, dir } = await compiled(source);
    if (!result.ok) throw new Error('The program did not compile.');
    const kernel = await vm();
    if (signal?.aborted) throw abortError();
    const start = performance.now();
    const proc = await kernel.spawn(`${dir}/prog`, [], { pty: false, cwd: dir });
    let stopped = false;
    const kill = () => proc.kill('KILL');
    const onAbort = () => {
      stopped = true;
      kill();
    };
    signal?.addEventListener('abort', onAbort, { once: true });
    if (signal?.aborted) onAbort();
    const feed = async () => {
      const writer = proc.stdin.getWriter();
      if (input) await writer.write(new TextEncoder().encode(input)).catch(() => {});
      await writer.close().catch(() => {});
    };
    try {
      // One byte more than the limit, so that run.mjs sees the output-limit.
      const [stdout, stderr] = await Promise.all([
        collect(proc.stdout, outputLimitBytes + 1, kill),
        collect(proc.stderr, STDERR_LIMIT_BYTES),
        feed(),
      ]);
      const end = await proc.ended;
      const timeMs = Math.round(performance.now() - start);
      if (stopped) throw abortError();
      if (end.type === 'exit') return { stdout, stderr, exitCode: end.code, timeMs };
      if (end.type === 'signal') {
        const name = SIGNAL_NAMES[end.signal] ?? `Killed by signal ${end.signal}`;
        return { stdout, stderr: `${stderr}${stderr && !stderr.endsWith('\n') ? '\n' : ''}${name}\n`,
                 exitCode: 128 + end.signal, timeMs };
      }
      throw new Error('The program did not end.');
    } catch (error) {
      await proc.close?.().catch(() => {});
      if (stopped) throw abortError();
      throw error;
    } finally {
      signal?.removeEventListener('abort', onAbort);
    }
  }

  return { prepare, compile, execute };
}
