// The take page state of a 程式題 that lasts across a page reload (VC-187). Plain ES module: no DOM.
//   storageKey(takeKey, questionId) -> 'program_<takeKey>_<question id>'
//   readEntry(storage, key, language) -> { language, draft_source, judged, saved_at, judged_at } or null
//     judged_at (ms) is the time of the last Judging, for the title of the Judging block after a reload.
//   writeEntry(storage, key, entry) -> true, or false when the storage refuses (private mode, full quota)
//   removeEntries(storage, takeKey, questionIds)   after a hand-in
// storage has the localStorage interface. Every call catches the errors of the storage, so that the page still
// works when localStorage cannot be used. The result of 「執行」 is never stored.
import { digest } from './digest.mjs';
import { ABORTED_LABEL } from './case_rows.mjs';
import { VERDICT_LABELS, verdictFor } from './verdict.mjs';

export function storageKey(takeKey, questionId) {
  return `program_${takeKey}_${questionId}`;
}

function isJudged(judged) {
  return Boolean(judged) && typeof judged === 'object' && typeof judged.source === 'string'
    && Boolean(judged.compile) && typeof judged.compile.ok === 'boolean' && Array.isArray(judged.cases);
}

export function readEntry(storage, key, language) {
  let entry;
  try {
    const raw = storage.getItem(key);
    if (raw == null) return null;
    entry = JSON.parse(raw);
  } catch (error) {
    return null;
  }
  if (!entry || typeof entry !== 'object' || entry.language !== language || typeof entry.draft_source !== 'string') {
    return null;
  }
  const judged = isJudged(entry.judged) ? entry.judged : null;
  return {
    language: entry.language,
    draft_source: entry.draft_source,
    judged,
    saved_at: Number.isFinite(entry.saved_at) ? entry.saved_at : null,
    judged_at: judged && Number.isFinite(entry.judged_at) ? entry.judged_at : null,
  };
}

export function writeEntry(storage, key, entry) {
  try {
    storage.setItem(key, JSON.stringify(entry));
    return true;
  } catch (error) {
    return false;
  }
}

export function removeEntries(storage, takeKey, questionIds) {
  for (const id of questionIds) {
    try {
      storage.removeItem(storageKey(takeKey, id));
    } catch (error) {
      // private mode: nothing was stored
    }
  }
}

// The state of a 程式題 for the question pad and the hand-in confirm box:
//   'judging'   a Judging runs now (評分中)
//   'modified'  the code changed after the last Judging (已修改); the last Judging still counts
//   'judged'    the code is the code of the last Judging (已作答)
//   'unjudged'  code with no Judging (未評分): the student wrote something (not blank, not the starter)
//   'empty'     no Judging and no code of the student (未作答)
// Only 'judged' and 'modified' (and 'judging' with an earlier Judging) have a score.
export function questionState({ starter, source, judged, judging }) {
  if (judging) return 'judging';
  if (judged) return source === judged.source ? 'judged' : 'modified';
  if (source.trim() === '' || source === (starter || '')) return 'empty';
  return 'unjudged';
}

// The hand-in confirm box. questions: [{ number, state }] (number is the 題號 on the page).
// -> { block, notes }: block is the message that stops the hand-in while a Judging runs, else null.
// A Time-up Hand-in does not call this: it hands in at once.
export function handInCheck(questions) {
  const numbers = (state) => questions.filter((q) => q.state === state).map((q) => q.number);
  const list = (ns) => `第 ${ns.join('、')} 題`;
  const running = numbers('judging');
  const unjudged = numbers('unjudged');
  const modified = numbers('modified');
  const notes = [];
  if (unjudged.length) {
    notes.push(`${list(unjudged)}的程式還沒有評分，${unjudged.length > 1 ? '這幾題' : '這一題'}會是 0 分。`);
  }
  if (modified.length) notes.push(`${list(modified)}的程式在最後一次評分之後改過。分數用最後一次評分的結果。`);
  return { block: running.length ? `${list(running)}正在評分，請等評分完成再交卷` : null, notes };
}

// The Judging block after a page reload, from the stored judged and the Test Cases of the Test Case API.
// stdout is not stored, so a case is judged again by its digest: a public case by digest(salt, its output)
// (the same rule as the server, ADR 0017), a hidden case by its digest. No row has a detail.
// A stored case whose Test Case is gone is left out. -> { rows, compileError, passed, total }
export async function restoredJudging(judged, tests, { salt, timeLimitMs }) {
  const total = tests.length;
  if (!judged.compile.ok) return { rows: [], compileError: judged.compile.stderr || '', passed: 0, total };
  const byId = new Map(tests.map((t, i) => [t.id, { test: t, number: i + 1 }]));
  const rows = [];
  for (const c of judged.cases) {
    const found = byId.get(c.id);
    if (!found) continue;
    const { test, number } = found;
    let passed = null;
    if (c.outcome === 'ok') {
      const expected = test.hidden ? test.digest : await digest(salt, test.output);
      passed = c.digest === expected;
    }
    const verdict = verdictFor({ compileOk: true, outcome: c.outcome, passed }) || 'aborted';
    let time = c.time_ms == null ? '—' : `${c.time_ms} ms`;
    if (c.outcome === 'timelimit') time = `超過 ${timeLimitMs} ms`;
    rows.push({
      id: c.id, number, hidden: Boolean(test.hidden), verdict,
      label: verdict === 'aborted' ? ABORTED_LABEL : VERDICT_LABELS[verdict], time, detail: null,
    });
  }
  return { rows, compileError: null, passed: rows.filter((r) => r.verdict === 'correct').length, total };
}
