// Change Case (Home ▸ Aa, Format ▸ Change Case, ⇧F3) and the Format Painter (Home ▸ brush, ⇧⌘C /
// ⇧⌘V), as in Word. Both are ordinary edits: Track Changes records them and Undo takes them back.

import * as cmd from "./commands.js";

// The formatting a Format Painter carries: character formatting, not links, comments or tracking
const FORMAT_MARKS = new Set(["strong", "em", "underline", "strikeout", "smallcaps", "superscript", "subscript", "font", "size", "code"]);

export const CASES = [["sentence", "Sentence case."], ["lower", "lowercase"], ["upper", "UPPERCASE"], ["title", "Capitalize Each Word"], ["toggle", "tOGGLE cASE"]];

// One stretch of text in a case; ctx carries the character before it and whether a sentence starts
function recase(text, kind, ctx) {
  let out = "";
  for (const ch of text) {
    const letter = /\p{L}/u.test(ch);
    let c = ch;
    if (kind === "upper") c = ch.toUpperCase();
    else if (kind === "lower") c = ch.toLowerCase();
    else if (kind === "toggle") c = ch === ch.toUpperCase() ? ch.toLowerCase() : ch.toUpperCase();
    else if (kind === "title") c = letter ? (/[\p{L}\p{N}'’]/u.test(ctx.prev) ? ch.toLowerCase() : ch.toUpperCase()) : ch;
    else if (kind === "sentence") {
      if (letter) { c = ctx.start ? ch.toUpperCase() : ch.toLowerCase(); ctx.start = false; } else if (/[.!?]/.test(ch)) ctx.start = true;
    }
    ctx.prev = ch;
    out += c;
  }
  return out;
}

// The range a case change applies to: the selection, else the word at the cursor
function caseRange(state) {
  const { from, to, empty, $from } = state.selection;
  if (!empty) return { from, to };
  const block = $from.parent;
  if (!block.isTextblock) return null;
  let start = $from.pos, end = $from.pos;
  const charAt = (pos) => state.doc.textBetween(pos, pos + 1, "", "￼");
  while (start > $from.start() && /[\p{L}\p{N}'’-]/u.test(charAt(start - 1))) start--;
  while (end < $from.end() && /[\p{L}\p{N}'’-]/u.test(charAt(end))) end++;
  return start < end ? { from: start, to: end } : null;
}

export function changeCase(kind) {
  return (state, dispatch) => {
    const range = caseRange(state);
    if (!range) return false;
    if (!dispatch) return true;
    const { from, to } = range;
    const segments = [];
    state.doc.nodesBetween(from, to, (node, pos) => {
      if (node.isText) segments.push({ from: Math.max(from, pos), to: Math.min(to, pos + node.nodeSize), node, pos });
      return true;
    });
    // A sentence starts where the block does, or after . ! ? (and spaces)
    const $f = state.doc.resolve(from);
    const before = $f.parent.isTextblock ? state.doc.textBetween($f.start(), from, " ", " ") : "";
    const ctx = { prev: before.slice(-1) || " ", start: /(^|[.!?]\s*)$/.test(before.replace(/\s+$/, " ")) || !before.trim() };
    const tr = state.tr;
    const changes = segments.map((s) => {
      const text = s.node.text.slice(s.from - s.pos, s.to - s.pos);
      return { ...s, text: recase(text, kind, ctx), old: text };
    });
    for (const c of changes.reverse()) {
      if (c.text !== c.old) tr.replaceWith(c.from, c.to, state.schema.text(c.text, c.node.marks));
    }
    if (!tr.docChanged) return false;
    dispatch(tr.scrollIntoView());
    return true;
  };
}

// ⇧F3: UPPERCASE, then lowercase, then Capitalize Each Word, round again
export function cycleCase(state, dispatch) {
  const range = caseRange(state);
  if (!range) return false;
  const text = state.doc.textBetween(range.from, range.to, " ", "");
  const kind = text === text.toUpperCase() && text !== text.toLowerCase() ? "lower"
    : text === text.toLowerCase() ? "title" : "upper";
  return changeCase(kind)(state, dispatch);
}

// The Format Painter's load: the character formatting where the selection starts, and its paragraph
// style (Normal, Heading 1…)
export function captureFormat(state) {
  const { from, empty, $from } = state.selection;
  const node = empty ? null : state.doc.nodeAt(from);
  const marks = (empty ? (state.storedMarks || $from.marks()) : (node && node.isText ? node.marks : $from.marks()))
    .filter((m) => FORMAT_MARKS.has(m.type.name));
  return { marks, style: cmd.currentStyle(state) };
}

// Paint: on a selection, its character formatting becomes the carried one; on a click (no
// selection), the paragraph takes the carried paragraph style
export function applyFormat(fmt, state, dispatch) {
  const { from, to, empty } = state.selection;
  if (empty) {
    const style = cmd.styles.find((s) => s.id === fmt.style);
    return style ? style.run(state, dispatch) : false;
  }
  const tr = state.tr;
  for (const name of FORMAT_MARKS) if (state.schema.marks[name]) tr.removeMark(from, to, state.schema.marks[name]);
  for (const m of fmt.marks) tr.addMark(from, to, m);
  dispatch(tr);
  return true;
}
