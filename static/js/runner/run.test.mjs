import { test } from 'node:test';
import assert from 'node:assert/strict';

import { createRunner } from './run.mjs';

// A fake engine. The case input tells it what to do:
//   "echo:<text>"  write <text> to stdout, exit 0
//   "exit:<n>"     write "42" to stdout, exit with <n>
//   "big:<n>"      write <n> bytes to stdout
//   "err:<n>"      write <n> bytes to stderr, then "ok" to stdout
//   "hang"         run until the signal aborts it
function fakeEngine({ compileResult = { ok: true } } = {}) {
  const calls = { prepare: 0, compile: 0, execute: [] };
  const engine = {
    calls,
    async prepare() {
      calls.prepare += 1;
    },
    async compile() {
      calls.compile += 1;
      return compileResult;
    },
    execute({ input, signal }) {
      calls.execute.push(input);
      const [kind, arg = ''] = input.split(/:(.*)/s);
      if (kind === 'hang') {
        return new Promise((resolve, reject) => {
          signal.addEventListener('abort', () => reject(new DOMException('stopped', 'AbortError')));
        });
      }
      const result = { stdout: '', stderr: '', exitCode: 0, timeMs: 3 };
      if (kind === 'echo') result.stdout = arg;
      if (kind === 'exit') Object.assign(result, { stdout: '42', exitCode: Number(arg) });
      if (kind === 'big') result.stdout = 'x'.repeat(Number(arg));
      if (kind === 'err') Object.assign(result, { stdout: 'ok', stderr: 'e'.repeat(Number(arg)) });
      return Promise.resolve(result);
    },
  };
  return engine;
}

function cases(...inputs) {
  return inputs.map((input, i) => ({ id: `t${i + 1}`, input }));
}

test('run: returns the compile result and one result for each case', async () => {
  const runner = createRunner({ python: fakeEngine() });
  const result = await runner.run({
    language: 'python', source: 'print(1)', cases: cases('echo:1\n', 'echo:2\n'),
  });
  assert.deepEqual(result, {
    compile: { ok: true },
    cases: [
      { id: 't1', outcome: 'ok', stdout: '1\n', stderr: '', exitCode: 0, timeMs: 3 },
      { id: 't2', outcome: 'ok', stdout: '2\n', stderr: '', exitCode: 0, timeMs: 3 },
    ],
  });
});

test('run: calls prepare() first when the runtime is not ready, and only once', async () => {
  const engine = fakeEngine();
  const runner = createRunner({ python: engine });
  await runner.run({ language: 'python', source: '', cases: cases('echo:a') });
  await runner.run({ language: 'python', source: '', cases: cases('echo:a') });
  assert.equal(engine.calls.prepare, 1);
});

test('prepare: starts the runtime and runs no program', async () => {
  const engine = fakeEngine();
  const runner = createRunner({ python: engine });
  await runner.prepare('python');
  await runner.prepare('python');
  assert.equal(engine.calls.prepare, 1);
  assert.equal(engine.calls.compile, 0);
  assert.deepEqual(engine.calls.execute, []);
});

test('run: a compile failure gives an empty cases list and runs no case', async () => {
  const engine = fakeEngine({ compileResult: { ok: false, stderr: 'prog.c:1: error' } });
  const runner = createRunner({ c: engine });
  const result = await runner.run({ language: 'c', source: 'int', cases: cases('echo:1', 'echo:2') });
  assert.deepEqual(result, { compile: { ok: false, stderr: 'prog.c:1: error' }, cases: [] });
  assert.deepEqual(engine.calls.execute, []);
});

test('run: an exit code that is not 0 is run-error, also when the output is correct', async () => {
  const runner = createRunner({ c: fakeEngine() });
  const result = await runner.run({ language: 'c', source: '', cases: cases('exit:1', 'exit:0') });
  assert.equal(result.cases[0].outcome, 'run-error');
  assert.equal(result.cases[0].stdout, '42');
  assert.equal(result.cases[0].exitCode, 1);
  assert.equal(result.cases[1].outcome, 'ok');
});

test('run: stdout over the output limit is output-limit for that case only', async () => {
  const runner = createRunner({ python: fakeEngine() });
  const result = await runner.run({
    language: 'python', source: '', cases: cases('big:11', 'big:10'), outputLimitBytes: 10,
  });
  assert.equal(result.cases[0].outcome, 'output-limit');
  assert.equal(result.cases[0].stdout.length, 10);
  assert.equal(result.cases[1].outcome, 'ok');
});

test('run: the default output limit is 1 MiB', async () => {
  const runner = createRunner({ python: fakeEngine() });
  const result = await runner.run({
    language: 'python', source: '', cases: cases(`big:${1024 * 1024}`, `big:${1024 * 1024 + 1}`),
  });
  assert.deepEqual(result.cases.map((c) => c.outcome), ['ok', 'output-limit']);
});

