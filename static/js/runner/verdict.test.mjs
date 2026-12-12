import { test } from 'node:test';
import assert from 'node:assert/strict';

import { verdictFor, VERDICT_LABELS, VERDICT_ORDER } from './verdict.mjs';

test('verdict: the names and the order', () => {
  assert.deepEqual(VERDICT_ORDER, [
    'compiler-error', 'timelimit', 'output-limit', 'run-error', 'wrong-answer', 'correct',
  ]);
});

test('verdict: the Chinese names', () => {
  assert.deepEqual(VERDICT_LABELS, {
    'compiler-error': '編譯錯誤',
    timelimit: '逾時',
    'output-limit': '輸出超過上限',
    'run-error': '執行錯誤',
    'wrong-answer': '答案錯誤',
    correct: '通過',
  });
});

test('verdict: a compile error comes before all other results', () => {
  assert.equal(verdictFor({ compileOk: false, outcome: 'ok', passed: true }), 'compiler-error');
  assert.equal(verdictFor({ compileOk: false, outcome: 'timelimit', passed: false }), 'compiler-error');
});

test('verdict: the outcome of the run comes before the compare', () => {
  assert.equal(verdictFor({ compileOk: true, outcome: 'timelimit', passed: true }), 'timelimit');
  assert.equal(verdictFor({ compileOk: true, outcome: 'output-limit', passed: true }), 'output-limit');
  assert.equal(verdictFor({ compileOk: true, outcome: 'run-error', passed: true }), 'run-error');
});

test('verdict: an ok run is correct or wrong-answer by the compare', () => {
  assert.equal(verdictFor({ compileOk: true, outcome: 'ok', passed: true }), 'correct');
  assert.equal(verdictFor({ compileOk: true, outcome: 'ok', passed: false }), 'wrong-answer');
});

test('verdict: an aborted case has no verdict', () => {
  assert.equal(verdictFor({ compileOk: true, outcome: 'aborted', passed: true }), null);
});
