// The runner interface for program_code (ADR 0015): prepare(language) and run({...}).
// Plain ES module: no DOM, no Worker. Each language has an engine (an adapter) that
// does the real work; this module owns the time limit, the output limits, the stop
// signal and the progress calls, so every engine behaves the same.
//
// An engine has these methods:
//   prepare(): Promise            download and start the runtime; run no program
//   compile(source): Promise<{ ok: true } | { ok: false, stderr }>
//   execute({ source, input, signal, outputLimitBytes }):
//       Promise<{ stdout, stderr, exitCode, timeMs }>
//     timeMs counts only the student program. When signal aborts, execute()
//     must stop the program and settle soon (resolve or reject).
//
// createRunner({ c, python }) returns { prepare(language), run({...}) }.
// run({ language, source, cases: [{ id, input }], timeLimitMs, outputLimitBytes, signal, onProgress })
// returns { compile: { ok: true } | { ok: false, stderr },
//           cases: [{ id, outcome, stdout, stderr, exitCode, timeMs }] }.
// outcome is 'ok', 'timelimit', 'output-limit', 'run-error' or 'aborted'.
// A compile failure gives cases: []. After signal aborts, run() returns normally
// and the running and later cases are 'aborted'. onProgress({ done, total, result })
// runs once for each finished case. run() calls prepare() first when needed.

export const OUTPUT_LIMIT_BYTES = 1024 * 1024;
export const STDERR_LIMIT_BYTES = 64 * 1024;
export const DEFAULT_TIME_LIMIT_MS = 5000;

const encoder = new TextEncoder();
const decoder = new TextDecoder();

function byteLength(text) {
  return encoder.encode(text).length;
}

// Cut text to at most maxBytes of UTF-8, and never in the middle of a character.
function cutToBytes(text, maxBytes) {
  const bytes = encoder.encode(text);
  if (bytes.length <= maxBytes) return text;
  let end = maxBytes;
  // A byte 10xxxxxx continues a character; step back to the start of that character.
  while (end > 0 && (bytes[end] & 0xc0) === 0x80) end -= 1;
  return decoder.decode(bytes.subarray(0, end));
}

function abortedCase(id) {
  return { id, outcome: 'aborted', stdout: '', stderr: '', exitCode: null, timeMs: null };
}

function caseOutcome({ stdout, exitCode }, outputLimitBytes) {
  if (byteLength(stdout) > outputLimitBytes) return 'output-limit';
  if (exitCode !== 0) return 'run-error';
  return 'ok';
}

export function createRunner(engines) {
  const prepared = new Map();

  function engineFor(language) {
    const engine = engines[language];
    if (!engine) throw new Error(`no engine for language: ${language}`);
    return engine;
  }

  function prepare(language) {
    if (!prepared.has(language)) {
      const promise = engineFor(language).prepare();
      prepared.set(language, promise);
      promise.catch(() => prepared.delete(language));
    }
    return prepared.get(language);
  }

  // Run one case with its own time limit. The stop signal also stops it.
  // Returns { timedOut, stopped, result, error }.
  async function executeCase(engine, { source, input, timeLimitMs, outputLimitBytes, signal }) {
    const controller = new AbortController();
    let timedOut = false;
    let stopped = false;
    const onStop = () => {
      stopped = true;
      controller.abort();
    };
    signal?.addEventListener('abort', onStop);
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeLimitMs);
    try {
      const result = await engine.execute({ source, input, signal: controller.signal, outputLimitBytes });
      return { timedOut, stopped, result };
    } catch (error) {
      return { timedOut, stopped, error };
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', onStop);
    }
  }

  async function run({
    language, source, cases,
    timeLimitMs = DEFAULT_TIME_LIMIT_MS, outputLimitBytes = OUTPUT_LIMIT_BYTES,
    signal, onProgress,
  }) {
    const engine = engineFor(language);
    await prepare(language);
    const compile = await engine.compile(source);
    if (!compile.ok) {
      return { compile: { ok: false, stderr: cutToBytes(compile.stderr ?? '', STDERR_LIMIT_BYTES) }, cases: [] };
    }
    const results = [];
    for (const testCase of cases) {
      if (signal?.aborted) {
        results.push(abortedCase(testCase.id));
        continue;
      }
      const { timedOut, stopped, result, error } = await executeCase(engine, {
        source, input: testCase.input, timeLimitMs, outputLimitBytes, signal,
      });
      if (stopped) {
        results.push(abortedCase(testCase.id));
        continue;
      }
      const r = result ?? { stdout: '', stderr: String(error), exitCode: null, timeMs: null };
      const caseResult = {
        id: testCase.id,
        outcome: timedOut ? 'timelimit' : caseOutcome(r, outputLimitBytes),
        stdout: cutToBytes(r.stdout, outputLimitBytes),
        stderr: cutToBytes(r.stderr, STDERR_LIMIT_BYTES),
        exitCode: r.exitCode,
        timeMs: timedOut ? timeLimitMs : r.timeMs,
      };
      results.push(caseResult);
      onProgress?.({ done: results.length, total: cases.length, result: caseResult });
    }
    return { compile, cases: results };
  }

  return { prepare, run };
}
