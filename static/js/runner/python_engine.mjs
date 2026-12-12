// The Python engine for run.mjs (VC-183): Pyodide in one module Web Worker (python_worker.mjs).
//   const engine = createPythonEngine({ indexURL: '/runtime/pyodide/314.0.8/' });
//   createRunner({ python: engine })
// The worker runs all the cases of one question; python_case.mjs gives each case new globals and its own stdin.
// When the signal aborts (the time limit or 停止), the engine terminates the worker, because the only sure way to
// stop a Python loop is to stop the worker. It then starts a new worker and loads Pyodide again (about 3 s)
// before execute() settles, so that the load time is not in the time limit of the next case.
// createWorker is for tests; the default makes a module Worker.

const WORKER_URL = new URL('./python_worker.mjs', import.meta.url);

function abortError() {
  return new DOMException('The program was stopped.', 'AbortError');
}

export function createPythonEngine({ indexURL, createWorker = (url) => new Worker(url, { type: 'module' }) }) {
  let worker = null;
  let ready = null;      // the Promise of the load of the current worker
  let nextId = 1;
  const pending = new Map();   // id -> { resolve, reject }

  function failAll(error) {
    for (const { reject } of pending.values()) reject(error);
    pending.clear();
  }

  function stop() {
    if (worker) worker.terminate();
    worker = null;
    ready = null;
  }

  function request(message) {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
      worker.postMessage({ ...message, id });
    });
  }

  function start() {
    const own = createWorker(WORKER_URL);
    worker = own;
    own.onmessage = ({ data }) => {
      if (own !== worker) return;
      const waiter = pending.get(data.id);
      if (!waiter) return;
      pending.delete(data.id);
      if (data.error) waiter.reject(new Error(data.error));
      else waiter.resolve(data.result);
    };
    own.onerror = (event) => {
      if (own !== worker) return;
      event?.preventDefault?.();
      stop();
      failAll(new Error(event?.message || 'The Python worker stopped.'));
    };
    ready = request({ type: 'load', indexURL });
    ready.catch(() => { if (own === worker) stop(); });
    return ready;
  }

  function prepare() {
    return ready ?? start();
  }

  async function compile(source) {
    await prepare();
    return request({ type: 'compile', source });
  }

  async function execute({ source, input, signal, outputLimitBytes }) {
    if (signal?.aborted) throw abortError();
    await prepare();
    if (signal?.aborted) throw abortError();
    let onAbort;
    const aborted = new Promise((resolve, reject) => {
      onAbort = () => {
        stop();
        failAll(abortError());
        // Load the new worker now; a load error shows again at the next prepare().
        start().catch(() => {}).finally(() => reject(abortError()));
      };
      signal?.addEventListener('abort', onAbort, { once: true });
    });
    aborted.catch(() => {});
    try {
      return await request({ type: 'run', source, input, outputLimitBytes });
    } catch (error) {
      if (signal?.aborted) await aborted;
      throw error;
    } finally {
      signal?.removeEventListener('abort', onAbort);
    }
  }

  return { prepare, compile, execute };
}
