// VC-183: 「用參考解答產生輸出」 turns a run() result into what the editor shows for each Test Case.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { generatedOutputs, outputChanged } from './generate.mjs';

const ok = (id, stdout, timeMs) => ({ id, outcome: 'ok', stdout, stderr: '', exitCode: 0, timeMs });

test('each ok case gives its stdout as the expected output and its time', () => {
  const view = generatedOutputs({ compile: { ok: true }, cases: [ok('a', '7\n', 12), ok('b', '8\n', 30)] }, 5000);
  assert.equal(view.compileError, null);
  assert.deepEqual(view.cases, [
    { id: 'a', output: '7\n', timeMs: 12, slow: false, problem: null, stderr: '' },
    { id: 'b', output: '8\n', timeMs: 30, slow: false, problem: null, stderr: '' },
  ]);
  assert.equal(view.anySlow, false);
});

test('a case over half of the Case Time Limit is slow', () => {
  const view = generatedOutputs({ compile: { ok: true }, cases: [ok('a', '1', 2500), ok('b', '2', 2501)] }, 5000);
  assert.deepEqual(view.cases.map(c => c.slow), [false, true]);
  assert.equal(view.anySlow, true);
});

test('a case that fails gives no output, the Chinese verdict name and its stderr', () => {
  const view = generatedOutputs({ compile: { ok: true }, cases: [
    { id: 'a', outcome: 'timelimit', stdout: '', stderr: '', exitCode: null, timeMs: 1000 },
    { id: 'b', outcome: 'run-error', stdout: '1\n', stderr: 'ZeroDivisionError', exitCode: 1, timeMs: 3 },
    { id: 'c', outcome: 'output-limit', stdout: 'xxx', stderr: '', exitCode: 0, timeMs: 40 },
  ] }, 1000);
  assert.deepEqual(view.cases.map(c => [c.output, c.problem, c.stderr]), [
    [null, '逾時', ''], [null, '執行錯誤', 'ZeroDivisionError'], [null, '輸出超過上限', ''],
  ]);
  assert.equal(view.cases[0].slow, true);
});

test('a compile error gives its message and no cases', () => {
  const view = generatedOutputs({ compile: { ok: false, stderr: 'SyntaxError' }, cases: [] }, 5000);
  assert.equal(view.compileError, 'SyntaxError');
  assert.deepEqual(view.cases, []);
});

test('an aborted case gives nothing', () => {
  const view = generatedOutputs({ compile: { ok: true }, cases: [
    { id: 'a', outcome: 'aborted', stdout: '', stderr: '', exitCode: null, timeMs: null }] }, 5000);
  assert.deepEqual(view.cases, [{ id: 'a', output: null, timeMs: null, slow: false, problem: null, stderr: '' }]);
});

test('an output is changed when it does not match the reference output by the compare rule', () => {
  assert.equal(outputChanged('1 2\n3\n', '1 2\n3\n'), false);
  assert.equal(outputChanged('1 2\n3\n', '1  2\r\n3'), false);   // white space only
  assert.equal(outputChanged('1 2\n3\n', '1 2\n4\n'), true);
  assert.equal(outputChanged(null, 'anything'), false);          // no reference output yet
});
