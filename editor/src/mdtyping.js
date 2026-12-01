// Markdown-style typing: `text` in backticks becomes inline code, and $x^2$ an inline equation,
// as the closing mark is typed. Backspace straight after puts back what was typed, and Settings ▸
// "Markdown-style typing" turns both off.
//
// When a $ opens and closes an equation is pandoc's rule, so a document typed this way reads the
// same in pandoc: the opening $ has a character other than a space straight after it, the closing
// $ one straight before it, and the closing $ isn't followed by a digit. So "$5 and $10" stays as
// typed (the second $ has a space before it), and in "$5–$10" the equation "5–" made at the second
// $ goes back to text as the 1 is typed. A \$ is a dollar sign, never an equation's edge.
//
// Its own plugins, so the other typing rules (AutoCorrect, house style, numbers) keep theirs: these
// take only a typed ` or $, and a digit straight after an equation they just made.

import { InputRule, inputRules, undoInputRule } from "prosemirror-inputrules";
import { Plugin } from "prosemirror-state";
import { NAMES } from "./symbols.js";

// `code`: the opening ` after the start, a space or punctuation (not in a word, not a \`); some
// text that isn't only spaces; nothing in between but text (￼: an equation, a citation…)
export const CODE_RE = /(^|[^`\p{L}\p{N}_\\])`([^`￼\n]*[^`\s￼][^`￼\n]*)`$/u;
// $tex$: the nearest $ before (not a \$ or $$), its text with no unescaped $ in it
export const MATH_RE = /(?<![\\$])\$((?:[^$\\\n￼]|\\[^\n￼])+)\$$/;

// pandoc's rule for the text between: no space just inside either $, and no \ ending it
export function mathText(inner) {
  if (!inner || /^\s/.test(inner) || /\s$/.test(inner)) return null;
  return inner;
}

// What other typing rules made of the equation's text before its $ closed (AutoCorrect's α from
// \alpha, ≤ from <=, smart quotes' ’) put back as the LaTeX it stands for
const TEX_OF = {
  "µ": "\\mu", "μ": "\\mu", "°": "^\\circ", "±": "\\pm", "∓": "\\mp", "×": "\\times", "÷": "\\div", "·": "\\cdot",
  "≈": "\\approx", "≠": "\\neq", "≤": "\\leq", "≥": "\\geq", "≪": "\\ll", "≫": "\\gg", "≡": "\\equiv", "∝": "\\propto",
  "→": "\\to", "←": "\\leftarrow", "↔": "\\leftrightarrow", "⇒": "\\Rightarrow", "⇐": "\\Leftarrow", "⇔": "\\Leftrightarrow",
  "⇌": "\\rightleftharpoons", "∞": "\\infty", "∂": "\\partial", "∇": "\\nabla", "∑": "\\sum", "∏": "\\prod", "∫": "\\int",
  "√": "\\sqrt", "∈": "\\in", "∉": "\\notin", "∅": "\\emptyset", "…": "\\dots", "′": "'", "″": "''", "’": "'", "‘": "`",
  "“": "``", "”": "''", "−": "-", "–": "-", "—": "--",
};
for (const [name, sym] of Object.entries(NAMES)) {
  if (!(sym in TEX_OF) && /^[Ͱ-Ͽ]$/.test(sym)) TEX_OF[sym] = `\\${name}`;
}
export function texOfTyped(s) {
  let out = "";
  const chars = [...s];
  chars.forEach((c, i) => {
    const t = TEX_OF[c];
    if (!t) { out += c; return; }
    out += t;
    if (/\\[A-Za-z]+$/.test(t) && /^[A-Za-z]/.test(chars[i + 1] || "")) out += " ";
  });
  return out;
}

// The plugins: put them before the other typing rules' (app.js createState). on() is read each time
// (Settings); told(kind) after each one made, for a first-time note.
export function markdownTypingPlugins({ on = () => true, told = () => {} } = {}) {
  const N = (state) => state.schema.nodes, M = (state) => state.schema.marks;
  let rules = null;

  const code = new InputRule(CODE_RE, (state, m, start, end) => {
    if (!on()) return null;
    const from = start + m[1].length;
    const outside = state.doc.resolve(from).marks().filter((x) => x.type !== M(state).code);
    const tr = state.tr.replaceWith(from, end, state.schema.text(m[2], [M(state).code.create()]));
    tr.setStoredMarks(outside);   // (what's typed next isn't code)
    told("code");
    return tr;
  }, { inCodeMark: false });

  const math = new InputRule(MATH_RE, (state, m, start, end) => {
    if (!on()) return null;
    const inner = mathText(m[1]);
    if (!inner) return null;
    const $from = state.doc.resolve(start);
    const node = N(state).math_inline.create({ tex: texOfTyped(inner) });
    if (!$from.parent.canReplaceWith($from.index(), $from.indexAfter(), node.type)) return null;
    told("math");
    return state.tr.replaceWith(start, end, node);
  }, { inCodeMark: false });

  // A digit straight after an equation just made from $…$: pandoc's closing $ is never followed by
  // one, so it's text again ("$5–$10"), then the digit
  const digitAfter = new Plugin({
    props: {
      handleTextInput(view, from, to, text) {
        if (!rules || !/^\d/.test(text) || from !== to) return false;
        const undoable = rules.getState(view.state);
        const before = view.state.doc.resolve(from).nodeBefore;
        if (!undoable || undoable.text !== "$" || !before || before.type !== N(view.state).math_inline) return false;
        if (!undoInputRule(view.state, view.dispatch)) return false;
        const at = view.state.selection.from;
        view.dispatch(view.state.tr.insertText(text, at, at));
        return true;
      },
    },
  });
  rules = inputRules({ rules: [code, math] });
  return [digitAfter, rules];
}
