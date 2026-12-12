// Verdict names, their order and their Chinese names (program_code, VC-178).
// Plain ES module: no DOM, no Worker.

// The first item that applies wins.
export const VERDICT_ORDER = Object.freeze([
  'compiler-error', 'timelimit', 'output-limit', 'run-error', 'wrong-answer', 'correct',
]);

export const VERDICT_LABELS = Object.freeze({
  'compiler-error': '編譯錯誤',
  timelimit: '逾時',
  'output-limit': '輸出超過上限',
  'run-error': '執行錯誤',
  'wrong-answer': '答案錯誤',
  correct: '通過',
});

// The run failures (the same names as program_code.RUN_FAILURES).
export const RUN_FAILURES = new Set(['timelimit', 'output-limit', 'run-error']);

// compileOk: the compile result of run(). outcome: a case outcome of run().
// passed: the compare result (judge() or the digest match). Returns null for 'aborted'.
export function verdictFor({ compileOk, outcome, passed }) {
  if (!compileOk) return 'compiler-error';
  if (RUN_FAILURES.has(outcome)) return outcome;
  if (outcome !== 'ok') return null;
  return passed ? 'correct' : 'wrong-answer';
}
