// 下拉選單填空題 editor (question dialog): paste the program, select text in it to make a Slot, add wrong options.
//   const editor = FillEditor.create(container);
//   editor.load(question)  an existing question from the API (question.dropdown_fill = {lines, slots}, or null when legacy)
//   editor.read()          {data} to save, or {error}
// Uses ParsonsEditor.rules (parsons_editor.js) for the paste rules and FillTake.preview (dropdown_fill_take.js).
(function () {
    // block = { text: the line without its indent, indent: level, student: the whole line is a Slot,
    //           wrong: [wrong options of the whole-line Slot],
    //           holes: [[from, to]] Slots inside the line, holeWrong: {"from:to": [wrong options]} }
    // The correct option of a Slot is always its text in the program.
    const R = () => window.ParsonsEditor.rules;
    const CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳';
    const mark = n => CIRCLED[Number(n) - 1] || '(' + n + ')';
    const spaces = n => ' '.repeat(4 * Math.max(0, n));
    const key = h => h[0] + ':' + h[1];

    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    }
    function button(cls, text, onTap, label) {
        const node = el('button', cls, text);
        node.type = 'button';
        if (label) node.setAttribute('aria-label', label);
        node.addEventListener('click', onTap);
        return node;
    }
    function step(n, text, first) {
        const h = el('h3', 'pze-step' + (first ? ' pze-first' : ''));
        h.append(el('b', null, String(n)), ' ' + text);
        return h;
    }

    // The options of one Slot as stored: the answer first, then the wrong ones that are not empty, each once.
    const optionsOf = (answer, wrong) => Array.from(new Set([answer].concat(wrong.filter(w => w.trim()))));

    // A stored row -> a block.
    function fromRow(row, slots) {
        const indent = row.indent || 0;
        const wrongOf = slot => (slots[slot].options || []).filter(o => o !== slots[slot].answer);
        const parts = row.parts;
        if (parts.length === 1 && typeof parts[0] !== 'string') {
            return { text: slots[parts[0].slot].answer, indent, student: true, wrong: wrongOf(parts[0].slot) };
        }
        let text = '';
        const holes = [];
        const holeWrong = {};
        parts.forEach(p => {
            if (typeof p === 'string') { text += p; return; }
            const h = [text.length, text.length + slots[p.slot].answer.length];
            holes.push(h);
            holeWrong[key(h)] = wrongOf(p.slot);
            text += slots[p.slot].answer;
        });
        return holes.length ? { text, indent, student: false, holes, holeWrong } : { text, indent, student: false };
    }

    function create(container) {
        let blocks = [];
        let pending = null;   // the selected text: {i, from, to}

        // ---- the model ----
        // Every Slot in program order: {n, answer, wrong (the array to edit), block, hole}
        function slotList() {
            const out = [];
            blocks.forEach((b, i) => {
                if (b.student) {
                    b.wrong = b.wrong || [];
                    out.push({ answer: b.text, wrong: b.wrong, block: i, hole: null });
                } else if (b.holes) {
                    b.holeWrong = b.holeWrong || {};
                    b.holes.forEach(h => {
                        b.holeWrong[key(h)] = b.holeWrong[key(h)] || [];
                        out.push({ answer: b.text.slice(h[0], h[1]), wrong: b.holeWrong[key(h)], block: i, hole: h });
                    });
                }
            });
            out.forEach((s, i) => { s.n = String(i + 1); });
            return out;
        }

        function toData() {
            const data = { lines: [], slots: {} };
            let n = 0;
            const slot = (answer, wrong) => {
                const name = String(++n);
                data.slots[name] = { answer, options: optionsOf(answer, wrong) };
                return { slot: name };
            };
            blocks.forEach(b => {
                let parts;
                if (b.student) parts = [slot(b.text, b.wrong || [])];
                else if (b.holes && b.holes.length) {
                    parts = [];
                    let at = 0;
                    b.holes.forEach(h => {
                        if (h[0] > at) parts.push(b.text.slice(at, h[0]));
                        parts.push(slot(b.text.slice(h[0], h[1]), (b.holeWrong || {})[key(h)] || []));
                        at = h[1];
                    });
                    if (at < b.text.length) parts.push(b.text.slice(at));
                } else parts = [b.text];
                data.lines.push({ indent: b.indent, parts });
            });
            return data;
        }

        // A new range takes in the Slots it overlaps, with their wrong options.
        function addHole(b, from, to) {
            b.student = false;
            b.holes = b.holes || [];
            b.holeWrong = b.holeWrong || {};
            const over = b.holes.filter(([a, z]) => z > from && a < to);
            const range = [Math.min(from, ...over.map(h => h[0])), Math.max(to, ...over.map(h => h[1]))];
            const kept = over.flatMap(h => b.holeWrong[key(h)] || []);
            over.forEach(h => delete b.holeWrong[key(h)]);
            b.holeWrong[key(range)] = kept;
            b.holes = b.holes.filter(h => !over.includes(h)).concat([range]).sort((x, y) => x[0] - y[0]);
        }
        function removeHole(b, h) {
            b.holes = b.holes.filter(x => x !== h);
            delete b.holeWrong[key(h)];
        }

        // Paste: lines that did not change keep their Slots. A new line starts as fixed text.
        function paste(value) {
            const old = blocks;
            const sameCount = old.length === R().normalize(value).filter(l => l).length;
            blocks = R().rebuild(old, value).filter(b => !b.text.includes('\n')).map(b => {
                if (!old.includes(b) && !sameCount) b.student = false;
                return b;
            });
            pending = null;
        }

        // ---- the page ----
        const codeBox = el('textarea', 'pze-text mono');
        codeBox.rows = 6;
        codeBox.spellcheck = false;
        codeBox.placeholder = '貼上完整的正確程式，縮排用空白';
        codeBox.setAttribute('aria-label', '完整的正確程式');
        codeBox.addEventListener('input', () => { paste(codeBox.value); change(); });

        const legacyNote = el('div');
        const cut = button('btn btn-primary', '挖空', () => {
            if (!pending) return;
            const b = blocks[pending.i];
            if (pending.from === 0 && pending.to === b.text.length) {
                delete b.holes;
                b.student = true;
            } else addHole(b, pending.from, pending.to);
            pending = null;
            getSelection().removeAllRanges();
            change();
        });
        cut.addEventListener('mousedown', e => e.preventDefault());   // keep the selection
        const picked = el('span', 'pz-hint');
        picked.setAttribute('aria-live', 'polite');
        const bar = el('div', 'dfe-selbar');
        bar.append(cut, picked);
        const view = el('div', 'pz-code-box dfe-view');
        const slotBox = el('div');

        const preview = el('div');
        const counts = el('p', 'pz-hint');
        const warnings = el('div');
        warnings.setAttribute('role', 'status');

        const left = el('div');
        left.append(
            legacyNote,
            step(1, '貼上完整的正確程式', true), codeBox,
            el('p', 'pz-hint', '縮排從行首空白自動判斷，空行會略過。沒有改到的行，空格會保留。'),
            step(2, '在程式上選取要挖空的地方'),
            el('p', 'pz-hint', '用滑鼠選取一段文字，再按「挖空」。按行號，整行變成一個下拉選單。'),
            bar, view,
            step(3, '每一格的選項'),
            el('p', 'pz-hint', '正確選項從程式自動帶入。每一格至少加一個錯誤選項。'),
            slotBox,
        );
        const side = el('div', 'pze-side');
        side.append(el('h3', 'pze-step pze-first', '學生看到的畫面'), counts, preview, warnings);
        const grid = el('div', 'pze-grid pz mathjax_ignore tex2jax_ignore');
        grid.append(left, side);
        container.replaceChildren(grid);

        function showPending() {
            cut.disabled = !pending;
            picked.textContent = pending ? '已選：「' + blocks[pending.i].text.slice(pending.from, pending.to) + '」' : '還沒有選取';
        }

        // The place in the line text of a point of the selection.
        function offsetOf(node, offset) {
            const host = node.nodeType === 3 ? node.parentElement : node;
            const seg = host && host.closest('[data-from]');
            if (!seg) return null;
            if (node.nodeType !== 3) return Number(seg.dataset.from) + (offset ? seg.textContent.length : 0);
            return Number(seg.dataset.from) + offset;
        }

        function onSelect() {
            if (!document.body.contains(view)) { document.removeEventListener('selectionchange', onSelect); return; }
            const sel = getSelection();
            const lineOf = node => node && (node.nodeType === 3 ? node.parentElement : node).closest('.dfe-src');
            // a press on 挖空 or a field elsewhere must not drop the selection that was made
            if (!sel.rangeCount || !view.contains(sel.anchorNode)) {
                if (sel.rangeCount && !sel.isCollapsed) { pending = null; showPending(); }
                return;
            }
            pending = null;
            const a = lineOf(sel.anchorNode), f = lineOf(sel.focusNode);
            if (!sel.isCollapsed && a && a === f) {
                const i = Number(a.dataset.i);
                const x = offsetOf(sel.anchorNode, sel.anchorOffset), y = offsetOf(sel.focusNode, sel.focusOffset);
                if (x !== null && y !== null && !blocks[i].student) {
                    let from = Math.min(x, y), to = Math.max(x, y);
                    const text = blocks[i].text;
                    while (from < to && /\s/.test(text[from])) from++;
                    while (to > from && /\s/.test(text[to - 1])) to--;
                    if (to > from) pending = { i, from, to };
                }
            }
            showPending();
        }
        document.addEventListener('selectionchange', onSelect);

        // The options of one Slot: the correct one (locked, from the program) and the wrong ones.
        function optionsBox(s) {
            const box = el('div', 'dfe-opts');
            box.appendChild(el('span', 'dfe-label', '空格 ' + mark(s.n)));
            const ok = el('span', 'dfe-ok');
            ok.title = '正確選項，從程式自動帶入';
            const lock = el('i', 'fas fa-lock');
            lock.setAttribute('aria-hidden', 'true');
            ok.append(lock, el('span', 'sr-only', '正確選項：'), el('code', null, s.answer));
            box.appendChild(ok);
            const list = el('div', 'dfe-wrongs');
            const paint = () => {
                list.replaceChildren(...s.wrong.map((w, i) => {
                    const row = el('span', 'dfe-wrong');
                    const input = el('input', 'inp mono');
                    input.value = w;
                    input.placeholder = '錯誤選項';
                    input.setAttribute('aria-label', '空格 ' + s.n + ' 的錯誤選項 ' + (i + 1));
                    input.addEventListener('input', () => { s.wrong[i] = input.value; renderPreview(); });
                    input.addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });   // not a form submit
                    row.append(input, button('btn btn-icon', '✕', () => {
                        s.wrong.splice(i, 1);
                        paint();
                        renderPreview();
                    }, '刪除空格 ' + s.n + ' 的錯誤選項 ' + (i + 1)));
                    return row;
                }));
            };
            paint();
            box.append(list, button('btn', '＋ 錯誤選項', () => {
                s.wrong.push('');
                paint();
                renderPreview();
                const inputs = list.querySelectorAll('input');
                inputs[inputs.length - 1].focus();
            }));
            return box;
        }

        function renderView() {
            const slots = slotList();
            const numberOf = (i, h) => slots.find(s => s.block === i && s.hole === h).n;
            view.replaceChildren(...blocks.map((b, i) => {
                const row = el('div', 'pz-line' + (b.student ? ' dfe-wholeline' : ''));
                const no = button('pz-no dfe-lno', String(i + 1), () => {
                    if (b.student) b.student = false;
                    else { delete b.holes; b.student = true; }
                    change();
                }, b.student ? '還原第 ' + (i + 1) + ' 行' : '把第 ' + (i + 1) + ' 行整行挖空');
                no.setAttribute('aria-pressed', String(!!b.student));
                const src = el('div', 'pz-body dfe-src');
                src.dataset.indent = b.indent;
                src.dataset.i = i;
                if (b.student) src.dataset.mark = mark(numberOf(i, null));
                let at = 0;
                const seg = (from, to, h) => {
                    const span = el('span', h ? 'dfe-hole' : 'pz-text', b.text.slice(from, to));
                    span.dataset.from = from;
                    if (h) span.dataset.mark = mark(numberOf(i, h));
                    src.appendChild(span);
                };
                (b.holes || []).forEach(h => { if (h[0] > at) seg(at, h[0]); seg(h[0], h[1], h); at = h[1]; });
                if (at < b.text.length || !b.text.length) seg(at, b.text.length);
                row.append(no, src);
                return row;
            }));
            if (!blocks.length) view.appendChild(el('p', 'pz-hint', '貼上程式後，這裡會顯示程式。'));
            slotBox.replaceChildren(...slots.map(s => {
                const item = el('div', 'dfe-slot');
                item.appendChild(optionsBox(s));
                item.appendChild(button('btn', '移除空格', () => {
                    const b = blocks[s.block];
                    if (s.hole) removeHole(b, s.hole); else b.student = false;
                    change();
                }, '移除空格 ' + s.n));
                return item;
            }));
            if (!slots.length) slotBox.appendChild(el('p', 'pz-hint', '還沒有空格。'));
            showPending();
        }

        // ---- right side: the take page, from the same renderer ----
        function renderPreview() {
            const data = toData();
            const box = el('div');
            preview.replaceChildren(box);
            // as dropdown_fill.take_view: no answer, options in text order
            const slotsView = {};
            Object.keys(data.slots).forEach(k => { slotsView[k] = { options: data.slots[k].options.slice().sort() }; });
            if (blocks.length) FillTake.preview(box, { lines: data.lines, slots: slotsView });
            const slots = slotList();
            counts.textContent = '共 ' + slots.length + ' 格 · 選項依文字排序顯示';
            const notes = [];
            if (blocks.length && !slots.length) notes.push('還沒有任何空格');
            slots.forEach(s => {
                const wrong = s.wrong.filter(w => w.trim());
                if (!wrong.filter(w => w !== s.answer).length) notes.push('空格 ' + s.n + ' 還沒有錯誤選項');
                if (wrong.includes(s.answer)) notes.push('空格 ' + s.n + ' 有錯誤選項和正確答案一樣，會略過');
                if (new Set(wrong).size !== wrong.length) notes.push('空格 ' + s.n + ' 有重複的錯誤選項，會合成一個');
            });
            warnings.replaceChildren(...notes.map(n => el('p', 'pze-warn', n)));
        }

        function change() {
            renderView();
            renderPreview();
        }

        function load(question) {
            const saved = question.dropdown_fill;
            blocks = saved ? saved.lines.map(row => fromRow(row, saved.slots)) : [];
            legacyNote.replaceChildren();
            if (!saved) {
                const note = el('div', 'note note-warn');
                note.setAttribute('role', 'alert');
                note.appendChild(el('span', null, '這題是舊格式，已停用。請貼上程式重新出題，儲存後會換成新格式。'));
                legacyNote.appendChild(note);
            }
            codeBox.value = blocks.map(b => spaces(b.indent) + b.text).join('\n');
            pending = null;
            change();
        }

        function read() {
            if (!blocks.length) return { error: '請貼上完整的正確程式' };
            const slots = slotList();
            if (!slots.length) return { error: '至少要有一個空格' };
            const bare = slots.find(s => optionsOf(s.answer, s.wrong).length < 2);
            if (bare) return { error: '空格 ' + bare.n + ' 至少要有一個錯誤選項' };
            return { data: toData() };
        }

        change();
        return { load, read };
    }

    window.FillEditor = { create };
})();