test('run: output-limit comes before run-error', async () => {
  const engine = fakeEngine();
  const execute = engine.execute;
  engine.execute = async (args) => ({ ...(await execute(args)), exitCode: 1 });
  const runner = createRunner({ python: engine });
  const result = await runner.run({
    language: 'python', source: '', cases: cases('big:11'), outputLimitBytes: 10,
  });
  assert.equal(result.cases[0].outcome, 'output-limit');
});

test('run: stderr over 64 KiB is cut to 64 KiB and the outcome does not change', async () => {
  const runner = createRunner({ python: fakeEngine() });
  const result = await runner.run({
    language: 'python', source: '', cases: cases(`err:${64 * 1024 + 5}`, `err:${64 * 1024}`),
  });
  assert.equal(result.cases[0].outcome, 'ok');
  assert.equal(result.cases[0].stderr.length, 64 * 1024);
  assert.equal(result.cases[1].stderr.length, 64 * 1024);
});

test('run: a cut does not break a multi-byte character', async () => {
  const engine = fakeEngine();
  engine.execute = async () => ({ stdout: '', stderr: '錯'.repeat(30000), exitCode: 0, timeMs: 1 });
  const runner = createRunner({ python: engine });
  const result = await runner.run({ language: 'python', source: '', cases: cases('x') });
  // 錯 is 3 bytes in UTF-8: 65536 bytes hold 21845 whole characters.
  assert.equal(result.cases[0].stderr, '錯'.repeat(21845));
});

test('run: a compile message over 64 KiB is cut to 64 KiB', async () => {
  const engine = fakeEngine({ compileResult: { ok: false, stderr: 'e'.repeat(70000) } });
  const runner = createRunner({ c: engine });
  const result = await runner.run({ language: 'c', source: '', cases: cases('echo:1') });
  assert.equal(result.compile.stderr.length, 64 * 1024);
});

test('run: a case over the time limit is timelimit, and the other cases continue', async () => {
  const runner = createRunner({ python: fakeEngine() });
  const result = await runner.run({
    language: 'python', source: '', cases: cases('echo:1', 'hang', 'echo:3'), timeLimitMs: 30,
  });
  assert.deepEqual(result.cases.map((c) => c.outcome), ['ok', 'timelimit', 'ok']);
  assert.equal(result.cases[1].timeMs, 30);
  assert.equal(result.cases[2].stdout, '3');
});

test('run: timelimit comes before output-limit', async () => {
  const engine = fakeEngine();
  // An engine that resolves with its partial output when the time limit stops it.
  engine.execute = ({ signal }) => new Promise((resolve) => {
    signal.addEventListener('abort', () => resolve({ stdout: 'x'.repeat(20), stderr: '', exitCode: 137, timeMs: 31 }));
  });
  const runner = createRunner({ python: engine });
  const result = await runner.run({
    language: 'python', source: '', cases: cases('x'), timeLimitMs: 30, outputLimitBytes: 10,
  });
  assert.equal(result.cases[0].outcome, 'timelimit');
  assert.equal(result.cases[0].stdout.length, 10);
});

test('run: an engine failure in one case is run-error with the message in stderr', async () => {
  const engine = fakeEngine();
  engine.execute = async () => { throw new Error('worker crashed'); };
  const runner = createRunner({ python: engine });
  const result = await runner.run({ language: 'python', source: '', cases: cases('x') });
  assert.equal(result.cases[0].outcome, 'run-error');
  assert.match(result.cases[0].stderr, /worker crashed/);
});

test('run: after the signal, run() returns, and the running and later cases are aborted', async () => {
  const stop = new AbortController();
  const runner = createRunner({ python: fakeEngine() });
  const pending = runner.run({
    language: 'python', source: '', cases: cases('echo:1', 'hang', 'echo:3'),
    timeLimitMs: 10000, signal: stop.signal,
    onProgress: ({ done }) => { if (done === 1) setTimeout(() => stop.abort(), 5); },
  });
  const result = await pending;
  assert.deepEqual(result.cases.map((c) => [c.id, c.outcome]), [
    ['t1', 'ok'], ['t2', 'aborted'], ['t3', 'aborted'],
  ]);
});

test('run: a signal that is already aborted runs no case', async () => {
  const engine = fakeEngine();
  const runner = createRunner({ python: engine });
  const result = await runner.run({
    language: 'python', source: '', cases: cases('echo:1', 'echo:2'), signal: AbortSignal.abort(),
  });
  assert.deepEqual(result.cases.map((c) => c.outcome), ['aborted', 'aborted']);
  assert.deepEqual(engine.calls.execute, []);
});

test('run: onProgress is called once for each finished case', async () => {
  const calls = [];
  const runner = createRunner({ python: fakeEngine() });
  await runner.run({
    language: 'python', source: '', cases: cases('echo:1', 'hang', 'exit:2'), timeLimitMs: 20,
    onProgress: ({ done, total, result }) => calls.push([done, total, result.id, result.outcome]),
  });
  assert.deepEqual(calls, [
    [1, 3, 't1', 'ok'], [2, 3, 't2', 'timelimit'], [3, 3, 't3', 'run-error'],
  ]);
});
