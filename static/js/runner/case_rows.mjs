// The Test Case rows of a 程式題 (VC-185). Plain ES module: no DOM, no Worker.
// The take page draws these rows with the CSS classes pc-cases / pc-case (static/css/program_code.css);
// the result page (VC-188) uses the same classes.
//   publicCases(tests) -> [{ id, input }]  the cases that 「執行」 runs
//   runRows(runResult, tests, timeLimitMs) -> { compileError, rows }
//     tests are the Test Cases from the Test Case API, in order: { id, hidden, input, output | digest }.
//     A compile error gives its stderr and no rows. Each row is
//       { id, number, hidden, verdict, label, time, detail }
//     number counts all Test Cases from 1. verdict is a verdict of verdict.mjs, or 'aborted'.
//     detail is null for 通過 and 已停止; else { input, expected, actual, message, stderr }, where message names
//     the first different token (only for 答案錯誤).
import { judge } from './judge.mjs';
import { VERDICT_LABELS, verdictFor } from './verdict.mjs';

export const ABORTED_LABEL = '已停止';

export function publicCases(tests) {
  return tests.filter((t) => !t.hidden).map((t) => ({ id: t.id, input: t.input }));
}

function timeText(c, timeLimitMs) {
  if (c.outcome === 'timelimit') return `超過 ${timeLimitMs} ms`;
  return c.timeMs == null ? '—' : `${Math.round(c.timeMs)} ms`;
}

export function runRows(result, tests, timeLimitMs) {
  if (!result.compile.ok) return { compileError: result.compile.stderr, rows: [] };
  const byId = new Map(tests.map((t, i) => [t.id, { test: t, number: i + 1 }]));
  const rows = result.cases.map((c) => {
    const { test, number } = byId.get(c.id);
    const compared = c.outcome === 'ok' ? judge(test.output, c.stdout) : null;
    const verdict = verdictFor({ compileOk: true, outcome: c.outcome, passed: compared && compared.pass }) || 'aborted';
    const failed = verdict !== 'correct' && verdict !== 'aborted';
    return {
      id: c.id,
      number,
      hidden: false,
      verdict,
      label: verdict === 'aborted' ? ABORTED_LABEL : VERDICT_LABELS[verdict],
      time: timeText(c, timeLimitMs),
      detail: failed
        ? { input: test.input, expected: test.output, actual: c.stdout, message: compared && compared.message, stderr: c.stderr }
        : null,
    };
  });
  return { compileError: null, rows };
}
