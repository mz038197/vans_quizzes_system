// VC-184: the C engine (the unkernel adapter), with a fake unkernel module.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { createCEngine, hasJspi, NO_JSPI_MESSAGE } from './c_engine.mjs';
import { createRunner } from './run.mjs';

const MODULE = '/runtime/unkernel/0.3.0-261211-8c60aa6/web.mjs';
const IMAGE = '/runtime/c-image/alpinetcc-3.24.4-0123456789abcdef/alpine-tcc.erofs';
const JSPI = { WebAssembly: { Suspending: function Suspending() {}, promising() {} } };

const encoder = new TextEncoder();

// A fake unkernel. The guest has a file system (a Map) and these programs:
//   true, sh -c 'mkdir -p D && cat > D/main.c', tcc -o prog main.c (cwd D)
//   a compiled program, chosen by a word in its source:
//     ERROR -> tcc fails;  ECHO -> stdout = stdin;  EXIT3 -> exit code 3;  LOOP -> never ends;
//     SEGV -> signal 11;  FLOOD -> writes 1000-byte blocks until it is killed;  STDERR -> 'warn\n' on stderr
function fakeUnkernel() {
  const log = { kernels: [], execs: [], spawns: [], kills: [] };
  function createKernel(options) {
    const files = new Map();
    const vm = {
      options,
      async exec(file, args = [], { input = '', cwd = '/' } = {}) {
        log.execs.push([file, ...args]);
        if (file === 'true') return { stdout: '', stderr: '', exitCode: 0, signal: null };
        if (file === 'sh') {
          const [, dir, path] = /mkdir -p (\S+) && cat > (\S+)$/.exec(args[1]);
          assert.ok(path.startsWith(dir + '/'));
          files.set(path, input);
          return { stdout: '', stderr: '', exitCode: 0, signal: null };
        }
        if (file === 'tcc') {
          const [, out, src] = args;
          const source = files.get(`${cwd}/${src}`);
          if (source.includes('ERROR')) return { stdout: '', stderr: `${src}:1: error: ';' expected\n`, exitCode: 1, signal: null };
          files.set(`${cwd}/${out}`, source);
          return { stdout: '', stderr: '', exitCode: 0, signal: null };
        }
        throw new Error(`fake: no exec for ${file}`);
      },
      async spawn(file, args, opts) {
        assert.equal(opts.pty, false);
        const source = files.get(file);
        if (source === undefined) throw new Error(`fake: ENOENT ${file}`);
        log.spawns.push(file);
        return fakeProcess(source, log);
      },
    };
    log.kernels.push(vm);
    return vm;
  }
  return { log, importModule: async (url) => { log.url = url; return { createKernel: async (o) => createKernel(o) }; } };
}

function fakeProcess(source, log) {
  let input = '';
  let endWith;
  const ended = new Promise((resolve) => { endWith = resolve; });
  let killed = null;
  let out, err;
  const stdout = new ReadableStream({ start(c) { out = c; } });
  const stderr = new ReadableStream({ start(c) { err = c; } });
  const finish = (end) => {
    try { out.close(); } catch {}
    try { err.close(); } catch {}
    endWith(end);
  };
  const proc = {
    stdin: new WritableStream({
      write(chunk) { input += typeof chunk === 'string' ? chunk : new TextDecoder().decode(chunk); },
      close() {
        if (source.includes('ECHO')) { out.enqueue(encoder.encode(input)); finish({ type: 'exit', code: 0 }); }
        else if (source.includes('EXIT3')) { out.enqueue(encoder.encode('7\n')); finish({ type: 'exit', code: 3 }); }
        else if (source.includes('SEGV')) finish({ type: 'signal', signal: 11 });
        else if (source.includes('STDERR')) { err.enqueue(encoder.encode('warn\n')); finish({ type: 'exit', code: 0 }); }
        else if (source.includes('FLOOD')) {
          const timer = setInterval(() => {
            if (killed) { clearInterval(timer); finish({ type: 'signal', signal: 9 }); return; }
            out.enqueue(new Uint8Array(1000).fill(65));
          }, 0);
        }
        // LOOP: no output and no end until it is killed.
      },
    }),
    stdout,
    stderr,
    ended,
    kill(signal) {
      log.kills.push(signal);
      killed = signal;
      if (source.includes('LOOP')) setTimeout(() => finish({ type: 'signal', signal: 9 }), 1);
    },
    async close() {},
  };
  return proc;
}

function engineWith(fake, extra = {}) {
  return createCEngine({ moduleURL: MODULE, imageURL: IMAGE, importModule: fake.importModule, globalObject: JSPI, ...extra });
}

test('hasJspi() needs WebAssembly.Suspending and WebAssembly.promising', () => {
  assert.equal(hasJspi(JSPI), true);
  assert.equal(hasJspi({ WebAssembly: { promising() {} } }), false);
  assert.equal(hasJspi({}), false);
});

test('prepare() loads unkernel once and boots one VM from the image', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake);
  await engine.prepare();
  await engine.prepare();
  assert.equal(fake.log.url, MODULE);
  assert.equal(fake.log.kernels.length, 1);
  assert.equal(fake.log.kernels[0].options.distro, IMAGE);
  assert.deepEqual(fake.log.execs, [['true']]);
});

