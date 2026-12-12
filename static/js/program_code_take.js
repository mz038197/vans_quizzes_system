// 程式題 (program_code) on the take page (VC-185, VC-186): the CodeMirror 6 editor, 「執行」, 「自訂輸入」 and
// 「送出評分」 (a Judging).
//   ProgramCodeTake.mount(root)     root is the .pc-take element of one question. It is safe to call again.
//   ProgramCodeTake.source(id)      the code in the editor of question id, or null before its first show.
//   ProgramCodeTake.answer(id)      the hand-in answer { language, judged, draft_source } of question id (judged is
//                                   the last finished Judging or null), or null before its first show.
//   ProgramCodeTake.isJudging(id)   true while a Judging of question id runs.
//   ProgramCodeTake.state(id)       'judging', 'modified', 'judged', 'unjudged' or 'empty' (take_state.mjs).
//   ProgramCodeTake.handInCheck([{ number, id }]) -> { block, notes } for the hand-in confirm box.
//   ProgramCodeTake.ready()         resolves when the stored entries are read (it never rejects).
//   ProgramCodeTake.onChange(fn)    fn(id) runs when the state of a question changes (for the question pad).
//   ProgramCodeTake.clearStored()   after a hand-in: removes the program_ keys and stops all later writes.
// root carries data-program-code (language, starter, time_limit_ms, salt) and data-tests-url (the Test Case API).
// The script tag carries data-codemirror-url, data-case-rows-url, data-judging-url, data-runner-url,
// data-pyodide-index-url, data-unkernel-url, data-c-image-url, data-no-jspi-message, data-take-state-url,
// data-take-key and data-source-limit-bytes.
//
// Code over data-source-limit-bytes (program_code.SOURCE_LIMIT_BYTES, bytes of UTF-8) shows a warning under the
// editor, and 「送出評分」 refuses it. The hand-in confirm box names the question. The hand-in sends the code in
// the editor cut to the limit, so that a Time-up Hand-in is never refused; the last Judging does not change.
//
// A C question needs JSPI (VC-189). Without it, the editor still works, but 「執行」, 「送出評分」 and 「自訂輸入」
// are off, the text of data-no-jspi-message shows above the buttons and the C runtime is not downloaded. The
// question then has no Judging, so it gets 0 points at hand-in. Its code is still saved in localStorage, and the
// question pad shows it as 未作答 or 未評分.
//
// localStorage (VC-187): one key program_<takeKey>_<question id> for each question, with the value
// { language, draft_source, judged, saved_at, judged_at }. The code is saved 1 s after the last key press, and the
// Judging when it is finished. The result of 「執行」 is not saved. A question that was not shown yet after a
// reload still hands in its stored Judging and shows its state in the question pad. Every storage call is in
// try/catch (take_state.mjs), so the page works in private mode.
//
// A Judging runs all Test Cases and cannot be stopped. During it the editor is read-only and the buttons are off.
// It keeps going when the student goes to another question (the card is only hidden).
//
// The editor works at once. The first show of a question also starts the runtime of its language (prepare()) and
// gets its Test Cases; the runner of the page downloads a runtime only once. A press of 「執行」 before the runtime
// is ready shows 「等待執行環境…」 and starts by itself when it is ready.
// On a narrow screen (the 760px breakpoint of quiz.css) the question shows only 「請用電腦作答」 and loads nothing.
(function () {
    const script = document.currentScript;
    const CODEMIRROR_URL = script.dataset.codemirrorUrl;
    const CASE_ROWS_URL = script.dataset.caseRowsUrl;
    const JUDGING_URL = script.dataset.judgingUrl;
    const RUNNER_URL = script.dataset.runnerUrl;
    const PYODIDE_INDEX_URL = script.dataset.pyodideIndexUrl;
    const UNKERNEL_URL = script.dataset.unkernelUrl;
    const C_IMAGE_URL = script.dataset.cImageUrl;
    const NO_JSPI_MESSAGE = script.dataset.noJspiMessage;
    const TAKE_STATE_URL = script.dataset.takeStateUrl;
    const TAKE_KEY = script.dataset.takeKey;
    const SOURCE_LIMIT_BYTES = Number(script.dataset.sourceLimitBytes) || 64 * 1024;
    const SOURCE_LIMIT_TEXT = `${Math.floor(SOURCE_LIMIT_BYTES / 1024)} KiB`;
    const DRAFT_SAVE_MS = 1000;
    const PHONE = window.matchMedia('(max-width: 760px)');

    const LANGUAGE_NAMES = { python: 'Python', c: 'C' };

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function button(className, text) {
        const node = el('button', className, text);
        node.type = 'button';
        return node;
    }

    // ---- Shared by all questions of the page ----

    let libs = null;
    function loadLibs() {
        if (!libs) {
            libs = Promise.all([import(RUNNER_URL), import(CASE_ROWS_URL), import(JUDGING_URL)])
                .then(([runnerLib, rowsLib, judgingLib]) => ({
                    runner: runnerLib.getRunner({
                        pyodideIndexURL: PYODIDE_INDEX_URL, unkernelURL: UNKERNEL_URL, cImageURL: C_IMAGE_URL,
                    }),
                    rows: rowsLib,
                    judging: judgingLib,
                }));
            libs.catch(() => { libs = null; });
        }
        return libs;
    }

    let codeMirror = null;
    function loadCodeMirror() {
        if (!codeMirror) {
            codeMirror = import(CODEMIRROR_URL);
            codeMirror.catch(() => { codeMirror = null; });
        }
        return codeMirror;
    }

    // The runtime of each language: 'loading', 'ready' or 'failed'. Every question of that language listens.
    const runtimes = {};
    function runtimeOf(language) {
        if (!runtimes[language]) runtimes[language] = { state: null, promise: null, listeners: new Set() };
        return runtimes[language];
    }

    function setRuntimeState(runtime, state) {
        runtime.state = state;
        runtime.listeners.forEach(fn => fn(state));
    }

    function prepareRuntime(language) {
        const runtime = runtimeOf(language);
        if (runtime.state === 'loading' || runtime.state === 'ready') return runtime.promise;
        setRuntimeState(runtime, 'loading');
        runtime.promise = loadLibs()
            .then(({ runner }) => runner.prepare(language))
            .then(() => setRuntimeState(runtime, 'ready'), (error) => {
                setRuntimeState(runtime, 'failed');
                throw error;
            });
        runtime.promise.catch(() => {});
        return runtime.promise;
    }

    // The page has one runner; one program runs at a time (the Python engine has one worker).
    let queue = Promise.resolve();
    function exclusive(task) {
        const result = queue.then(task, task);
        queue = result.catch(() => {});
        return result;
    }

    // The same check as hasJspi() in runner/c_engine.mjs. It is here so that the buttons are off at once.
    function hasJspi() {
        const wasm = window.WebAssembly;
        return !!wasm && typeof wasm.Suspending === 'function' && typeof wasm.promising === 'function';
    }

    // ---- localStorage (take_state.mjs) ----

    function browserStorage() {
        try {
            return window.localStorage;
        } catch (error) {
            return null;   // the browser does not let the page use localStorage
        }
    }

    let stateLib = null;
    let closed = false;          // true after the hand-in: nothing is written again
    const stored = new Map();    // question id -> the entry read at page load, or null
    const roots = () => Array.from(document.querySelectorAll('[data-program-code][data-question-id]'));
    const readyPromise = import(TAKE_STATE_URL).then((lib) => {
        stateLib = lib;
        roots().forEach((root) => {
            const data = JSON.parse(root.dataset.programCode);
            const id = root.dataset.questionId;
            stored.set(id, lib.readEntry(browserStorage(), lib.storageKey(TAKE_KEY, id), data.language));
        });
        emit(null);
    }).catch(() => { /* no storage: the page works without it */ });

    function ready() {
        return readyPromise;
    }

    function isOverSize(text) {
        return Boolean(stateLib) && stateLib.isOverSize(text, SOURCE_LIMIT_BYTES);
    }

    // The code that the hand-in sends: at most SOURCE_LIMIT_BYTES (the server cuts it too).
    function handInSource(text) {
        return stateLib ? stateLib.cutSource(text, SOURCE_LIMIT_BYTES) : text;
    }

    function save(questionId, entry) {
        if (closed || !stateLib) return;
        stateLib.writeEntry(browserStorage(), stateLib.storageKey(TAKE_KEY, questionId), entry);
    }

    function clearStored() {
        closed = true;
        widgets.forEach((widget) => widget.close());
        if (stateLib) stateLib.removeEntries(browserStorage(), TAKE_KEY, roots().map((root) => root.dataset.questionId));
    }

    const listeners = new Set();
    function onChange(fn) {
        listeners.add(fn);
    }
    function emit(questionId) {
        listeners.forEach((fn) => {
            try { fn(questionId); } catch (error) { /* one listener does not stop the others */ }
        });
    }

    // ---- One question ----

    const widgets = new Map();   // question id -> widget
    const mounting = new Set();

    function mount(root) {
        const questionId = root.dataset.questionId;
        if (widgets.has(questionId) || mounting.has(questionId)) return;
        if (PHONE.matches) return;   // 請用電腦作答: no editor and no runtime
        mounting.add(questionId);
        // The stored code goes into the editor, so the widget waits for the stored entries (a few ms).
        ready().then(() => {
            widgets.set(questionId, createWidget(root, stored.get(questionId) || null));
            mounting.delete(questionId);
            emit(questionId);
        });
    }

    // The state of a question that has a widget, or else of its stored entry.
    function state(questionId) {
        const id = String(questionId);
        const widget = widgets.get(id);
        if (widget) return widget.state();
        const entry = stored.get(id);
        if (!entry || !stateLib) return 'empty';
        return stateLib.questionState({ source: entry.draft_source, judged: entry.judged, judging: false });
    }

    function handInCheck(questions) {
        if (!stateLib) return { block: null, notes: [] };
        return stateLib.handInCheck(questions.map((q) => ({
            number: q.number, state: state(q.id), overSize: isOverSize(currentCode(q.id)),
        })), { sourceLimitBytes: SOURCE_LIMIT_BYTES });
    }

    // The code of a question: the editor, or else the stored entry ('' before its first show).
    function currentCode(questionId) {
        const id = String(questionId);
        const widget = widgets.get(id);
        if (widget) return widget.source();
        const entry = stored.get(id);
        return entry ? entry.draft_source : '';
    }

    function source(questionId) {
        const widget = widgets.get(String(questionId));
        return widget ? widget.source() : null;
    }

    // A question that was not shown after a reload hands in its stored entry.
    function answer(questionId) {
        const id = String(questionId);
        const widget = widgets.get(id);
        if (widget) return widget.answer();
        const entry = stored.get(id);
        return entry ? { language: entry.language, judged: entry.judged, draft_source: handInSource(entry.draft_source) } : null;
    }

    function isJudging(questionId) {
        const widget = widgets.get(String(questionId));
        return widget ? widget.isJudging() : false;
    }

    function createWidget(root, entry) {
        const data = JSON.parse(root.dataset.programCode);
        const questionId = root.dataset.questionId;
        const language = data.language;
        const timeLimitMs = data.time_limit_ms;
        const runtime = runtimeOf(language);
        const cannotRun = language === 'c' && !hasJspi();   // no runtime, no Test Cases, buttons off
        let controller = null;   // the AbortController of the run of this question
        let waiting = null;      // a token while a press waits for the runtime (「等待執行環境…」)
        let judging = false;     // true while a Judging runs (it cannot be stopped)
        let lastJudging = null;  // the last finished Judging: { judged, passed, total, at }
        let saveTimer = null;
        let lastState = null;
        if (entry && entry.judged) {
            // passed and total come when the Test Cases come (restoreJudging below).
            lastJudging = { judged: entry.judged, passed: null, total: null, at: new Date(entry.judged_at || entry.saved_at || Date.now()) };
        }

        // -- DOM --
        const work = el('div', 'pc-work');
        const bar = el('div', 'pc-bar');
        bar.appendChild(el('span', 'badge', LANGUAGE_NAMES[language] || language));
        const status = el('div', 'pc-runtime');
        status.setAttribute('role', 'status');
        const statusText = el('span', 'pc-runtime-text');
        const progress = el('progress', 'pc-runtime-bar');
        progress.setAttribute('aria-label', '執行環境下載進度');
        const retry = button('btn', '重試');
        status.append(statusText, progress, retry);
        bar.appendChild(status);

        const editorBox = el('div', 'pc-editor');
        // A plain text area until CodeMirror loads, so that the student can type at once.
        const fallback = el('textarea', 'inp mono pc-fallback');
        fallback.value = entry ? entry.draft_source : (data.starter || '');
        fallback.spellcheck = false;
        fallback.setAttribute('aria-label', '程式碼');
        fallback.addEventListener('input', codeChanged);
        editorBox.appendChild(fallback);
        let editor = null;
        const sizeWarning = el('p', 'note note-warn pc-size-warn',
            `程式碼超過 ${SOURCE_LIMIT_TEXT}，不能送出評分。交卷時只保存前 ${SOURCE_LIMIT_TEXT} 的程式碼。請縮短程式碼。`);
        sizeWarning.setAttribute('role', 'alert');
        sizeWarning.hidden = true;

        const actions = el('div', 'pc-actions');
        const runButton = button('btn btn-primary', '執行');
        const judgeButton = button('btn', '送出評分');
        const stopButton = button('btn', '停止');
        stopButton.hidden = true;
        const runStatus = el('span', 'pc-run-status muted small');
        runStatus.setAttribute('aria-live', 'polite');
        actions.append(runButton, judgeButton, stopButton, runStatus);

        // The result of the last Judging, in its own block (not mixed with the result of 「執行」).
        const judgingBox = el('section', 'pc-judging');
        judgingBox.hidden = true;
        const judgingHead = el('h4', 'pc-judging-h');
        const judgingBody = el('div', 'pc-judging-body');
        judgingBox.append(judgingHead, judgingBody);

        const results = el('div', 'pc-results');

        const custom = el('details', 'pc-custom');
        custom.appendChild(el('summary', '', '自訂輸入'));
        const customInput = el('textarea', 'inp mono pc-custom-input');
        customInput.rows = 4;
        customInput.spellcheck = false;
        customInput.setAttribute('aria-label', '自訂輸入（stdin）');
        const customButton = button('btn', '用自訂輸入執行');
        const customOut = el('div', 'pc-custom-out');
        custom.append(customInput, customButton, customOut);

        if (cannotRun) {
            runButton.disabled = judgeButton.disabled = customButton.disabled = true;
            const warning = el('p', 'note note-warn pc-no-jspi', NO_JSPI_MESSAGE);
            warning.setAttribute('role', 'alert');
            work.append(bar, editorBox, sizeWarning, warning, actions, custom);
        } else {
            work.append(bar, editorBox, sizeWarning, actions, judgingBox, results, custom);
        }
        root.appendChild(work);

        function currentSource() {
            return editor ? editor.getValue() : fallback.value;
        }

        // -- localStorage and the question pad --
        function currentState() {
            return stateLib
                ? stateLib.questionState({ source: currentSource(), judged: lastJudging && lastJudging.judged, judging })
                : (lastJudging ? 'judged' : 'empty');
        }

        function stateChanged() {
            const now = currentState();
            if (now === lastState) return;
            lastState = now;
            emit(questionId);
        }

        function saveNow() {
            clearTimeout(saveTimer);
            saveTimer = null;
            save(questionId, {
                language,
                draft_source: currentSource(),
                judged: lastJudging ? lastJudging.judged : null,
                saved_at: Date.now(),
                judged_at: lastJudging ? lastJudging.at.getTime() : null,
            });
        }

        function showSizeWarning() {
            sizeWarning.hidden = !isOverSize(currentSource());
        }

        function codeChanged() {
            showSizeWarning();
            showJudgingTitle();
            stateChanged();
            clearTimeout(saveTimer);
            saveTimer = setTimeout(saveNow, DRAFT_SAVE_MS);
        }
        lastState = currentState();
        showSizeWarning();

        loadCodeMirror().then(({ createCodeEditor }) => {
            const text = fallback.value;
            const hadFocus = document.activeElement === fallback;
            fallback.remove();
            editor = createCodeEditor(editorBox, { language, doc: text, onChange: codeChanged });
            if (judging) editor.setReadOnly(true);
            if (hadFocus) editor.focus();
        }).catch(() => { /* the text area stays */ });

        // -- Runtime status --
        function showRuntime(state) {
            status.dataset.state = state || '';
            progress.hidden = state !== 'loading';
            retry.hidden = state !== 'failed';
            if (state === 'loading') statusText.textContent = '正在下載執行環境…';
            else if (state === 'ready') statusText.textContent = '執行環境已就緒';
            else if (state === 'failed') statusText.textContent = '執行環境下載失敗';
            else statusText.textContent = '';
            if (state === 'failed' && waiting) {
                waiting = null;
                setRunning(false);
                runStatus.textContent = '';
            }
            if (state === 'failed' && judging) runStatus.textContent = '執行環境下載失敗，請按「重試」再送出評分';
        }
        runtime.listeners.add(showRuntime);
        retry.addEventListener('click', () => {
            prepareRuntime(language);
            testsPromise = testsPromise || fetchTests();
        });

        // -- Test Cases (the Test Case API) --
        function fetchTests() {
            const promise = fetch(root.dataset.testsUrl, { cache: 'no-store' }).then(async (response) => {
                const body = await response.json().catch(() => ({}));
                if (!response.ok) throw new Error(body.error || '無法取得測資');
                return body.tests;
            });
            promise.catch(() => { if (testsPromise === promise) testsPromise = null; });
            return promise;
        }
        let testsPromise = null;
        if (!cannotRun) {
            testsPromise = fetchTests();
            testsPromise.catch(() => {});
            prepareRuntime(language);
            showRuntime(runtime.state);
        } else {
            showRuntime(null);
        }

        // -- 執行, 停止 and 自訂輸入 --

        function setRunning(on) {
            runButton.disabled = on;
            judgeButton.disabled = on;
            customButton.disabled = on;
            stopButton.hidden = !on;
        }

        // A Judging: no 停止, the editor is read-only and every button is off.
        function setJudging(on) {
            judging = on;
            runButton.disabled = on;
            judgeButton.disabled = on;
            customButton.disabled = on;
            stopButton.hidden = true;
            if (editor) editor.setReadOnly(on);
            fallback.readOnly = on;
            root.classList.toggle('pc-is-judging', on);
            stateChanged();
        }

        async function start(kind) {
            if (controller || waiting || cannotRun) return;
            setRunning(true);
            if (runtime.state !== 'ready') {
                const token = {};
                waiting = token;
                runStatus.textContent = '等待執行環境…';
                try {
                    await prepareRuntime(language);
                } catch (error) {
                    return;   // showRuntime('failed') ends the wait
                }
                if (waiting !== token) return;   // 停止 during the wait
                waiting = null;
            }
            controller = new AbortController();
            const signal = controller.signal;
            try {
                if (kind === 'run') await runPublic(signal);
                else await runCustom(signal);
            } catch (error) {
                runStatus.textContent = `無法執行：${error && error.message || error}`;
            } finally {
                controller = null;
                setRunning(false);
            }
        }

        async function runPublic(signal) {
            runStatus.textContent = '正在取得測資…';
            const tests = await (testsPromise = testsPromise || fetchTests());
            const { runner, rows } = await loadLibs();
            const cases = rows.publicCases(tests);
            const code = currentSource();
            runStatus.textContent = signal.aborted ? '' : '等待另一個程式執行完…';
            const result = await exclusive(() => {
                runStatus.textContent = `正在執行（0 / ${cases.length} 筆）…`;
                return runner.run({
                    language, source: code, cases, timeLimitMs, signal,
                    onProgress: ({ done, total }) => { runStatus.textContent = `正在執行（${done} / ${total} 筆）…`; },
                });
            });
            runStatus.textContent = signal.aborted ? '已停止' : '';
            showRows(rows.runRows(result, tests, timeLimitMs));
        }

        async function runCustom(signal) {
            const { runner } = await loadLibs();
            const code = currentSource();
            customOut.textContent = '';
            runStatus.textContent = '等待另一個程式執行完…';
            const result = await exclusive(() => {
                runStatus.textContent = '正在用自訂輸入執行…';
                return runner.run({
                    language, source: code, cases: [{ id: 'custom', input: customInput.value }], timeLimitMs, signal,
                });
            });
            runStatus.textContent = '';
            showCustom(result);
        }

        // 「送出評分」: all Test Cases. Public ones are compared by judge(), hidden ones by their digest.
        async function startJudging() {
            if (controller || waiting || judging || cannotRun) return;
            if (isOverSize(currentSource())) {
                runStatus.textContent = `程式碼超過 ${SOURCE_LIMIT_TEXT}，不能送出評分`;
                return;
            }
            setJudging(true);
            runStatus.textContent = '';
            try {
                if (runtime.state !== 'ready') {
                    runStatus.textContent = '等待執行環境…';
                    await prepareRuntime(language);
                }
                runStatus.textContent = '正在取得測資…';
                const tests = await (testsPromise = testsPromise || fetchTests());
                const { runner, judging: lib } = await loadLibs();
                judgingTitle = lib.judgingTitle;
                const code = currentSource();
                const cases = lib.allCases(tests);
                runStatus.textContent = '等待另一個程式執行完…';
                const result = await exclusive(() => {
                    runStatus.textContent = `正在評分：第 0 / ${cases.length} 筆`;
                    return runner.run({
                        language, source: code, cases, timeLimitMs,
                        onProgress: ({ done, total }) => { runStatus.textContent = `正在評分：第 ${done} / ${total} 筆`; },
                    });
                });
                const view = await lib.judgingResult(result, tests, { salt: data.salt, source: code, timeLimitMs });
                // Each Judging replaces the one before.
                lastJudging = { judged: view.judged, passed: view.passed, total: view.total, at: new Date() };
                saveNow();
                runStatus.textContent = '';
                showJudging(view);
            } catch (error) {
                if (runtime.state !== 'failed') runStatus.textContent = `無法評分：${error && error.message || error}`;
            } finally {
                setJudging(false);
            }
        }

        function showJudgingTitle() {
            if (!lastJudging || lastJudging.passed == null || !judgingTitle) return;
            judgingHead.textContent = judgingTitle({
                passed: lastJudging.passed, total: lastJudging.total, at: lastJudging.at,
                modified: currentSource() !== lastJudging.judged.source,
            });
            judgingBox.classList.toggle('pc-judging-stale', currentSource() !== lastJudging.judged.source);
        }

        function showJudging(view) {
            judgingBox.hidden = false;
            showJudgingTitle();
            judgingBody.textContent = '';
            if (view.compileError != null) {
                judgingBody.appendChild(el('p', 'pc-problem', '編譯錯誤'));
                judgingBody.appendChild(el('pre', 'mono pc-stderr', view.compileError));
                return;
            }
            const list = el('div', 'pc-cases');
            view.rows.forEach((row) => list.appendChild(caseRow(row)));
            judgingBody.appendChild(list);
        }

        judgeButton.addEventListener('click', startJudging);

        // After a reload: show the stored Judging again when the Test Cases come. stdout is not stored, so the
        // rows have no detail.
        let judgingTitle = null;
        loadLibs().then(({ judging: lib }) => { judgingTitle = lib.judgingTitle; showJudgingTitle(); }).catch(() => {});
        if (lastJudging && stateLib && testsPromise) {   // no testsPromise for a C question without JSPI
            const restoring = lastJudging;
            testsPromise.then(async (tests) => {
                const view = await stateLib.restoredJudging(restoring.judged, tests, { salt: data.salt, timeLimitMs });
                if (lastJudging !== restoring) return;   // a new Judging was faster
                await loadLibs().then(({ judging: lib }) => { judgingTitle = lib.judgingTitle; });
                restoring.passed = view.passed;
                restoring.total = view.total;
                showJudging(view);
            }).catch(() => { /* 重試 gets the Test Cases; the stored Judging still counts */ });
        }

        stopButton.addEventListener('click', () => {
            if (waiting) {
                waiting = null;
                setRunning(false);
                runStatus.textContent = '';
            }
            if (controller) controller.abort();
        });
        runButton.addEventListener('click', () => start('run'));
        customButton.addEventListener('click', () => start('custom'));

        // -- Results --
        function ioBlock(title, text) {
            const box = el('div', 'pc-io');
            box.appendChild(el('div', 'pc-io-h', title));
            box.appendChild(el('pre', 'mono pc-io-text', text));
            return box;
        }

        function showRows(view) {
            results.textContent = '';
            if (view.compileError != null) {
                results.appendChild(el('p', 'pc-problem', '編譯錯誤'));
                results.appendChild(el('pre', 'mono pc-stderr', view.compileError));
                return;
            }
            const list = el('div', 'pc-cases');
            view.rows.forEach((row) => list.appendChild(caseRow(row)));
            results.appendChild(list);
        }

        // One Test Case row: 編號, 公開 / 隱藏, the Verdict in Chinese and the time. A failed row opens to show
        // the input, the expected output and the student output side by side, then the first different token,
        // then stderr (closed). The result page (VC-188) uses the same classes.
        function caseRow(row) {
            const head = el('span', 'pc-case-h');
            head.append(
                el('span', 'pc-case-no', `#${row.number}`),
                el('span', 'pc-case-kind', row.hidden ? '隱藏' : '公開'),
                el('span', `pc-verdict pc-v-${row.verdict}`, row.label),
                el('span', 'pc-case-time', row.time),
            );
            if (!row.detail) {
                const line = el('div', 'pc-case');
                line.appendChild(head);
                return line;
            }
            const box = el('details', 'pc-case');
            const summary = el('summary');
            summary.appendChild(head);
            box.appendChild(summary);
            const sides = el('div', 'pc-case-io');
            sides.append(ioBlock('輸入', row.detail.input), ioBlock('預期輸出', row.detail.expected),
                ioBlock('你的輸出', row.detail.actual));
            box.appendChild(sides);
            if (row.detail.message) box.appendChild(el('p', 'pc-diff', row.detail.message));
            if (row.detail.stderr) {
                const err = el('details', 'pc-case-stderr');
                err.appendChild(el('summary', '', 'stderr'));
                err.appendChild(el('pre', 'mono pc-stderr', row.detail.stderr));
                box.appendChild(err);
            }
            if (row.verdict === 'wrong-answer') box.open = true;
            return box;
        }

        // 自訂輸入 shows stdout and stderr only, with no Verdict.
        function showCustom(result) {
            customOut.textContent = '';
            if (!result.compile.ok) {
                customOut.appendChild(ioBlock('stderr', result.compile.stderr));
                return;
            }
            const c = result.cases[0];
            if (c.outcome === 'aborted') {
                customOut.appendChild(el('p', 'muted small', '已停止'));
                return;
            }
            if (c.outcome === 'timelimit') customOut.appendChild(el('p', 'muted small', `程式超過 ${timeLimitMs} ms，已停止。`));
            const sides = el('div', 'pc-custom-io');
            sides.append(ioBlock('stdout', c.stdout), ioBlock('stderr', c.stderr));
            customOut.appendChild(sides);
        }

        return {
            source: currentSource,
            isJudging: () => judging,
            state: currentState,
            close: () => { clearTimeout(saveTimer); saveTimer = null; },
            answer: () => ({
                language,
                judged: lastJudging ? lastJudging.judged : null,
                draft_source: handInSource(currentSource()),
            }),
        };
    }

    window.ProgramCodeTake = { mount, source, answer, isJudging, state, handInCheck, ready, onChange, clearStored };
})();
