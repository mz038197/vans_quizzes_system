// The module Web Worker of the Python engine (python_engine.mjs). Messages:
//   { id, type: 'load', indexURL }                       -> { id, result: true }
//   { id, type: 'compile', source }                      -> { id, result: { ok } | { ok: false, stderr } }
//   { id, type: 'run', source, input, outputLimitBytes } -> { id, result: { stdout, stderr, exitCode, timeMs } }
// An error answer is { id, error }.
import { createPythonCases } from './python_case.mjs';

let cases = null;

async function load(indexURL) {
  const { loadPyodide } = await import(`${indexURL}pyodide.mjs`);
  // Standard library only: no packages, so no other download.
  cases = createPythonCases(await loadPyodide({ indexURL }));
  return true;
}

self.onmessage = async ({ data }) => {
  try {
    let result;
    if (data.type === 'load') result = await load(data.indexURL);
    else if (data.type === 'compile') result = cases.compile(data.source);
    else if (data.type === 'run') result = cases.runCase(data);
    else throw new Error(`unknown message: ${data.type}`);
    self.postMessage({ id: data.id, result });
  } catch (error) {
    self.postMessage({ id: data.id, error: String(error && error.message || error) });
  }
};
