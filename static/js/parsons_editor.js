// Parsons question editor (question dialog): paste the program, then say per row what the student fills.
//   const editor = ParsonsEditor.create(container);
//   editor.load(question)  an existing question from the API (parsons_rows, parsons_answers, parsons_unused)
//   editor.read()          {data} to save, or {error}
(function () {
    // block = { text: the lines without the block's own indent, indent: level, student: the whole block is a slot,
    //           holes: [[from, to]] character ranges, only for a one-line block with slots inside it }
    const TOKEN = /\s+|"[^"]*"|'[^']*'|[\p{L}_][\p{L}\p{N}_]*|\d+(?:\.\d+)?|==|!=|<=|>=|\+=|-=|\*=|\/=|\*\*|\/\/|./gu;
    const MAX_INDENT = 10;

    const spaces = n => ' '.repeat(4 * Math.max(0, n));
    const leading = line => line.match(/^ */)[0].length;
    const untab = line => line.replace(/\t/g, '    ').replace(/\s+$/, '');
    const fullLines = block => block.text.split('\n').map(l => (l ? spaces(block.indent) + l : ''));
    const hasHoles = b => !!(b.holes && b.holes.length);

    // Lines with 4-space levels -> one block. The line with the least indent gives the block its indent.
    function toBlock(lines, student) {
        const least = Math.min(...lines.filter(l => l).map(leading), 4 * MAX_INDENT);
        const indent = Math.min(MAX_INDENT, Math.floor((Number.isFinite(least) ? least : 0) / 4));
        const text = lines.map(l => (l ? l.slice(4 * indent) : '')).join('\n');
        return { text, indent, student };
    }

    // Pasted code can use 4 spaces or 2 spaces for a level. Make every level 4 spaces.
    // Spaces that are not a whole level stay in the line (for example " * " in a comment).
    function normalize(code) {
        const lines = code.replace(/\r\n?/g, '\n').split('\n').map(untab);
        const steps = lines.filter(l => l).map(leading).filter(n => n > 1);
        const unit = steps.every(n => n % 4 === 0) ? 4 : steps.every(n => n % 2 === 0) ? 2 : Math.min(...steps);
        return lines.map(l => (l ? spaces(Math.floor(leading(l) / unit)) + ' '.repeat(leading(l) % unit) + l.trimStart() : ''));
    }

    // The blocks for the edited text, from the blocks before the edit.
    // Same number of lines: every block keeps its setting. Otherwise blocks with unchanged lines keep it.
    function rebuild(old, code) {
        const lines = normalize(code);
        while (lines.length && !lines[lines.length - 1]) lines.pop();
        if (old.length && old.reduce((n, b) => n + fullLines(b).length, 0) === lines.length) {
            let at = 0;
            return old.map(b => {
                const mine = fullLines(b);
                const next = lines.slice(at, at + mine.length);
                at += mine.length;
                if (mine.every((line, k) => next[k] === line)) return b;
                if (!next.some(l => l)) return null;
                const block = toBlock(next, b.student);
                if (b.holes) block.holes = [];   // the places inside the line are not the same now
                return block;
            }).filter(b => b);
        }
        const free = old.slice();
        const result = [];
        for (let i = 0; i < lines.length;) {
            const at = free.findIndex(b => {
                const mine = fullLines(b);
                return mine.every((line, k) => lines[i + k] === line);
            });
            if (at >= 0 && fullLines(free[at]).some(l => l)) {
                const block = free.splice(at, 1)[0];
                result.push(block);
                i += fullLines(block).length;
            } else {
                if (lines[i]) result.push(toBlock([lines[i]], true));
                i += 1;
            }
        }
        return result;
    }

    // A one-line block cut at its holes: strings stay, {hole: text} is a slot.
    function cut(b) {
        const parts = [];
        let at = 0;
        b.holes.forEach(([from, to]) => {
            if (from > at) parts.push(b.text.slice(at, from));
            parts.push({ hole: b.text.slice(from, to) });
            at = to;
        });
        if (at < b.text.length) parts.push(b.text.slice(at));
        return parts;
    }

    // A stored row -> a block.
    function fromRow(row, textOfSlot) {
        const indent = Math.min(MAX_INDENT, row.indent || 0);
        const slots = row.parts.filter(p => typeof p !== 'string');
        if (!slots.length) return { text: row.parts.join(''), indent, student: false };
        if (row.parts.length === 1) return { text: textOfSlot(slots[0].slot), indent, student: true };
        let text = '';
        const holes = [];
        row.parts.forEach(p => {
            if (typeof p === 'string') { text += p; return; }
            const piece = textOfSlot(p.slot);
            holes.push([text.length, text.length + piece.length]);
            text += piece;
        });
        return { text, indent, student: false, holes };
    }

    const labelAt = n => String.fromCharCode(65 + (n % 26)) + (n >= 26 ? Math.floor(n / 26) : '');
    const labelNumber = label => label.charCodeAt(0) - 65 + 26 * (parseInt(label.slice(1), 10) || 0);

    // Old Submissions name fragments by label, so a label stays with its slot and its text when the question
    // is saved again, and stays with its slot when only the text changes.
    //   stored = {label: text}, right = {slot: label}, slots = [text], extras = [text of each distractor]
    function assignLabels(stored, right, slots, extras) {
        const used = new Set();
        const take = label => { used.add(label); return label; };
        const free = label => label !== undefined && label in stored && !used.has(label);
        const inAnswers = new Set(Object.values(right));
        const forSlot = slots.map((text, i) => {
            const label = right[String(i + 1)];
            // two slots can share one label; keep that as it is
            return label !== undefined && stored[label] === text ? take(label) : null;
        });
        const sameText = text => Object.keys(stored).sort().find(label => free(label) && stored[label] === text);
        slots.forEach((text, i) => {
            if (forSlot[i] === null) {
                const label = sameText(text);
                if (label) forSlot[i] = take(label);
            }
        });
        const forExtra = extras.map(text => {
            const label = sameText(text);
            return label ? take(label) : null;
        });
        slots.forEach((text, i) => {
            const label = right[String(i + 1)];
            if (forSlot[i] === null && free(label)) forSlot[i] = take(label);
        });
        const oldExtras = Object.keys(stored).sort().filter(label => !inAnswers.has(label));
        forExtra.forEach((label, i) => {
            if (label === null) {
                const kept = oldExtras.find(free);
                if (kept) forExtra[i] = take(kept);
            }
        });
        // a new label comes after every stored one, so it takes no old answer's meaning
        let next = Math.max(-1, ...Object.keys(stored).map(labelNumber)) + 1;
        const fill = label => label || labelAt(next++);
        return { slots: forSlot.map(fill), extras: forExtra.map(fill) };
    }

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
    function area(value, rows, label, onInput) {
        const node = el('textarea', 'pze-text mono');
        node.value = value;
        node.rows = rows;
        node.spellcheck = false;
        node.setAttribute('aria-label', label);
        node.addEventListener('input', () => onInput(node.value));
        return node;
    }
    function step(n, text, first) {
        const h = el('h3', 'pze-step' + (first ? ' pze-first' : ''));
        h.append(el('b', null, String(n)), ' ' + text);
        return h;
    }

    function create(container) {
        let blocks = [];
        let distractors = [];
        let stored = {};   // code_blocks of the question that was loaded
        let right = {};    // and its {slot: label}
        let beforeTyping = [];

        // Every key rebuilds from the blocks as they were before the typing, so a half-typed line loses nothing.
        const codeBox = area('', 8, '完整的正確程式', value => {
            blocks = rebuild(beforeTyping, value);
            renderBlocks();
            renderPreview();
        });
        codeBox.placeholder = '貼上完整的正確程式，縮排用空白';
        codeBox.addEventListener('focus', () => { beforeTyping = blocks; });
        const list = el('div');
        const extraBox = el('div');
        const preview = el('div');
        const counts = el('p', 'pz-hint');
        const warnings = el('div');
        warnings.setAttribute('role', 'status');

        const left = el('div');
        left.append(
            step(1, '貼上完整的正確程式', true), codeBox,
            el('p', 'pz-hint', '縮排從行首空白自動判斷，空行會略過。在原地改一行，其他行的設定會保留。'),
            step(2, '整理成片段'), list,
            step(3, '加干擾片段（可以不加）'), extraBox,
        );
        const side = el('div', 'pze-side pz');
        side.append(el('h3', 'pze-step pze-first', '學生看到的畫面'), counts, preview, warnings);
        const grid = el('div', 'pze-grid pz mathjax_ignore tex2jax_ignore');
        grid.append(left, side);
        container.replaceChildren(grid);

        // ---- what is saved ----
        // The rows as the take page shows them, and the text that belongs in each slot.
        function layout() {
            const texts = [];
            const slot = text => ({ slot: String(texts.push(text)) });
            const lines = blocks.map(b => ({
                indent: b.indent,
                parts: b.student ? [slot(b.text)]
                    : hasHoles(b) ? cut(b).map(p => (typeof p === 'string' ? p : slot(p.hole))) : [b.text],
            }));
            return { lines, texts };
        }

        function toData() {
            const inline = blocks.some(hasHoles);
            const { lines, texts } = layout();
            // without a slot inside a line, a slot number is the row number (the older stored shape)
            const numbers = inline ? texts.map((_, i) => String(i + 1))
                : blocks.map((b, i) => (b.student ? String(i + 1) : null)).filter(n => n);
            const bySlot = [];
            numbers.forEach((number, i) => { bySlot[Number(number) - 1] = texts[i]; });
            const extras = distractors.filter(d => d.trim()).map(d => d.replace(/\s+$/, ''));
            const filled = numbers.map(number => bySlot[Number(number) - 1]);
            const wanted = {};   // the stored answers, renumbered to the order of `filled`
            numbers.forEach((number, i) => { if (number in right) wanted[String(i + 1)] = right[number]; });
            const labels = assignLabels(stored, wanted, filled, extras);
            const code = {};
            const answers = {};
            numbers.forEach((number, i) => { answers[number] = labels.slots[i]; code[labels.slots[i]] = filled[i]; });
            extras.forEach((text, i) => { code[labels.extras[i]] = text; });
            const data = { code_blocks: code, slot_answers: answers };
            if (inline) {
                data.lines = lines;
                data.answer_slots = texts.length;
            } else {
                data.answer_slots = blocks.length;
                data.slot_indents = {};
                data.fixed_blocks = {};
                blocks.forEach((b, i) => {
                    const number = String(i + 1);
                    data.slot_indents[number] = b.indent;
                    if (!b.student) data.fixed_blocks[number] = { content: b.text, display_label: false, indent: b.indent };
                });
            }
            return data;
        }

        const slotCount = () => blocks.reduce((n, b) => n + (b.student ? 1 : (b.holes || []).length), 0);

        // ---- right side: the take page with nothing to press ----
        function renderPreview() {
            const data = toData();
            const { lines, texts } = layout();
            const extras = distractors.filter(d => d.trim());
            const fragments = texts.concat(extras).sort().map(text => ({ label: '', text }));
            const box = el('div');
            preview.replaceChildren(box);
            ParsonsTake.preview(box, { lines, fragments });
            const holes = slotCount();
            counts.textContent = '要填 ' + holes + ' 格 · 片段 ' + fragments.length + ' 個（干擾 ' + extras.length + '）';
            const notes = [];
            if (blocks.length && !holes) notes.push('還沒有任何要學生填的格子');
            if (new Set(fragments.map(f => f.text)).size !== fragments.length) notes.push('有內容相同的片段，學生拿哪一個都算對。');
            warnings.replaceChildren(...notes.map(n => el('p', 'pze-warn', n)));
        }

        // ---- slots inside a line: tap one word, or drag across words. Tap a slot to give the text back. ----
        function picker(b) {
            const line = el('div', 'pze-tokens');
            let first = null, last = null;
            const items = [...b.text.matchAll(TOKEN)].map(m => ({ text: m[0], from: m.index, to: m.index + m[0].length }));
            const holeAt = t => b.holes.find(([from, to]) => t.from >= from && t.to <= to);
            const paint = () => items.forEach(t => {
                if (!t.node) return;
                t.node.classList.toggle('pze-selecting',
                    first !== null && t.from >= Math.min(first.from, last.from) && t.to <= Math.max(first.to, last.to));
            });
            const cancel = () => {
                window.removeEventListener('pointerup', commit);
                window.removeEventListener('pointercancel', cancel);
                first = last = null;
                paint();
            };
            const commit = () => {
                window.removeEventListener('pointercancel', cancel);
                if (first === null) return;
                const from = Math.min(first.from, last.from), to = Math.max(first.to, last.to);
                const old = first === last && holeAt(first);
                first = last = null;
                if (old) b.holes = b.holes.filter(h => h !== old);
                else {
                    // a new range takes in the slots it overlaps
                    const over = b.holes.filter(([a, z]) => z > from && a < to);
                    const range = [Math.min(from, ...over.map(h => h[0])), Math.max(to, ...over.map(h => h[1]))];
                    b.holes = b.holes.filter(h => !over.includes(h)).concat([range]).sort((x, y) => x[0] - y[0]);
                }
                change();
            };
            items.forEach(t => {
                if (!t.text.trim()) { line.appendChild(el('span', holeAt(t) ? 'pze-tok pze-in' : '', t.text)); return; }
                t.node = button('pze-tok' + (holeAt(t) ? ' pze-in' : ''), t.text, e => {
                    if (e.detail === 0) { first = last = t; commit(); }    // keyboard
                });
                t.node.setAttribute('aria-pressed', String(!!holeAt(t)));
                t.node.addEventListener('pointerdown', e => {
                    e.preventDefault();
                    if (t.node.hasPointerCapture(e.pointerId)) t.node.releasePointerCapture(e.pointerId);
                    first = last = t;
                    paint();
                    window.addEventListener('pointerup', commit, { once: true });
                    window.addEventListener('pointercancel', cancel, { once: true });
                });
                t.node.addEventListener('pointerenter', () => { if (first !== null) { last = t; paint(); } });
                line.appendChild(t.node);
            });
            return line;
        }

        function change() {
            renderBlocks();
            renderPreview();
        }

        function renderBlocks() {
            const active = document.activeElement;
            const card = Array.from(list.children).findIndex(c => c.contains(active));
            const press = card < 0 ? -1 : Array.from(list.children[card].querySelectorAll('button')).indexOf(active);
            list.replaceChildren(...blocks.map((b, i) => {
                const inline = !b.student && Array.isArray(b.holes);
                const row = el('div', 'pze-row pze-block' + (b.student ? ' pze-is-hole' : ''));
                const code = inline ? picker(b) : el('div', 'pz-code', b.text);
                const body = el('div', 'pz-body');
                body.dataset.indent = b.indent;
                body.appendChild(code);
                const tools = el('div', 'pze-tools');
                const seg = el('div', 'pze-seg');
                const mode = b.student ? 'line' : (inline ? 'inline' : 'fixed');
                const choices = [['line', '整行填'], ['fixed', '固定顯示']];
                if (!b.text.includes('\n')) choices.push(['inline', '行內挖空']);
                choices.forEach(([value, text]) => {
                    const one = button(mode === value ? 'on' : '', text, () => {
                        b.student = value === 'line';
                        if (value === 'inline') b.holes = b.holes || []; else delete b.holes;
                        change();
                    });
                    one.setAttribute('aria-pressed', String(mode === value));
                    seg.appendChild(one);
                });
                tools.appendChild(seg);
                // a merge would drop the slots inside a line, so it is not offered next to one
                if (i > 0 && !inline && !hasHoles(blocks[i - 1])) {
                    tools.appendChild(button('btn', '併到上一段', () => {
                        const lines = fullLines(blocks[i - 1]).concat(fullLines(b));
                        blocks.splice(i - 1, 2, toBlock(lines, blocks[i - 1].student));
                        change();
                    }));
                }
                if (b.text.includes('\n')) {
                    tools.appendChild(button('btn', '拆開', () => {
                        blocks.splice(i, 1, ...fullLines(b).filter(l => l).map(l => toBlock([l], b.student)));
                        change();
                    }));
                }
                row.append(body, tools);
                if (inline) row.appendChild(el('p', 'pz-hint pze-note', '按一個詞挖一格，或按住拖過多個詞。按挖空處可以還原。'));
                return row;
            }));
            if (!blocks.length) list.appendChild(el('p', 'pz-hint', '貼上程式後，這裡每行一張卡片。'));
            if (press >= 0 && blocks.length) {
                const buttons = list.children[Math.min(card, blocks.length - 1)].querySelectorAll('button');
                if (buttons.length) buttons[Math.min(press, buttons.length - 1)].focus();
            }
        }

        function renderDistractors() {
            const rows = distractors.map((d, i) => {
                const row = el('div', 'pze-row');
                row.appendChild(area(d, Math.max(1, d.split('\n').length), '干擾片段 ' + (i + 1), value => {
                    distractors[i] = value;
                    renderPreview();
                }));
                row.appendChild(button('btn btn-icon', '✕', () => {
                    distractors.splice(i, 1);
                    renderDistractors();
                    renderPreview();
                }, '刪除干擾片段 ' + (i + 1)));
                return row;
            });
            extraBox.replaceChildren(...rows, button('btn', '＋ 新增干擾片段', () => {
                distractors.push('');
                renderDistractors();
                extraBox.querySelectorAll('textarea')[distractors.length - 1].focus();
            }));
        }

        function load(question) {
            const data = question.question_data || {};
            right = question.parsons_answers || {};
            stored = data.code_blocks || {};
            blocks = (question.parsons_rows || []).map(row => fromRow(row, slot => stored[right[slot]] || ''));
            distractors = (question.parsons_unused || []).slice();
            codeBox.value = blocks.flatMap(fullLines).join('\n');
            beforeTyping = blocks;
            renderBlocks();
            renderDistractors();
            renderPreview();
        }

        function read() {
            if (!blocks.length) return { error: '請貼上完整的正確程式' };
            const holes = slotCount();
            if (!holes) return { error: '至少要有一個讓學生填的空格' };
            const data = toData();
            if (holes + distractors.filter(d => d.trim()).length < 2) return { error: '至少要有 2 個片段，請多挖一格或加干擾片段' };
            return { data };
        }

        renderBlocks();
        renderDistractors();
        renderPreview();
        return { load, read };
    }

    // the text rules, open for a check outside the page
    window.ParsonsEditor = { create, rules: { toBlock, normalize, rebuild, assignLabels, fullLines } };
})();
