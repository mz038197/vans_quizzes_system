// 程式題 (program_code) editor in the question dialog: the language, the starter code, the Reference Solution,
// the Case Time Limit and the Test Cases. Each Test Case has an input, an expected output and a 隱藏 mark;
// the input and the output can be pasted or read from a .in / .out file.
//   const editor = ProgramCodeEditor.create(container);
//   editor.load(question)  an existing question from the API (question.program_code); the language is then fixed.
//                          With program_code.outputs_stale (a copy to another language), it shows 「請重新產生輸出」.
//   editor.read()          {data} to save, or {error}
// The server makes the salt, the Test Case ids of new Test Cases and the digests; this editor sends only the id
// that a Test Case had when it was loaded.
// 「用參考解答產生輸出」 (VC-183, C: VC-184) runs the Reference Solution with the shared runner (static/js/runner/) and fills
// each expected output. It shows the time of each Test Case and a warning when a case uses more than half of the
// Case Time Limit; the save still works. An output that the teacher changed after that is marked. Times are not saved.
(function () {
    const script = document.currentScript;
    const RUNNER_URL = script && script.dataset.runnerUrl;
    const PYODIDE_INDEX_URL = script && script.dataset.pyodideIndexUrl;
    const UNKERNEL_URL = script && script.dataset.unkernelUrl;
    const C_IMAGE_URL = script && script.dataset.cImageUrl;

    const DEFAULT_TIME_LIMIT_MS = 5000;
    const MIN_TIME_LIMIT_MS = 1000;
    const MAX_TIME_LIMIT_MS = 30000;

    function el(tag, attrs, children) {
        const node = document.createElement(tag);
        Object.entries(attrs || {}).forEach(([key, value]) => {
            if (key === 'text') node.textContent = value;
            else if (key === 'className') node.className = value;
            else node.setAttribute(key, value);
        });
        (children || []).forEach(child => node.appendChild(child));
        return node;
    }

    // A textarea with a button that fills it from a text file.
    function textWithFile(label, accept, value) {
        const area = el('textarea', { rows: '4', className: 'mono pc-text', spellcheck: 'false' });
        area.value = value || '';
        const file = el('input', { type: 'file', accept, className: 'pc-file' });
        file.addEventListener('change', async () => {
            if (!file.files.length) return;
            area.value = await file.files[0].text();
            file.value = '';
        });
        const box = el('div', { className: 'pc-io' }, [
            el('div', { className: 'row-between row' }, [el('span', { className: 'small', text: label }), file]),
            area,
        ]);
        return { box, area };
    }

    function create(container) {
        container.innerHTML = '';
        const language = el('select', { id: 'pc-language' }, [
            el('option', { value: '', text: '請選擇語言' }),
            el('option', { value: 'c', text: 'C' }),
            el('option', { value: 'python', text: 'Python' }),
        ]);
        const languageHelp = el('p', { className: 'help', text: '存檔後不能改語言。' });
        // A copy to another language: the expected outputs came from the other language's Reference Solution.
        const staleNote = el('p', { className: 'help pc-stale', role: 'status',
                                    text: '請重新產生輸出：這一題是從另一種語言複製的。請寫參考解答，再檢查每一筆測資的預期輸出。' });
        staleNote.hidden = true;
        const timeLimit = el('input', { type: 'number', id: 'pc-time-limit', min: String(MIN_TIME_LIMIT_MS),
                                        max: String(MAX_TIME_LIMIT_MS), step: '1' });
        timeLimit.value = String(DEFAULT_TIME_LIMIT_MS);
        const starter = el('textarea', { id: 'pc-starter', rows: '5', className: 'mono', spellcheck: 'false' });
        const solution = el('textarea', { id: 'pc-solution', rows: '8', className: 'mono', spellcheck: 'false' });
        const testList = el('div', { className: 'pc-tests' });
        const addButton = el('button', { type: 'button', className: 'btn btn-secondary qe-mt1', text: '新增測資' });
        const generateButton = el('button', { type: 'button', className: 'btn btn-secondary qe-mt1',
                                              text: '用參考解答產生輸出' });
        const generateStatus = el('div', { className: 'small pc-gen-status', 'aria-live': 'polite' });

        const group = (label, field, help) => el('div', { className: 'form-group' },
            [el('label', { for: field.id || '', text: label }), field].concat(help ? [help] : []));

        container.appendChild(staleNote);
        container.appendChild(group('語言 *', language, languageHelp));
        container.appendChild(group('起始程式碼（可以空白）', starter));
        container.appendChild(group('參考解答 *', solution,
            el('p', { className: 'help', text: '學生看不到參考解答。' })));
        container.appendChild(group('Case Time Limit（ms）', timeLimit,
            el('p', { className: 'help', text: `每一筆測資的時間上限，${MIN_TIME_LIMIT_MS.toLocaleString()} 到 ${MAX_TIME_LIMIT_MS.toLocaleString()} ms。` })));
        container.appendChild(el('div', { className: 'form-group' }, [
            el('label', { text: '測資 *' }),
            el('p', { className: 'help', text: '至少一筆公開測資。輸入和預期輸出可以貼上，也可以選 .in 和 .out 檔案。' }),
            testList,
            el('div', { className: 'row' }, [addButton, generateButton]),
            generateStatus,
        ]));

        let tests = [];   // [{ id (or null), row, input, output, hidden }]

        function renumber() {
            tests.forEach((test, i) => { test.title.textContent = `第 ${i + 1} 筆`; });
        }

        function addTest(saved) {
            const input = textWithFile('輸入', '.in,.txt,text/plain', saved && saved.input);
            const output = textWithFile('預期輸出', '.out,.ans,.txt,text/plain', saved && saved.output);
            const hidden = el('input', { type: 'checkbox' });
            hidden.checked = !!(saved && saved.hidden);
            const title = el('strong');
            const remove = el('button', { type: 'button', className: 'btn btn-danger qe-btn-sm', text: '刪除' });
            const row = el('div', { className: 'pc-test panel' }, [
                el('div', { className: 'row-between row' }, [
                    title,
                    el('label', { className: 'qe-check' }, [hidden, document.createTextNode(' 隱藏')]),
                    remove,
                ]),
                el('div', { className: 'pc-io-pair' }, [input.box, output.box]),
            ]);
            const info = el('div', { className: 'small pc-gen-info' });
            row.appendChild(info);
            // reference: the output of the Reference Solution from the last 產生輸出, or null.
            const test = { id: (saved && saved.id) || null, row, title, input: input.area, output: output.area, hidden,
                           info, reference: null, generated: null };
            output.area.addEventListener('input', () => showInfo(test));
            input.area.addEventListener('input', () => {
                test.reference = null;
                test.generated = null;
                showInfo(test);
            });
            remove.addEventListener('click', () => {
                tests = tests.filter(t => t !== test);
                row.remove();
                renumber();
            });
            tests.push(test);
            testList.appendChild(row);
            renumber();
        }

        // The time, the slow warning, a failure of the Reference Solution, and the 已修改 mark of one Test Case.
        function showInfo(test) {
            test.info.innerHTML = '';
            const g = test.generated;
            if (g) {
                if (g.timeMs != null) {
                    test.info.appendChild(el('span', { className: g.slow ? 'pc-slow' : '',
                        text: `時間：${Math.round(g.timeMs).toLocaleString()} ms` + (g.slow ? '（超過 Case Time Limit 的一半）' : '') }));
                }
                if (g.problem) test.info.appendChild(el('span', { className: 'pc-problem', text: `參考解答：${g.problem}` }));
                if (g.stderr) test.info.appendChild(el('pre', { className: 'mono pc-stderr', text: g.stderr }));
            }
            if (outputChangedFn && outputChangedFn(test.reference, test.output.value)) {
                test.info.appendChild(el('span', { className: 'pc-changed', text: '預期輸出和參考解答的輸出不同' }));
            }
            test.row.classList.toggle('pc-test-changed', !!test.info.querySelector('.pc-changed'));
        }

        let outputChangedFn = null;
        let generating = false;

        async function generate() {
            if (generating) return;
            const limit = Number(timeLimit.value);
            if (!language.value) { generateStatus.textContent = '請先選擇語言'; return; }
            if (!solution.value.trim()) { generateStatus.textContent = '請先填寫參考解答'; return; }
            if (!tests.length) { generateStatus.textContent = '請先加入測資'; return; }
            if (!Number.isInteger(limit) || limit < MIN_TIME_LIMIT_MS || limit > MAX_TIME_LIMIT_MS) {
                generateStatus.textContent = 'Case Time Limit 不正確';
                return;
            }
            generating = true;
            generateButton.disabled = true;
            const rows = tests.slice();
            try {
                generateStatus.textContent = '正在準備執行環境…';
                const lib = await import(RUNNER_URL);
                outputChangedFn = lib.outputChanged;
                const runner = lib.getRunner({ pyodideIndexURL: PYODIDE_INDEX_URL, unkernelURL: UNKERNEL_URL, cImageURL: C_IMAGE_URL });
                await runner.prepare(language.value);
                generateStatus.textContent = `正在執行參考解答（0 / ${rows.length}）…`;
                const result = await runner.run({
                    language: language.value,
                    source: solution.value,
                    timeLimitMs: limit,
                    cases: rows.map((t, i) => ({ id: String(i), input: t.input.value })),
                    onProgress: ({ done, total }) => {
                        generateStatus.textContent = `正在執行參考解答（${done} / ${total}）…`;
                    },
                });
                const view = lib.generatedOutputs(result, limit);
                if (view.compileError != null) {
                    generateStatus.textContent = '';
                    generateStatus.appendChild(el('span', { className: 'pc-problem', text: '參考解答有編譯錯誤：' }));
                    generateStatus.appendChild(el('pre', { className: 'mono pc-stderr', text: view.compileError }));
                    return;
                }
                let failed = 0;
                view.cases.forEach((c, i) => {
                    const test = rows[i];
                    test.generated = c;
                    if (c.output != null) {
                        test.output.value = c.output;
                        test.reference = c.output;
                    } else {
                        test.reference = null;
                        failed += 1;
                    }
                    showInfo(test);
                });
                if (!failed) staleNote.hidden = true;
                const parts = [`已產生 ${view.cases.length - failed} 筆輸出。`];
                if (failed) parts.push(`${failed} 筆失敗，沒有改它的預期輸出。`);
                if (view.anySlow) parts.push('注意：有測資超過 Case Time Limit 的一半，學生的電腦可能比較慢。仍然可以儲存。');
                generateStatus.textContent = parts.join(' ');
            } catch (error) {
                generateStatus.textContent = `無法執行參考解答：${error && error.message || error}`;
            } finally {
                generating = false;
                generateButton.disabled = false;
            }
        }

        addButton.addEventListener('click', () => addTest(null));
        generateButton.addEventListener('click', generate);
        addTest(null);

        function load(question) {
            const saved = question.program_code || {};
            language.value = saved.language || '';
            language.disabled = !!saved.language;
            staleNote.hidden = !saved.outputs_stale;
            starter.value = saved.starter || '';
            solution.value = saved.reference_solution || '';
            timeLimit.value = String(saved.time_limit_ms || DEFAULT_TIME_LIMIT_MS);
            tests.forEach(t => t.row.remove());
            tests = [];
            (saved.tests || []).forEach(addTest);
            if (!tests.length) addTest(null);
        }

        function read() {
            const limit = Number(timeLimit.value);
            const data = {
                language: language.value,
                starter: starter.value,
                reference_solution: solution.value,
                time_limit_ms: limit,
                tests: tests.map(t => Object.assign(t.id ? { id: t.id } : {}, {
                    input: t.input.value, output: t.output.value, hidden: t.hidden.checked,
                })),
            };
            let error = null;
            if (!data.language) error = '請選擇語言：C 或 Python';
            else if (!data.reference_solution.trim()) error = '請填寫參考解答';
            else if (!Number.isInteger(limit) || limit < MIN_TIME_LIMIT_MS || limit > MAX_TIME_LIMIT_MS) {
                error = `Case Time Limit 要是 ${MIN_TIME_LIMIT_MS.toLocaleString()} 到 ${MAX_TIME_LIMIT_MS.toLocaleString()} 的整數（ms）`;
            } else if (!data.tests.length) error = '請加入至少一筆測資';
            else if (data.tests.every(t => t.hidden)) error = '至少要有一筆公開測資';
            return error ? { error } : { data };
        }

        return { load, read };
    }

    window.ProgramCodeEditor = { create };
})();
