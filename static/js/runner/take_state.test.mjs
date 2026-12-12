// VC-187: a 程式題 keeps its code and its last Judging in localStorage, and the question pad and the hand-in
// confirm box tell the student which 程式題 still need a Judging.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  storageKey, readEntry, writeEntry, removeEntries, questionState, handInCheck, restoredJudging,
  sourceBytes, isOverSize, cutSource,
} from './take_state.mjs';

// A Storage with the localStorage interface. throwing: every call throws (private mode, full quota).
function memoryStorage({ throwing = false } = {}) {
  const map = new Map();
  const guard = () => { if (throwing) throw new Error('SecurityError'); };
  return {
    map,
    getItem(k) { guard(); return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { guard(); map.set(k, String(v)); },
    removeItem(k) { guard(); map.delete(k); },
  };
}

const JUDGED = { source: 'print(1)', compile: { ok: true }, cases: [{ id: 'a', outcome: 'ok', digest: 'ff', time_ms: 3 }] };

test('the key is program_<takeKey>_<question id>, so two Class Sessions of one Quiz Bank do not mix', () => {
  assert.equal(storageKey('ABC123-5', 17), 'program_ABC123-5_17');
  assert.notEqual(storageKey('ABC123-5', 17), storageKey('XYZ999-5', 17));
});

test('an entry that was written is read back', () => {
  const storage = memoryStorage();
  const entry = { language: 'python', draft_source: 'x = 1', judged: JUDGED, saved_at: 1700000000000, judged_at: 1699999999000 };
  assert.equal(writeEntry(storage, 'k', entry), true);
  assert.deepEqual(readEntry(storage, 'k', 'python'), entry);
});

test('no entry, bad JSON, a wrong shape or another language read as null', () => {
  const storage = memoryStorage();
  assert.equal(readEntry(storage, 'k', 'python'), null);
  storage.setItem('k', '{bad');
  assert.equal(readEntry(storage, 'k', 'python'), null);
  storage.setItem('k', JSON.stringify({ language: 'python', draft_source: 5 }));
  assert.equal(readEntry(storage, 'k', 'python'), null);
  storage.setItem('k', JSON.stringify({ language: 'c', draft_source: 'int main', judged: null, saved_at: 1 }));
  assert.equal(readEntry(storage, 'k', 'python'), null);
});

test('a stored judged that is not a Judging reads as no Judging, and the code stays', () => {
  const storage = memoryStorage();
  storage.setItem('k', JSON.stringify({ language: 'python', draft_source: 'a', judged: { source: 1 }, saved_at: 1 }));
  assert.deepEqual(readEntry(storage, 'k', 'python'), { language: 'python', draft_source: 'a', judged: null, saved_at: 1, judged_at: null });
});

test('a storage that throws (private mode) reads null and writes false, and nothing throws', () => {
  const storage = memoryStorage({ throwing: true });
  assert.equal(readEntry(storage, 'k', 'python'), null);
  assert.equal(writeEntry(storage, 'k', { language: 'python', draft_source: '', judged: null, saved_at: 1 }), false);
  assert.doesNotThrow(() => removeEntries(storage, 'T-1', [1, 2]));
  assert.equal(readEntry(null, 'k', 'python'), null);
  assert.equal(writeEntry(undefined, 'k', {}), false);
});

test('removeEntries removes the program_ key of each question of this Take only', () => {
  const storage = memoryStorage();
  storage.setItem('program_T-1_1', '{}');
  storage.setItem('program_T-1_2', '{}');
  storage.setItem('program_T-12_1', '{}');
  storage.setItem('take_start_T-1', '5');
  removeEntries(storage, 'T-1', [1, '2']);
  assert.deepEqual([...storage.map.keys()].sort(), ['program_T-12_1', 'take_start_T-1']);
});

const judged = (source) => ({ source, compile: { ok: true }, cases: [] });

test('questionState: a Judging counts as answered; code with no Judging is unjudged', () => {
  const starter = 'n = int(input())\n';
  assert.equal(questionState({ starter: '', source: '  \n', judged: null, judging: false }), 'empty');
  assert.equal(questionState({ starter, source: '  \n', judged: null, judging: false }), 'empty');
  assert.equal(questionState({ starter, source: starter + 'print(n)', judged: null, judging: false }), 'unjudged');
  assert.equal(questionState({ starter, source: 'print(1)', judged: judged('print(1)'), judging: false }), 'judged');
  assert.equal(questionState({ starter, source: starter, judged: judged(starter), judging: false }), 'judged');
});

test('questionState: the unchanged starter code is code, so it is unjudged (未評分), not empty', () => {
  const starter = 'n = int(input())\n';
  assert.equal(questionState({ starter, source: starter, judged: null, judging: false }), 'unjudged');
});

test('questionState: code changed after the last Judging is modified; a running Judging is judging', () => {
  assert.equal(questionState({ starter: '', source: 'print(2)', judged: judged('print(1)'), judging: false }), 'modified');
  assert.equal(questionState({ starter: '', source: 'print(2)', judged: judged('print(1)'), judging: true }), 'judging');
  assert.equal(questionState({ starter: '', source: 'x', judged: null, judging: true }), 'judging');
});

test('handInCheck names the unjudged and the modified 程式題 by their numbers', () => {
  const check = handInCheck([
    { number: 2, state: 'judged' }, { number: 5, state: 'unjudged' }, { number: 7, state: 'unjudged' },
    { number: 8, state: 'empty' }, { number: 9, state: 'modified' },
  ]);
  assert.equal(check.block, null);
  assert.deepEqual(check.notes, [
    '第 5、7 題的程式還沒有評分，這幾題會是 0 分。',
    '第 9 題的程式在最後一次評分之後改過。分數用最後一次評分的結果。',
  ]);
});

test('handInCheck with one unjudged question says 這一題', () => {
  assert.deepEqual(handInCheck([{ number: 3, state: 'unjudged' }]).notes, ['第 3 題的程式還沒有評分，這一題會是 0 分。']);
});

test('handInCheck blocks the hand-in while a Judging runs', () => {
  const check = handInCheck([{ number: 5, state: 'judging' }, { number: 6, state: 'unjudged' }]);
  assert.equal(check.block, '第 5 題正在評分，請等評分完成再交卷');
  assert.equal(handInCheck([{ number: 1, state: 'judging' }, { number: 4, state: 'judging' }]).block,
    '第 1、4 題正在評分，請等評分完成再交卷');
});

test('sourceBytes counts the bytes of UTF-8; isOverSize is true only over the limit', () => {
  assert.equal(sourceBytes('ab'), 2);
  assert.equal(sourceBytes('中'), 3);
  assert.equal(isOverSize('x'.repeat(65536), 65536), false);
  assert.equal(isOverSize('x'.repeat(65537), 65536), true);
  assert.equal(isOverSize('中'.repeat(21846), 65536), true);   // 65,538 bytes
});

test('cutSource keeps the code within the limit and never cuts a character in two', () => {
  assert.equal(cutSource('abc', 10), 'abc');
  assert.equal(cutSource('a中中', 5), 'a中');
  assert.equal(cutSource('a中中', 7), 'a中中');
  assert.equal(cutSource('😀x', 3), '');
  assert.equal(cutSource('😀x', 4), '😀');
});

test('handInCheck names the 程式題 whose code is over the size limit', () => {
  const check = handInCheck([
    { number: 2, state: 'judged', overSize: true }, { number: 4, state: 'unjudged', overSize: false },
    { number: 6, state: 'modified', overSize: true },
  ], { sourceLimitBytes: 65536 });
  assert.equal(check.block, null);
  assert.equal(check.notes[check.notes.length - 1],
    '第 2、6 題的程式碼超過 64 KiB。交卷時只保存前 64 KiB 的程式碼，評分結果不變。');
});

test('handInCheck with nothing to say', () => {
  assert.deepEqual(handInCheck([{ number: 1, state: 'judged' }, { number: 2, state: 'empty' }]), { block: null, notes: [] });
  assert.deepEqual(handInCheck([]), { block: null, notes: [] });
});

test('restoredJudging rebuilds the Judging rows from the stored judged: public and hidden by digest', async () => {
  const { digest } = await import('./digest.mjs');
  const salt = 's1';
  const tests = [
    { id: 'p1', hidden: false, input: '3\n', output: '6\n' },
    { id: 'p2', hidden: false, input: '4\n', output: '8\n' },
    { id: 'h1', hidden: true, input: '5\n', digest: await digest(salt, '10\n') },
    { id: 'h2', hidden: true, input: '6\n', digest: await digest(salt, '12\n') },
  ];
  const stored = {
    source: 'print(int(input())*2)',
    compile: { ok: true },
    cases: [
      { id: 'p1', outcome: 'ok', digest: await digest(salt, '6'), time_ms: 12 },
      { id: 'p2', outcome: 'ok', digest: await digest(salt, '9'), time_ms: 11 },
      { id: 'h1', outcome: 'ok', digest: await digest(salt, '10\n'), time_ms: 10 },
      { id: 'h2', outcome: 'timelimit', digest: '', time_ms: 5000 },
    ],
  };
  const view = await restoredJudging(stored, tests, { salt, timeLimitMs: 5000 });
  assert.equal(view.compileError, null);
  assert.equal(view.passed, 2);
  assert.equal(view.total, 4);
  assert.deepEqual(view.rows.map((r) => [r.id, r.number, r.hidden, r.verdict, r.label, r.time, r.detail]), [
    ['p1', 1, false, 'correct', '通過', '12 ms', null],
    ['p2', 2, false, 'wrong-answer', '答案錯誤', '11 ms', null],
    ['h1', 3, true, 'correct', '通過', '10 ms', null],
    ['h2', 4, true, 'timelimit', '逾時', '超過 5000 ms', null],
  ]);
});

test('restoredJudging: a compile error, and a stored case that is no longer a Test Case', async () => {
  const tests = [{ id: 'p1', hidden: false, input: '', output: '1' }];
  const failed = await restoredJudging({ source: 'x', compile: { ok: false, stderr: 'E1' }, cases: [] }, tests, { salt: 's', timeLimitMs: 1000 });
  assert.deepEqual(failed, { rows: [], compileError: 'E1', passed: 0, total: 1 });
  const gone = await restoredJudging({
    source: 'x', compile: { ok: true },
    cases: [{ id: 'old', outcome: 'ok', digest: 'aa', time_ms: 1 }, { id: 'p1', outcome: 'aborted', digest: '', time_ms: null }],
  }, tests, { salt: 's', timeLimitMs: 1000 });
  assert.deepEqual(gone.rows.map((r) => [r.id, r.verdict, r.label, r.time]), [['p1', 'aborted', '已停止', '—']]);
  assert.equal(gone.passed, 0);
});

test('readEntry keeps judged_at, the time of the last Judging, for the title of the Judging block', () => {
  const storage = memoryStorage();
  writeEntry(storage, 'k', { language: 'c', draft_source: 'int main', judged: JUDGED, saved_at: 9, judged_at: 7 });
  assert.equal(readEntry(storage, 'k', 'c').judged_at, 7);
  writeEntry(storage, 'k', { language: 'c', draft_source: 'int main', judged: null, saved_at: 9, judged_at: 7 });
  assert.equal(readEntry(storage, 'k', 'c').judged_at, null);
});
