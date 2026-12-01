// 下拉選單填空題 (dropdown_fillblank) on the take page: the program with a native <select> at each Slot.
//   FillTake.mount(root, view, onChange)  view = {lines, slots: {slot: {options}}} from dropdown_fill.take_view;
//                                         onChange gets {slot: option text}, which the hand-in sends as slot_answers
//   FillTake.preview(root, view)          the same picture for the question editor; a pick there is not kept
// Every text goes through textContent or new Option(), so option text such as a < b stays plain text.
(function () {
    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    const PICK = '請選擇';

    function mount(root, view, onChange) {
        const chosen = {};   // slot -> option text
        let number = 0;

        // Before an answer, every select has the width of PICK; the hidden sizer gives the width.
        function select(slot) {
            const n = ++number;
            const holder = el('span', 'df-sel');
            const sizer = el('span', 'df-sizer', PICK);
            sizer.setAttribute('aria-hidden', 'true');
            const box = el('select', 'df-select');
            box.setAttribute('aria-label', '第 ' + n + ' 格');
            box.appendChild(new Option(PICK, ''));
            ((view.slots[slot] || {}).options || []).forEach(text => box.appendChild(new Option(text, text)));
            box.addEventListener('change', () => {
                if (box.value) chosen[slot] = box.value; else delete chosen[slot];
                sizer.textContent = box.value || PICK;
                box.classList.toggle('is-filled', !!box.value);
                if (onChange) onChange(Object.assign({}, chosen));
            });
            holder.append(sizer, box);
            return holder;
        }

        const box = el('div', 'pz-code-box');
        view.lines.forEach((row, i) => {
            const line = el('div', 'pz-line');
            const no = el('span', 'pz-no', String(i + 1));
            no.setAttribute('aria-hidden', 'true');
            const whole = row.parts.length === 1 && typeof row.parts[0] !== 'string';
            const text = row.parts.every(p => typeof p === 'string');
            const body = el('div', 'pz-body' + (whole ? ' df-whole' : text ? '' : ' pz-inline'));
            body.dataset.indent = row.indent;
            row.parts.forEach(p => body.appendChild(typeof p === 'string' ? el('span', 'pz-text', p) : select(p.slot)));
            line.append(no, body);
            box.appendChild(line);
        });
        root.replaceChildren(box);
        if (onChange) root.appendChild(el('p', 'pz-hint', '在程式裡的每個下拉選單選一個答案。'));
    }

    window.FillTake = {
        mount: (root, view, onChange) => mount(root, view, onChange),
        preview: (root, view) => mount(root, view, null),
    };
})();
