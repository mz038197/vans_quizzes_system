// VC-186: 「送出評分」 (a Judging) runs all Test Cases. judging.mjs turns the run() result into the answer that
// the browser hands in (with digests) and into the rows and the title of the 評分 block.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { allCases, judgingResult, judgingTitle } from './judging.mjs';

const SALT = 'salt-1';

const ok = (id, stdout, timeMs) => ({ id, outcome: 'ok', stdout, stderr: '', exitCode: 0, timeMs });

async function tests() {
  const { digest } = await import('./digest.mjs');
  return [
    { id: 'p1', hidden: false, input: '3\n', output: '6\n' },
    { id: 'h1', hidden: true, input: '50\n', digest: await digest(SALT, '100\n') },
    { id: 'h2', hidden: true, input: '4\n', digest: await digest(SALT, '8') },
  ];
}

test('allCases gives the id and input of every Test Case, public and hidden, in order', async () => {
  assert.deepEqual(allCases(await tests()), [
    { id: 'p1', input: '3\n' }, { id: 'h1', input: '50\n' }, { id: 'h2', input: '4\n' },
  ]);
});

test('a public case is judged by judge(), a hidden one by its digest', async () => {
  const t = await tests();
  const result = await judgingResult({
    compile: { ok: true },
    cases: [ok('p1', '6', 12), ok('h1', '100\n', 30), ok('h2', '9\n', 7)],
  }, t, { salt: SALT, source: 'print()' });

  assert.equal(result.passed, 2);
  assert.equal(result.total, 3);
  assert.deepEqual(result.rows.map((r) => [r.number, r.hidden, r.verdict, r.label, r.time]), [
    [1, false, 'correct', '通過', '12 ms'],
    [2, true, 'correct', '通過', '30 ms'],
    [3, true, 'wrong-answer', '答案錯誤', '7 ms'],
  ]);
});

test('a hidden row shows only its Verdict: no input, no output, no stderr', async () => {
  const t = await tests();
  const result = await judgingResult({
    compile: { ok: true },
    cases: [ok('p1', '7', 1), ok('h1', '99', 2), { id: 'h2', outcome: 'run-error', stdout: '', stderr: 'Boom', exitCode: 1, timeMs: 3 }],
  }, t, { salt: SALT, source: 's' });

  assert.equal(result.rows[0].detail.expected, '6\n');
  assert.equal(result.rows[1].detail, null);
  assert.equal(result.rows[2].detail, null);
  assert.equal(result.rows[2].label, '執行錯誤');
});

test('the hand-in answer has the source, the outcome, the digest of stdout and the time of each case', async () => {
  const { digest } = await import('./digest.mjs');
  const t = await tests();
  const result = await judgingResult({
    compile: { ok: true },
    cases: [ok('p1', '6', 12.4), { id: 'h1', outcome: 'timelimit', stdout: '', stderr: '', exitCode: null, timeMs: 5000 }, ok('h2', '8', 7)],
  }, t, { salt: SALT, source: 'print(1)' });

  assert.deepEqual(result.judged, {
    source: 'print(1)',
    compile: { ok: true },
    cases: [
      { id: 'p1', outcome: 'ok', digest: await digest(SALT, '6'), time_ms: 12 },
      { id: 'h1', outcome: 'timelimit', digest: '', time_ms: 5000 },
      { id: 'h2', outcome: 'ok', digest: await digest(SALT, '8'), time_ms: 7 },
    ],
  });
  assert.equal(JSON.stringify(result.judged).includes('stdout'), false);
});

test('a compile error gives no rows, 0 passed and the compile result in the hand-in answer', async () => {
  const t = await tests();
  const result = await judgingResult({ compile: { ok: false, stderr: 'SyntaxError' }, cases: [] }, t, { salt: SALT, source: 'x' });

  assert.equal(result.compileError, 'SyntaxError');
  assert.deepEqual(result.rows, []);
  assert.equal(result.passed, 0);
  assert.equal(result.total, 3);
  assert.deepEqual(result.judged, { source: 'x', compile: { ok: false, stderr: 'SyntaxError' }, cases: [] });
});

test('the title names the passed cases and the time; a changed program adds a note', () => {
  const at = new Date(2026, 11, 12, 14, 32, 5);
  assert.equal(judgingTitle({ passed: 8, total: 12, at, modified: false }), '最後一次評分：8 / 12 筆通過，14:32');
  assert.equal(judgingTitle({ passed: 0, total: 3, at: new Date(2026, 0, 1, 9, 5), modified: true }),
    '最後一次評分：0 / 3 筆通過，09:05（程式碼已修改，這個結果不是目前的程式碼）');
});
