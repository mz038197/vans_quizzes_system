// VC-183: the Python engine (the adapter that owns the Web Worker), with a fake Worker.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { createPythonEngine } from './python_engine.mjs';
import { createRunner } from './run.mjs';

// A fake module Worker. It answers like python_worker.mjs:
//   load            -> ok (or the error in loadError)
//   compile         -> { ok: true }
//   run, input "hang" -> no answer (an infinite loop)
//   run, input "crash" -> a Worker error event
//   run, other input -> stdout = input
function fakeWorkers({ loadError = null } = {}) {
  const workers = [];
  function createWorker(url) {
    const worker = {
      url: String(url),
      messages: [],
      terminated: false,
      onmessage: null,
      onerror: null,
      postMessage(message) {
        worker.messages.push(message);
        const answer = (data) => setTimeout(() => !worker.terminated && worker.onmessage?.({ data }), 1);
        if (message.type === 'load') answer(loadError ? { id: message.id, error: loadError } : { id: message.id, ok: true });
        if (message.type === 'compile') answer({ id: message.id, result: { ok: true } });
        if (message.type === 'run') {
          if (message.input === 'hang') return;
          if (message.input === 'crash') {
            setTimeout(() => worker.onerror?.({ message: 'RangeError: memory' }), 1);
            return;
          }
          answer({ id: message.id, result: { stdout: message.input, stderr: '', exitCode: 0, timeMs: 2 } });
        }
      },
      terminate() {
        worker.terminated = true;
      },
    };
    workers.push(worker);
    return worker;
  }
  return { workers, createWorker };
}

const INDEX = '/runtime/pyodide/314.0.8/';

test('prepare() starts one worker and loads Pyodide from the index URL', async () => {
  const fake = fakeWorkers();
  const engine = createPythonEngine({ indexURL: INDEX, createWorker: fake.createWorker });
  await engine.prepare();
  await engine.prepare();
  assert.equal(fake.workers.length, 1);
  assert.deepEqual(fake.workers[0].messages.map(m => [m.type, m.indexURL]), [['load', INDEX]]);
});

test('execute() sends the case to the worker and returns its result', async () => {
  const fake = fakeWorkers();
  const engine = createPythonEngine({ indexURL: INDEX, createWorker: fake.createWorker });
  await engine.prepare();
  const result = await engine.execute({ source: 'print(input())', input: 'hi\n', signal: new AbortController().signal,
                                        outputLimitBytes: 100 });
  assert.deepEqual(result, { stdout: 'hi\n', stderr: '', exitCode: 0, timeMs: 2 });
  const run = fake.workers[0].messages.at(-1);
  assert.equal(run.source, 'print(input())');
  assert.equal(run.outputLimitBytes, 100);
});

test('an abort terminates the worker and a new worker is ready before execute() settles', async () => {
  const fake = fakeWorkers();
  const engine = createPythonEngine({ indexURL: INDEX, createWorker: fake.createWorker });
  await engine.prepare();
  const controller = new AbortController();
  const pending = engine.execute({ source: 'while True: pass', input: 'hang', signal: controller.signal, outputLimitBytes: 100 });
  setTimeout(() => controller.abort(), 5);
  await assert.rejects(pending);
  assert.equal(fake.workers.length, 2);
  assert.equal(fake.workers[0].terminated, true);
  assert.deepEqual(fake.workers[1].messages.map(m => m.type), ['load']);
  const next = await engine.execute({ source: 's', input: 'again', signal: new AbortController().signal, outputLimitBytes: 100 });
  assert.equal(next.stdout, 'again');
});

test('a worker error rejects the running case, and the next case gets a new worker', async () => {
  const fake = fakeWorkers();
  const engine = createPythonEngine({ indexURL: INDEX, createWorker: fake.createWorker });
  await engine.prepare();
  await assert.rejects(
    engine.execute({ source: 's', input: 'crash', signal: new AbortController().signal, outputLimitBytes: 100 }),
    /memory/);
  const next = await engine.execute({ source: 's', input: 'ok', signal: new AbortController().signal, outputLimitBytes: 100 });
  assert.equal(next.stdout, 'ok');
  assert.equal(fake.workers.length, 2);
});

test('a load error rejects prepare(), and a later prepare() tries again', async () => {
  let fail = true;
  const fake = fakeWorkers({ loadError: 'cannot load' });
  const engine = createPythonEngine({
    indexURL: INDEX,
    createWorker: (url) => {
      const worker = fake.createWorker(url);
      if (!fail) worker.postMessage = (m) => setTimeout(() => worker.onmessage({ data: { id: m.id, ok: true } }), 1);
      return worker;
    },
  });
  await assert.rejects(engine.prepare(), /cannot load/);
  fail = false;
  await engine.prepare();
  assert.equal(fake.workers.length, 2);
});

test('with run(): an infinite loop is timelimit and the other cases go on', async () => {
  const fake = fakeWorkers();
  const runner = createRunner({ python: createPythonEngine({ indexURL: INDEX, createWorker: fake.createWorker }) });
  const progress = [];
  const result = await runner.run({
    language: 'python', source: 's', timeLimitMs: 30,
    cases: [{ id: 'a', input: 'one' }, { id: 'b', input: 'hang' }, { id: 'c', input: 'three' }],
    onProgress: ({ result }) => progress.push(result.outcome),
  });
  assert.deepEqual(result.cases.map(c => [c.id, c.outcome, c.stdout]),
    [['a', 'ok', 'one'], ['b', 'timelimit', ''], ['c', 'ok', 'three']]);
  assert.equal(result.cases[1].timeMs, 30);
  assert.deepEqual(progress, ['ok', 'timelimit', 'ok']);
});
