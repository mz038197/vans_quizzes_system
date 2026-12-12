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

  async function run({ language, source, cases, outputLimitBytes = OUTPUT_LIMIT_BYTES }) {
    const engine = engineFor(language);
    await prepare(language);
    const compile = await engine.compile(source);
    if (!compile.ok) {
      return { compile: { ok: false, stderr: cutToBytes(compile.stderr ?? '', STDERR_LIMIT_BYTES) }, cases: [] };
    }
    const results = [];
    for (const testCase of cases) {
      const r = await engine.execute({ source, input: testCase.input, outputLimitBytes });
      results.push({
        id: testCase.id,
        outcome: caseOutcome(r, outputLimitBytes),
        stdout: cutToBytes(r.stdout, outputLimitBytes),
        stderr: cutToBytes(r.stderr, STDERR_LIMIT_BYTES),
        exitCode: r.exitCode,
        timeMs: r.timeMs,
      });
    }
    return { compile, cases: results };
  }

  return { prepare, run };
}
