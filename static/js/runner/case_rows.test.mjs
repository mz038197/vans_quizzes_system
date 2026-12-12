// VC-185: 「執行」 turns a run() result of the public Test Cases into the Test Case rows of the take page.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { publicCases, runRows } from './case_rows.mjs';

const TESTS = [
  { id: 'p1', hidden: false, input: '3\n', output: '6\n' },
  { id: 'h1', hidden: true, input: '50\n', digest: 'abc' },
  { id: 'p2', hidden: false, input: '4\n', output: '8\n' },
];

const ok = (id, stdout, timeMs) => ({ id, outcome: 'ok', stdout, stderr: '', exitCode: 0, timeMs });

test('publicCases gives the id and input of each public Test Case only', () => {
  assert.deepEqual(publicCases(TESTS), [{ id: 'p1', input: '3\n' }, { id: 'p2', input: '4\n' }]);
});

test('a correct case is a closed row with its number, 公開, 通過 and its time', () => {
  const view = runRows({ compile: { ok: true }, cases: [ok('p1', '6\n', 12), ok('p2', '8', 7)] }, TESTS, 5000);
  assert.equal(view.compileError, null);
  assert.deepEqual(view.rows, [
    { id: 'p1', number: 1, hidden: false, verdict: 'correct', label: '通過', time: '12 ms', detail: null },
    { id: 'p2', number: 3, hidden: false, verdict: 'correct', label: '通過', time: '7 ms', detail: null },
  ]);
});

test('a wrong answer opens a detail with the input, the two outputs and the first different token', () => {
  const view = runRows({ compile: { ok: true }, cases: [ok('p1', '7\n', 3)] }, TESTS, 5000);
  const [row] = view.rows;
  assert.equal(row.verdict, 'wrong-answer');
  assert.equal(row.label, '答案錯誤');
  assert.deepEqual(row.detail, {
    input: '3\n', expected: '6\n', actual: '7\n',
    message: '第 1 行第 1 個值不同：預期「6」，輸出「7」', stderr: '',
  });
});

test('a run error keeps its stderr in the detail; a time limit shows the limit', () => {
  const view = runRows({ compile: { ok: true }, cases: [
    { id: 'p1', outcome: 'run-error', stdout: '', stderr: 'ZeroDivisionError', exitCode: 1, timeMs: 4 },
    { id: 'p2', outcome: 'timelimit', stdout: '', stderr: '', exitCode: null, timeMs: 2000 },
  ] }, TESTS, 2000);
  assert.deepEqual(view.rows.map((r) => [r.label, r.time]), [['執行錯誤', '4 ms'], ['逾時', '超過 2000 ms']]);
  assert.equal(view.rows[0].detail.stderr, 'ZeroDivisionError');
  assert.equal(view.rows[0].detail.message, null);
});

test('a stopped case is 已停止 with no time', () => {
  const view = runRows({ compile: { ok: true }, cases: [
    ok('p1', '6\n', 5),
    { id: 'p2', outcome: 'aborted', stdout: '', stderr: '', exitCode: null, timeMs: null },
  ] }, TESTS, 5000);
  assert.deepEqual(view.rows[1], {
    id: 'p2', number: 3, hidden: false, verdict: 'aborted', label: '已停止', time: '—', detail: null,
  });
});

test('a compile error gives its message once and no rows', () => {
  const view = runRows({ compile: { ok: false, stderr: 'SyntaxError: bad' }, cases: [] }, TESTS, 5000);
  assert.deepEqual(view, { compileError: 'SyntaxError: bad', rows: [] });
});
