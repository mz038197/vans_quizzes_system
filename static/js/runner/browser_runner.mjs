// The one runner of a page (VC-183, VC-184), for the 程式題 editor and the take page. Browser only.
//   const { getRunner } = await import(runnerUrl);
//   const runner = getRunner({ pyodideIndexURL, unkernelURL, cImageURL });   // the same runner for each call on the page
//   runner.prepare('python'); runner.run({ language: 'python', source, cases, timeLimitMs, signal, onProgress });
// The template gives the URLs (program_code.pyodide_index_url(), unkernel_module_url(), c_image_url()).
// hasJspi() tells if the browser can run C (Chrome and Edge 137+); prepare('c') fails with NO_JSPI_MESSAGE without it.
import { createRunner } from './run.mjs';
import { createPythonEngine } from './python_engine.mjs';
import { createCEngine } from './c_engine.mjs';

export { generatedOutputs, outputChanged } from './generate.mjs';
export { hasJspi, NO_JSPI_MESSAGE } from './c_engine.mjs';

let runner = null;

export function getRunner({ pyodideIndexURL, unkernelURL, cImageURL }) {
  if (!runner) {
    runner = createRunner({
      python: createPythonEngine({ indexURL: pyodideIndexURL }),
      c: createCEngine({ moduleURL: unkernelURL, imageURL: cImageURL }),
    });
  }
  return runner;
}
