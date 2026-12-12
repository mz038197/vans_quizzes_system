// 程式題 (program_code) editor in the question dialog: the language, the starter code, the Reference Solution,
// the Case Time Limit and the Test Cases. Each Test Case has an input, an expected output and a 隱藏 mark;
// the input and the output can be pasted or read from a .in / .out file.
//   const editor = ProgramCodeEditor.create(container);
//   editor.load(question)  an existing question from the API (question.program_code); the language is then fixed.
//                          With program_code.outputs_stale (a copy to another language), it shows 「請重新產生輸出」.
//   editor.read()          {data} to save, or {error}
// The server makes the salt, the Test Case ids of new Test Cases and the digests; this editor sends only the id
// that a Test Case had when it was loaded.
(function () {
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
            testList, addButton,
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
            const test = { id: (saved && saved.id) || null, row, title, input: input.area, output: output.area, hidden };
            remove.addEventListener('click', () => {
                tests = tests.filter(t => t !== test);
                row.remove();
                renumber();
            });
            tests.push(test);
            testList.appendChild(row);
            renumber();
        }

        addButton.addEventListener('click', () => addTest(null));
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
