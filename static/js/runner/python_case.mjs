// Run one Python case in a loaded Pyodide (VC-183). No DOM and no Worker: python_worker.mjs calls it in the
// browser, and python_case.test.mjs calls it in Node.
//   const cases = createPythonCases(pyodide);
//   cases.compile(source)  -> { ok: true } | { ok: false, stderr }
//   cases.runCase({ source, input, outputLimitBytes }) -> { stdout, stderr, exitCode, timeMs }
// Each case has new globals (__name__ == '__main__') and its own stdin. sys.exit(0), sys.exit() and exit() give
// exitCode 0; another sys.exit value or an uncaught exception gives a non-zero exitCode and a message in stderr.
// timeMs counts only the student program.

const STDERR_KEEP_BYTES = 64 * 1024;

const WRAPPER = `
import sys, traceback

def _vc_compile(source):
    try:
        compile(source, '<main>', 'exec')
        return None
    except SyntaxError as error:
        return ''.join(traceback.format_exception_only(type(error), error))

def _vc_run(source, scope):
    # A new sys.stdin: the old one can keep a part of the last case input in its buffer.
    sys.stdin = open(0, 'r', encoding='utf-8', closefd=False)
    sys.stdout = sys.__stdout__
    sys.stderr = sys.__stderr__
    code = 0
    try:
        exec(compile(source, '<main>', 'exec'), scope)
    except SystemExit as error:
        value = error.code
        if value is None or value is False or value == 0:
            code = 0
        elif isinstance(value, int):
            code = value
        else:
            print(value, file=sys.stderr)
            code = 1
    except BaseException as error:
        # Skip the frame of _vc_run, so the student sees only the frames of the program.
        traceback.print_exception(type(error), error, error.__traceback__.tb_next)
        code = 1
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except BaseException:
            pass
    return code
`;

class ByteSink {
  constructor(limit) {
    this.limit = limit;
    this.chunks = [];
    this.size = 0;
  }

  // Keep at most limit + 1 bytes: one byte more than the limit is enough to show that the limit is passed.
  write(buf) {
    const room = this.limit + 1 - this.size;
    if (room > 0) {
      const part = buf.slice(0, Math.min(room, buf.length));
      this.chunks.push(part);
      this.size += part.length;
    }
    return buf.length;
  }

  text() {
    const all = new Uint8Array(this.size);
    let offset = 0;
    for (const chunk of this.chunks) {
      all.set(chunk, offset);
      offset += chunk.length;
    }
    return new TextDecoder().decode(all);
  }
}

export function createPythonCases(pyodide) {
  const scope = pyodide.globals.get('dict')();
  pyodide.runPython(WRAPPER, { globals: scope });
  const compileFn = scope.get('_vc_compile');
  const runFn = scope.get('_vc_run');

  function compile(source) {
    const stderr = compileFn(source);
    return stderr == null ? { ok: true } : { ok: false, stderr };
  }

  function runCase({ source, input, outputLimitBytes }) {
    const bytes = new TextEncoder().encode(input ?? '');
    let offset = 0;
    pyodide.setStdin({
      read(buf) {
        const n = Math.min(buf.length, bytes.length - offset);
        buf.set(bytes.subarray(offset, offset + n));
        offset += n;
        return n;   // 0 is the end of the input
      },
    });
    const stdout = new ByteSink(outputLimitBytes);
    const stderr = new ByteSink(STDERR_KEEP_BYTES);
    // Output over the limit is dropped, and the program goes on: run() gives 'output-limit', or 'timelimit' when
    // the program does not stop. Do not throw here: Python then keeps the data in its buffer for the next case.
    pyodide.setStdout({ write: (buf) => stdout.write(buf) });
    pyodide.setStderr({ write: (buf) => stderr.write(buf) });

    const globals = pyodide.toPy({ __name__: '__main__' });
    const start = performance.now();
    let exitCode;
    try {
      exitCode = runFn(source, globals);
    } finally {
      globals.destroy();
    }
    const timeMs = performance.now() - start;
    return { stdout: stdout.text(), stderr: stderr.text(), exitCode, timeMs };
  }

  return { compile, runCase };
}
