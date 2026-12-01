// Program rows: the part that the Parsons editor and the 下拉選單填空題 editor share (program_rows.py on the server).
//   ProgramRows.normalize(code)   the pasted program as lines, with every indent level 4 spaces
//   ProgramRows.el / button / step   small DOM helpers of the question dialog
(function () {
    const MAX_INDENT = 10;

    const spaces = n => ' '.repeat(4 * Math.max(0, n));
    const leading = line => line.match(/^ */)[0].length;
    const untab = line => line.replace(/\t/g, '    ').replace(/\s+$/, '');

    // Pasted code can use 4 spaces or 2 spaces for a level. Make every level 4 spaces.
    // Spaces that are not a whole level stay in the line (for example " * " in a comment).
    function normalize(code) {
        const lines = code.replace(/\r\n?/g, '\n').split('\n').map(untab);
        const steps = lines.filter(l => l).map(leading).filter(n => n > 1);
        const unit = steps.every(n => n % 4 === 0) ? 4 : steps.every(n => n % 2 === 0) ? 2 : Math.min(...steps);
        return lines.map(l => (l ? spaces(Math.floor(leading(l) / unit)) + ' '.repeat(leading(l) % unit) + l.trimStart() : ''));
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
    function step(n, text, first) {
        const h = el('h3', 'pze-step' + (first ? ' pze-first' : ''));
        h.append(el('b', null, String(n)), ' ' + text);
        return h;
    }

    window.ProgramRows = { MAX_INDENT, spaces, leading, normalize, el, button, step };
})();
