// 「用參考解答產生輸出」 (VC-183): what the 程式題 editor shows after it runs the Reference Solution.
// Plain ES module: no DOM, no Worker.
//   generatedOutputs(runResult, timeLimitMs) -> { compileError, anySlow, cases: [{ id, output, timeMs, slow, problem, stderr }] }
//     output is the new expected output, or null when the case gives none (a failure or 'aborted').
//     slow is true when the case used more than half of the Case Time Limit: a warning only, the save still works.
//     problem is the Chinese verdict name of a failure, or null.
//   outputChanged(referenceOutput, currentOutput): true when the teacher changed the output so that it does not
//     match the output of the Reference Solution (the compare rule of judge(), ADR 0016).
import { judge } from './judge.mjs';
import { VERDICT_LABELS } from './verdict.mjs';

export function generatedOutputs(result, timeLimitMs) {
  if (!result.compile.ok) return { compileError: result.compile.stderr, anySlow: false, cases: [] };
  const cases = result.cases.map((c) => ({
    id: c.id,
    output: c.outcome === 'ok' ? c.stdout : null,
    timeMs: c.timeMs,
    slow: c.timeMs != null && c.timeMs > timeLimitMs / 2,
    problem: c.outcome === 'ok' || c.outcome === 'aborted' ? null : VERDICT_LABELS[c.outcome],
    stderr: c.stderr,
  }));
  return { compileError: null, anySlow: cases.some((c) => c.slow), cases };
}

export function outputChanged(referenceOutput, currentOutput) {
  if (referenceOutput == null) return false;
  return !judge(referenceOutput, currentOutput).pass;
}
