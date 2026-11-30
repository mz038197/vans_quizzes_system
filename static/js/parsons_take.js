// Parsons questions on the take page: fragments move into the slots by a tap, a key or a drag.
//   ParsonsTake.mount(root, view, onChange)  view = {lines, fragments: [{id, text}]} from parsons.take_view;
//                                            the hand-in sends {slot: id}, and the server turns an id into its label
//   ParsonsTake.preview(root, view)          the same picture with nothing to press (question editor)
(function () {
    function el(tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function mount(root, view, onChange, still) {
        const fragments = view.fragments.map(t => ({ id: t.id, text: t.text }));
        if (!still) {
            for (let i = fragments.length - 1; i > 0; i--) {
                const j = Math.floor(Math.random() * (i + 1));
                [fragments[i], fragments[j]] = [fragments[j], fragments[i]];
            }
        }
        const slots = view.lines.flatMap(l => l.parts).filter(p => typeof p !== 'string').map(p => p.slot);
        const place = {};   // slot -> index in fragments

        const firstEmpty = () => slots.find(slot => place[slot] === undefined) || null;

        function commit(focusSlot) {
            const names = {};
            Object.keys(place).forEach(slot => { names[slot] = fragments[place[slot]].id; });
            render(focusSlot);
            if (onChange) onChange(names);
        }

        // Put a fragment in a slot. `from` is the slot it comes from, or null for the list.
        function put(fragment, slot, from) {
            if (from === slot) return;
            const there = place[slot];
            if (from) {
                if (there === undefined) delete place[from]; else place[from] = there;
            }
            place[slot] = fragment;
            commit(slot);
        }

        function takeBack(slot) {
            delete place[slot];
            commit(slot);
        }

        function button(cls, text, onTap, label) {
            const node = el('button', cls, text);
            node.type = 'button';
            if (label) node.setAttribute('aria-label', label);
            node.addEventListener('click', onTap);
            return node;
        }

        // Pointer events serve mouse and touch. A press that does not move stays a click.
        function draggable(node, fragment, from) {
            node.classList.add('pz-drag');
            node.addEventListener('pointerdown', start => {
                if (start.button !== 0) return;
                let ghost = null;
                const under = e => {
                    const hit = document.elementFromPoint(e.clientX, e.clientY);
                    const target = hit && hit.closest('[data-drop]');
                    return target && root.contains(target) ? target : null;
                };
                const clearOver = () => root.querySelectorAll('.pz-over').forEach(x => x.classList.remove('pz-over'));
                const move = e => {
                    if (!ghost) {
                        if (Math.hypot(e.clientX - start.clientX, e.clientY - start.clientY) < 6) return;
                        ghost = el('div', 'pz-code pz-ghost', fragments[fragment].text);
                        document.body.appendChild(ghost);
                    }
                    ghost.style.left = e.clientX + 8 + 'px';
                    ghost.style.top = e.clientY + 8 + 'px';
                    clearOver();
                    const over = under(e);
                    if (over) over.classList.add('pz-over');
                };
                const end = e => {
                    window.removeEventListener('pointermove', move);
                    window.removeEventListener('pointerup', end);
                    window.removeEventListener('pointercancel', end);
                    if (!ghost) return;
                    ghost.remove();
                    clearOver();
                    // the click that follows a drag must not count as a tap
                    const swallow = ev => { ev.stopPropagation(); ev.preventDefault(); };
                    window.addEventListener('click', swallow, { capture: true, once: true });
                    setTimeout(() => window.removeEventListener('click', swallow, { capture: true }), 50);
                    const target = e.type === 'pointercancel' ? null : under(e);
                    if (!target) return;
                    if (target.dataset.drop === 'pool') { if (from) takeBack(from); }
                    else put(fragment, target.dataset.drop, from);
                };
                window.addEventListener('pointermove', move);
                window.addEventListener('pointerup', end);
                window.addEventListener('pointercancel', end);
            });
        }

        function cell(slot, number) {
            const fragment = place[slot];
            let node;
            if (fragment === undefined) {
                node = el('span', 'pz-gap');
                node.setAttribute('role', 'img');
                node.setAttribute('aria-label', '空格 ' + number);
            } else {
                node = button('pz-code pz-filled', fragments[fragment].text, () => takeBack(slot),
                    '空格 ' + number + '：' + fragments[fragment].text + '。按一下取回');
                draggable(node, fragment, slot);
            }
            node.dataset.drop = slot;
            node.dataset.slot = slot;
            return node;
        }

        function programBox() {
            const box = el('div', 'pz-code-box');
            let line = 1;
            let number = 0;
            view.lines.forEach(row => {
                const textOf = p => typeof p === 'string' ? p : (place[p.slot] === undefined ? '' : fragments[place[p.slot]].text);
                const height = Math.max(1, ...row.parts.map(p => textOf(p).split('\n').length));
                const wrap = el('div', 'pz-line');
                wrap.appendChild(el('span', 'pz-no', Array.from({ length: height }, (_, i) => line + i).join('\n')));
                line += height;
                const inline = row.parts.length > 1;
                const body = el('div', 'pz-body' + (inline ? ' pz-inline' : ''));
                body.dataset.indent = row.indent;
                row.parts.forEach(part => {
                    if (typeof part === 'string') {
                        body.appendChild(el('span', 'pz-text', part));
                        return;
                    }
                    const node = cell(part.slot, ++number);
                    if (inline) node.classList.add('pz-mini');
                    body.appendChild(node);
                });
                wrap.appendChild(body);
                box.appendChild(wrap);
            });
            return box;
        }

        function render(focusSlot) {
            const play = el('div', 'pz-play');
            const left = el('div');
            left.appendChild(el('h4', null, '程式片段'));
            const pool = el('div', 'pz-pool');
            pool.dataset.drop = 'pool';
            const placed = Object.values(place);
            fragments.forEach((fragment, index) => {
                if (placed.includes(index)) return;
                const node = button('pz-code pz-fragment', fragment.text, () => {
                    const slot = firstEmpty();
                    if (slot) put(index, slot, null);
                });
                draggable(node, index, null);
                pool.appendChild(node);
            });
            if (!pool.children.length) pool.appendChild(el('p', 'pz-hint', '片段都放好了'));
            left.appendChild(pool);
            const right = el('div');
            right.appendChild(el('h4', null, '回答區'));
            right.appendChild(programBox());
            if (!still) right.appendChild(el('p', 'pz-hint', '拖拉片段，或按一下放到下一個空格。按已放好的片段可以取回。'));
            play.append(left, right);
            // keep the keyboard where it was: the same slot, else the next fragment
            const hadFocus = root.contains(document.activeElement);
            root.replaceChildren(play);
            if (hadFocus) {
                const target = root.querySelector('button[data-slot="' + focusSlot + '"]') || root.querySelector('.pz-fragment, .pz-filled');
                if (target) target.focus();
            }
        }

        render();
    }

    window.ParsonsTake = {
        mount: (root, view, onChange) => mount(root, view, onChange, false),
        preview: (root, view) => { mount(root, view, null, true); root.inert = true; },
    };
})();
