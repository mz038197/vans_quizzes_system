import { loadPyodide } from "/py/pyodide.mjs";
import { loadProblems, benchPyodide } from "/bench-core.mjs";
self.onmessage = async () => {
  const problems = await loadProblems(async (f) => (await fetch("/mock/" + f)).text());
  const res = await benchPyodide(loadPyodide, { indexURL: "/py/" }, problems, { log: (o) => self.postMessage({ log: o }) });
  self.postMessage({ done: res });
};
