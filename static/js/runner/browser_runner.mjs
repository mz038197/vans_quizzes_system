// The one runner of a page (VC-183), for the 程式題 editor and the take page. Browser only.
//   const { getRunner } = await import(runnerUrl);
//   const runner = getRunner({ pyodideIndexURL });   // the same runner for each call on the page
//   runner.prepare('python'); runner.run({ language: 'python', source, cases, timeLimitMs, signal, onProgress });
// VC-184 adds the C engine here.
import { createRunner } from './run.mjs';
import { createPythonEngine } from './python_engine.mjs';

export { generatedOutputs, outputChanged } from './generate.mjs';

let runner = null;

export function getRunner({ pyodideIndexURL }) {
  if (!runner) runner = createRunner({ python: createPythonEngine({ indexURL: pyodideIndexURL }) });
  return runner;
}
