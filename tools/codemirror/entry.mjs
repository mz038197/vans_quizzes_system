// The CodeMirror 6 editor of the take page (VC-185). build.mjs bundles this file with esbuild.
// On: syntax colours, line numbers, auto-indent, bracket matching; Tab inserts 4 spaces.
// Off: auto-complete and AI hints (no autocompletion() and no closeBrackets()), as in the contest.
//   const editor = createCodeEditor(parent, { language: 'python' | 'c', doc, onChange(text) });
//   editor.getValue(); editor.setValue(text); editor.setReadOnly(bool); editor.focus(); editor.destroy();
import { EditorState, Compartment } from '@codemirror/state';
import {
  EditorView, keymap, lineNumbers, highlightActiveLine, highlightActiveLineGutter, drawSelection,
} from '@codemirror/view';
import { defaultKeymap, history, historyKeymap, indentMore, indentLess } from '@codemirror/commands';
import {
  indentOnInput, indentUnit, bracketMatching, syntaxHighlighting, defaultHighlightStyle,
} from '@codemirror/language';
import { python } from '@codemirror/lang-python';
import { cpp } from '@codemirror/lang-cpp';

const FOUR_SPACES = '    ';

function insertTab(view) {
  if (view.state.readOnly) return false;
  if (view.state.selection.ranges.some((r) => !r.empty)) return indentMore(view);
  view.dispatch(view.state.replaceSelection(FOUR_SPACES), { scrollIntoView: true, userEvent: 'input' });
  return true;
}

export function createCodeEditor(parent, { language, doc = '', onChange } = {}) {
  const readOnly = new Compartment();
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc,
      extensions: [
        lineNumbers(),
        highlightActiveLineGutter(),
        history(),
        drawSelection(),
        indentOnInput(),
        bracketMatching(),
        highlightActiveLine(),
        syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
        indentUnit.of(FOUR_SPACES),
        EditorState.tabSize.of(4),
        keymap.of([{ key: 'Tab', run: insertTab, shift: indentLess }, ...defaultKeymap, ...historyKeymap]),
        language === 'c' ? cpp() : python(),
        readOnly.of([]),
        EditorView.contentAttributes.of({ autocorrect: 'off', autocapitalize: 'off', spellcheck: 'false' }),
        EditorView.updateListener.of((update) => {
          if (update.docChanged && onChange) onChange(update.state.doc.toString());
        }),
      ],
    }),
  });
  return {
    view,
    getValue: () => view.state.doc.toString(),
    setValue: (text) => view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } }),
    setReadOnly: (on) => view.dispatch({
      effects: readOnly.reconfigure(on ? [EditorState.readOnly.of(true), EditorView.editable.of(false)] : []),
    }),
    focus: () => view.focus(),
    destroy: () => view.destroy(),
  };
}
