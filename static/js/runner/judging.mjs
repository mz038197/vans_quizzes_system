// 「送出評分」 (a Judging) of a 程式題 (VC-186, ADR 0017). Plain ES module: no DOM, no Worker.
//   allCases(tests) -> [{ id, input }]   every Test Case, public and hidden, in order
//   judgingResult(runResult, tests, { salt, source }) -> Promise<{ judged, rows, compileError, passed, total }>
//     A public case is compared by judge() with its output; a hidden case by digest(salt, stdout) and its digest.
//     judged is what the browser hands in: { source, compile, cases: [{ id, outcome, digest, time_ms }] }.
//       digest is digest(salt, stdout) for outcome 'ok', else ''. The server decides the Verdict again.
//     rows are the Test Case rows of case_rows.mjs. A hidden row has no detail: it shows only its Verdict.
//   judgingTitle({ passed, total, at, modified }) -> 「最後一次評分：8 / 12 筆通過，14:32」
import { digest } from './digest.mjs';
import { judge } from './judge.mjs';
import { ABORTED_LABEL } from './case_rows.mjs';
import { VERDICT_LABELS, verdictFor } from './verdict.mjs';

export function allCases(tests) {
  return tests.map((t) => ({ id: t.id, input: t.input }));
}

function timeText(c, timeLimitMs) {
  if (c.outcome === 'timelimit') return `超過 ${timeLimitMs ?? c.timeMs} ms`;
  return c.timeMs == null ? '—' : `${Math.round(c.timeMs)} ms`;
}

export async function judgingResult(result, tests, { salt, source, timeLimitMs }) {
  const total = tests.length;
  if (!result.compile.ok) {
    return {
      judged: { source, compile: { ok: false, stderr: result.compile.stderr }, cases: [] },
      rows: [], compileError: result.compile.stderr, passed: 0, total,
    };
  }
  const byId = new Map(tests.map((t, i) => [t.id, { test: t, number: i + 1 }]));
  const sent = [];
  const rows = [];
  for (const c of result.cases) {
    const { test, number } = byId.get(c.id);
    const outputDigest = c.outcome === 'ok' ? await digest(salt, c.stdout) : '';
    let compared = null;
    if (c.outcome === 'ok') {
      compared = test.hidden ? { pass: outputDigest === test.digest, message: null } : judge(test.output, c.stdout);
    }
    const verdict = verdictFor({ compileOk: true, outcome: c.outcome, passed: compared && compared.pass }) || 'aborted';
    const failed = verdict !== 'correct' && verdict !== 'aborted';
    sent.push({ id: c.id, outcome: c.outcome, digest: outputDigest, time_ms: c.timeMs == null ? null : Math.round(c.timeMs) });
    rows.push({
      id: c.id,
      number,
      hidden: Boolean(test.hidden),
      verdict,
      label: verdict === 'aborted' ? ABORTED_LABEL : VERDICT_LABELS[verdict],
      time: timeText(c, timeLimitMs),
      detail: failed && !test.hidden
        ? { input: test.input, expected: test.output, actual: c.stdout, message: compared && compared.message, stderr: c.stderr }
        : null,
    });
  }
  return {
    judged: { source, compile: { ok: true }, cases: sent },
    rows,
    compileError: null,
    passed: rows.filter((r) => r.verdict === 'correct').length,
    total,
  };
}

const two = (n) => String(n).padStart(2, '0');

export function judgingTitle({ passed, total, at, modified }) {
  const title = `最後一次評分：${passed} / ${total} 筆通過，${two(at.getHours())}:${two(at.getMinutes())}`;
  return modified ? `${title}（程式碼已修改，這個結果不是目前的程式碼）` : title;
}