test('prepare() without JSPI fails with the Chinese message and downloads nothing', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake, { globalObject: {} });
  await assert.rejects(engine.prepare(), { message: NO_JSPI_MESSAGE });
  assert.equal(fake.log.url, undefined);
  assert.match(NO_JSPI_MESSAGE, /137/);
});

test('a failed boot can be tried again', async () => {
  const fake = fakeUnkernel();
  let calls = 0;
  const engine = engineWith(fake, {
    importModule: async (url) => { calls += 1; if (calls === 1) throw new Error('network'); return fake.importModule(url); },
  });
  await assert.rejects(engine.prepare(), /network/);
  await engine.prepare();
  assert.equal(fake.log.kernels.length, 1);
});

test('the program is compiled once for the same source text', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake);
  assert.deepEqual(await engine.compile('int main(){} /* ECHO */'), { ok: true });
  assert.deepEqual(await engine.compile('int main(){} /* ECHO */'), { ok: true });
  const r1 = await engine.execute({ source: 'int main(){} /* ECHO */', input: '1 2\n', outputLimitBytes: 100 });
  const r2 = await engine.execute({ source: 'int main(){} /* ECHO */', input: '3\n', outputLimitBytes: 100 });
  assert.equal(fake.log.execs.filter(e => e[0] === 'tcc').length, 1);
  assert.equal(r1.stdout, '1 2\n');
  assert.equal(r2.stdout, '3\n');
  assert.equal(r1.exitCode, 0);
  assert.equal(typeof r1.timeMs, 'number');
  assert.deepEqual(fake.log.execs.find(e => e[0] === 'tcc').slice(1), ['-o', 'prog', 'main.c']);
});

test('another source text is compiled again', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake);
  await engine.compile('/* ECHO */');
  await engine.compile('/* EXIT3 */');
  assert.equal(fake.log.execs.filter(e => e[0] === 'tcc').length, 2);
  assert.equal((await engine.execute({ source: '/* ECHO */', input: 'a', outputLimitBytes: 100 })).stdout, 'a');
});

test('a compile error gives the tcc message, and the runner runs no case', async () => {
  const fake = fakeUnkernel();
  const runner = createRunner({ c: engineWith(fake) });
  const result = await runner.run({ language: 'c', source: 'int main() { ERROR }',
                                    cases: [{ id: 'a', input: '' }, { id: 'b', input: '' }] });
  assert.deepEqual(result, { compile: { ok: false, stderr: "main.c:1: error: ';' expected\n" }, cases: [] });
  assert.equal(fake.log.spawns.length, 0);
});

test('a non-zero exit code is a run-error with the output', async () => {
  const fake = fakeUnkernel();
  const runner = createRunner({ c: engineWith(fake) });
  const result = await runner.run({ language: 'c', source: '/* EXIT3 */', cases: [{ id: 'a', input: '' }] });
  assert.equal(result.cases[0].outcome, 'run-error');
  assert.equal(result.cases[0].exitCode, 3);
  assert.equal(result.cases[0].stdout, '7\n');
});

test('a program killed by a signal is a run-error and stderr names the signal', async () => {
  const fake = fakeUnkernel();
  const runner = createRunner({ c: engineWith(fake) });
  const result = await runner.run({ language: 'c', source: '/* SEGV */', cases: [{ id: 'a', input: '' }] });
  assert.equal(result.cases[0].outcome, 'run-error');
  assert.equal(result.cases[0].exitCode, 139);
  assert.match(result.cases[0].stderr, /Segmentation fault/);
});

test('stderr comes back', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake);
  const r = await engine.execute({ source: '/* STDERR */', input: '', outputLimitBytes: 100 });
  assert.equal(r.stderr, 'warn\n');
  assert.equal(r.exitCode, 0);
});

test('an infinite loop stops at the Case Time Limit, and the next case runs in the same VM', async () => {
  const fake = fakeUnkernel();
  const r = createRunner({ c: engineWith(fake) });
  const loop = await r.run({ language: 'c', source: '/* LOOP */', timeLimitMs: 30,
                             cases: [{ id: 'a', input: '' }, { id: 'b', input: '' }] });
  assert.deepEqual(loop.cases.map(c => c.outcome), ['timelimit', 'timelimit']);
  assert.deepEqual(loop.cases.map(c => c.timeMs), [30, 30]);
  assert.deepEqual(fake.log.kills, ['KILL', 'KILL']);
  const echo = await r.run({ language: 'c', source: '/* ECHO */', cases: [{ id: 'c', input: 'x\n' }] });
  assert.equal(echo.cases[0].outcome, 'ok');
  assert.equal(fake.log.kernels.length, 1);
});

test('stdout over the output limit kills the program and is an output-limit', async () => {
  const fake = fakeUnkernel();
  const runner = createRunner({ c: engineWith(fake) });
  const result = await runner.run({ language: 'c', source: '/* FLOOD */', outputLimitBytes: 2500,
                                    cases: [{ id: 'a', input: '' }] });
  assert.equal(result.cases[0].outcome, 'output-limit');
  assert.equal(result.cases[0].stdout.length, 2500);
  assert.ok(fake.log.kills.includes('KILL'));
});

test('an aborted signal before the run starts rejects at once', async () => {
  const fake = fakeUnkernel();
  const engine = engineWith(fake);
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(engine.execute({ source: '/* ECHO */', input: '', signal: controller.signal, outputLimitBytes: 9 }),
                       { name: 'AbortError' });
  assert.equal(fake.log.spawns.length, 0);
});
