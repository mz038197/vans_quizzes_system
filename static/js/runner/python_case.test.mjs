// VC-183: one Python case in a real Pyodide (the files in vendor/pyodide/). Node loads Pyodide once for this file.
import { test, before } from 'node:test';
import assert from 'node:assert/strict';

import { loadPyodide } from '../../../vendor/pyodide/314.0.8/pyodide.mjs';
import { createPythonCases } from './python_case.mjs';

let cases;
before(async () => {
  cases = createPythonCases(await loadPyodide());
});

const run = (source, input = '', outputLimitBytes = 1024 * 1024) => cases.runCase({ source, input, outputLimitBytes });

test('input() and print() use the case input and output', () => {
  const r = run('a, b = map(int, input().split())\nprint(a + b)\nprint(input())', '3 4\nhello\n');
  assert.equal(r.stdout, '7\nhello\n');
  assert.equal(r.stderr, '');
  assert.equal(r.exitCode, 0);
  assert.equal(typeof r.timeMs, 'number');
});

test('sys.stdin.read() gets a large input in full', () => {
  const lines = Array.from({ length: 100000 }, (_, i) => `${i} ${i + 1}`);
  const r = run('import sys\nprint(len(sys.stdin.read().split()))', lines.join('\n') + '\n');
  assert.equal(r.stdout, '200000\n');
});

test('an input() loop reads every line of a large input', () => {
  const lines = Array.from({ length: 20000 }, (_, i) => String(i));
  const r = run('n = 0\nwhile True:\n    try:\n        n += int(input())\n    except EOFError:\n        break\nprint(n)',
    lines.join('\n') + '\n');
  assert.equal(r.stdout, String((19999 * 20000) / 2) + '\n');
});

test('each case starts with new globals and its own input', () => {
  assert.equal(run('x = input()\nprint(x)', 'first\nnot read\n').stdout, 'first\n');
  const r = run("print('x' in globals(), input())", 'second\n');
  assert.equal(r.stdout, 'False second\n');
});

test('__name__ is __main__', () => {
  assert.equal(run("if __name__ == '__main__':\n    print('main')").stdout, 'main\n');
});

test('sys.exit(0), sys.exit() and exit() are not errors', () => {
  for (const source of ['import sys\nprint(1)\nsys.exit(0)\nprint(2)', 'import sys\nprint(1)\nsys.exit()', 'print(1)\nexit()']) {
    const r = run(source);
    assert.equal(r.exitCode, 0, source);
    assert.equal(r.stdout, '1\n', source);
  }
});

test('sys.exit with a value that is not 0 is an error', () => {
  assert.equal(run('import sys\nsys.exit(3)').exitCode, 3);
  const r = run("import sys\nsys.exit('bad input')");
  assert.equal(r.exitCode, 1);
  assert.match(r.stderr, /bad input/);
});

test('an uncaught exception is an error with a traceback of the student code only', () => {
  const r = run('print("before")\nx = 1 / 0');
  assert.equal(r.stdout, 'before\n');
  assert.notEqual(r.exitCode, 0);
  assert.match(r.stderr, /ZeroDivisionError/);
  assert.match(r.stderr, /line 2/);
  assert.doesNotMatch(r.stderr, /_vc_run|<exec>/);
});

test('reading past the end of the input is an EOFError', () => {
  const r = run('input()\ninput()', 'one\n');
  assert.notEqual(r.exitCode, 0);
  assert.match(r.stderr, /EOFError/);
});

test('output over the limit keeps only a little more than the limit, and the next case starts clean', () => {
  const r = run('for i in range(1000):\n    print("x" * 1000)', '', 10000);
  const size = new TextEncoder().encode(r.stdout).length;
  assert.ok(size > 10000 && size < 20000, String(size));
  assert.equal(r.exitCode, 0);
  assert.equal(run('print("next")').stdout, 'next\n');
});

test('compile() finds a syntax error and does not run the program', () => {
  const bad = cases.compile('print("a"\n');
  assert.equal(bad.ok, false);
  assert.match(bad.stderr, /SyntaxError/);
  assert.deepEqual(cases.compile('print(input())'), { ok: true });
});
