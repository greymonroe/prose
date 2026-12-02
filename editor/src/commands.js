// Editing commands: character formatting, styles, lists, and inserting figures, tables,
// equations, footnotes, page breaks, landscape sections, citations and cross-references.

import { toggleMark, setBlockType, wrapIn, lift } from "prosemirror-commands";
import { wrapInList, liftListItem, sinkListItem } from "prosemirror-schema-list";
import { NodeSelection, TextSelection } from "prosemirror-state";
import { Fragment } from "prosemirror-model";
import { closeHistory } from "prosemirror-history";
import { schema, newId } from "./schema.js";

const N = schema.nodes, M = schema.marks;

// 1. Character formatting
export const format = {
  bold: toggleMark(M.strong),
  italic: toggleMark(M.em),
  underline: toggleMark(M.underline),
  strike: toggleMark(M.strikeout),
  superscript: toggleMark(M.superscript),
  subscript: toggleMark(M.subscript),
  smallcaps: toggleMark(M.smallcaps),
  caps: toggleMark(M.caps),
  code: toggleMark(M.code),
};

// The highlighter and font colour (Home ▸ Font, the mini toolbar; colors.js): the selection given the
// colour (null: none), or with nothing selected, the text typed next
export function setColorMark(type, attrs) {
  return (state, dispatch) => {
    const { from, to, empty } = state.selection;
    if (dispatch) {
      const tr = state.tr;
      if (empty) {
        tr.removeStoredMark(type);
        if (attrs) tr.addStoredMark(type.create(attrs));
      } else {
        tr.removeMark(from, to, type);
        if (attrs) tr.addMark(from, to, type.create(attrs));
      }
      dispatch(tr);
    }
    return true;
  };
}
export const setHighlight = (color) => setColorMark(M.highlight, color ? { color } : null);
export const setFontColor = (color) => setColorMark(M.color, color ? { color } : null);

// The colour the selection has (all of it), or null
export function markColor(state, type) {
  const { from, to, empty, $from } = state.selection;
  if (empty) { const m = type.isInSet(state.storedMarks || $from.marks()); return m ? m.attrs.color : null; }
  let color, mixed = false;
  state.doc.nodesBetween(from, to, (n) => {
    if (!n.isText) return true;
    const m = type.isInSet(n.marks), c = m ? m.attrs.color : null;
    if (color === undefined) color = c; else if (c !== color) mixed = true;
    return true;
  });
  return mixed ? null : color || null;
}

// The eraser and ⌃Space: back to the paragraph's own look. As in Word, highlights stay (they're
// taken off with the highlighter's No Color, or Check for Submission's Remove)
const FORMATTING = ["strong", "em", "underline", "strikeout", "superscript", "subscript", "smallcaps", "caps", "code", "link", "font", "size", "color"];

export function clearFormatting(state, dispatch) {
  const { from, to, empty } = state.selection;
  if (empty) return false;
  if (dispatch) {
    const tr = state.tr;
    for (const name of FORMATTING) tr.removeMark(from, to, M[name]);
    dispatch(tr);
  }
  return true;
}

// ⌘-click: the sentence clicked in, and the space after it (as Word selects it). Sentences end at
// . ! or ? before a space; not after "Fig.", "e.g.", "et al." and the like, or an initial ("A. Smith")
const ABBREV = /(?:\b(?:Figs?|Eqs?|Refs?|Tabs?|Suppl|Ext|al|e\.g|i\.e|cf|vs|ca|approx|resp|Dr|Mrs?|Ms|Prof|St|Nos?|Vol|pp|spp?|var|subsp|cv|Inc|Ltd|Co|Corp)\.|\b[A-Z]\.)\s*$/;
export function sentenceAt(state, pos) {
  const $pos = state.doc.resolve(pos);
  const block = $pos.parent;
  if (!block.isTextblock) return null;
  const start = $pos.start();
  const text = block.textBetween(0, block.content.size, null, "\uFFFC");
  if (!text.trim()) return null;
  let parts = [];
  if (typeof Intl !== "undefined" && Intl.Segmenter) {
    for (const seg of new Intl.Segmenter("en", { granularity: "sentence" }).segment(text)) parts.push([seg.index, seg.index + seg.segment.length]);
  } else {
    const re = /[^.!?]*(?:[.!?]+["”’)\]]*\s+|$)/g;
    let m;
    while ((m = re.exec(text)) && m[0]) parts.push([m.index, m.index + m[0].length]);
  }
  // (joined again where a "sentence" only ended at an abbreviation)
  const merged = [];
  for (const p of parts) {
    const prev = merged[merged.length - 1];
    if (prev && ABBREV.test(text.slice(prev[0], prev[1]))) prev[1] = p[1];
    else merged.push([...p]);
  }
  const at = pos - start;
  const s = merged.find(([a, b]) => at >= a && at < b) || merged[merged.length - 1];
  return TextSelection.create(state.doc, start + s[0], start + s[1]);
}

export function markActive(state, type) {
  const { from, $from, to, empty } = state.selection;
  if (empty) return !!type.isInSet(state.storedMarks || $from.marks());
  return state.doc.rangeHasMark(from, to, type);
}

// 2. Styles (Word's style gallery)
function setTitle(state, dispatch) {
  const first = state.doc.firstChild;
  if (first.type === N.title) {
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, 1)).scrollIntoView());
    return true;
  }
  const { $from } = state.selection;
  if (dispatch) {
    const tr = state.tr;
    if ($from.depth >= 1 && $from.index(0) === 0 && $from.parent.isTextblock && $from.parent.type !== N.title) {
      tr.setNodeMarkup($from.before(1), N.title);   // the first paragraph becomes the title
    } else {
      tr.insert(0, N.title.create());
      tr.setSelection(TextSelection.create(tr.doc, 1));
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
}

function toggleQuote(state, dispatch) {
  const { $from } = state.selection;
  for (let d = $from.depth; d > 0; d--) if ($from.node(d).type === N.blockquote) return lift(state, dispatch);
  return wrapIn(N.blockquote)(state, dispatch);
}

export const styles = [
  { id: "normal", name: "Normal", run: setBlockType(N.paragraph) },
  { id: "title", name: "Title", run: setTitle },
  { id: "h1", name: "Heading 1", run: setBlockType(N.heading, { level: 1 }) },
  { id: "h2", name: "Heading 2", run: setBlockType(N.heading, { level: 2 }) },
  { id: "h3", name: "Heading 3", run: setBlockType(N.heading, { level: 3 }) },
  { id: "quote", name: "Quote", run: toggleQuote },
];

export function currentStyle(state) {
  const { $from } = state.selection;
  const p = $from.parent;
  if (p.type === N.title) return "title";
  if (p.type === N.heading) return `h${p.attrs.level}`;
  for (let d = $from.depth; d > 0; d--) if ($from.node(d).type === N.blockquote) return "quote";
  if (p.type === N.figcaption || p.type === N.table_caption) return "caption";
  for (let d = $from.depth; d > 0; d--) if ($from.node(d).type === N.abstract) return "abstract";
  return "normal";
}

// 3. Lists
function inList(state, type) {
  const { $from } = state.selection;
  for (let d = $from.depth; d > 0; d--) if ($from.node(d).type === type) return true;
  return false;
}

export const lists = {
  bullets: (state, dispatch) => (inList(state, N.bullet_list) ? liftListItem(N.list_item)(state, dispatch) : wrapInList(N.bullet_list)(state, dispatch)),
  numbers: (state, dispatch) => (inList(state, N.ordered_list) ? liftListItem(N.list_item)(state, dispatch) : wrapInList(N.ordered_list)(state, dispatch)),
  indent: sinkListItem(N.list_item),
  outdent: liftListItem(N.list_item),
};

// 4. Inserting things
// (selectInside: where the cursor goes, from the block's start; selectLength: that many characters
// selected from there, a placeholder that typing replaces)
function insertBlock(state, dispatch, node, selectInside = null, selectLength = 0) {
  const { $from } = state.selection;
  if (!dispatch) return true;
  let tr = state.tr;
  const parent = $from.parent;
  let pos;
  if (parent.type === N.paragraph && parent.content.size === 0 && $from.depth >= 1
      && $from.node($from.depth - 1).canReplaceWith($from.index($from.depth - 1), $from.index($from.depth - 1) + 1, node.type)) {
    // An empty paragraph is replaced
    pos = $from.before($from.depth);
    tr = tr.replaceWith(pos, pos + parent.nodeSize, node);
  } else {
    // After the innermost block whose container may hold this kind of block next to it
    // (never inside a table, a figure's caption, the title or the abstract)
    let depth = $from.depth;
    if (state.selection instanceof NodeSelection) depth = $from.depth + 1;
    pos = state.doc.content.size;
    for (let d = Math.min(depth, $from.depth + 1); d >= 1; d--) {
      const container = $from.node(d - 1);
      const index = $from.index(d - 1) + 1;
      if (container.canReplaceWith(index, index, node.type) && container.type !== N.title && container.type !== N.abstract) {
        pos = d <= $from.depth ? $from.after(d) : state.selection.to;
        break;
      }
    }
    tr = tr.insert(pos, node);
  }
  if (selectInside != null && selectLength) tr.setSelection(TextSelection.create(tr.doc, pos + selectInside, pos + selectInside + selectLength));
  else if (selectInside != null) tr.setSelection(TextSelection.near(tr.doc.resolve(pos + selectInside)));
  else if (node.isAtom) tr.setSelection(NodeSelection.create(tr.doc, pos));
  dispatch(tr.scrollIntoView());
  return true;
}

// A figure with its legend, the legend's placeholder selected: typing writes the legend
export const FIGURE_PLACEHOLDER = "Figure caption.";
const TABLE_PLACEHOLDER = "Table caption.";

export function insertFigure(info) {
  return (state, dispatch) => {
    const caption = N.figcaption.create(null, schema.text(FIGURE_PLACEHOLDER));
    const node = N.figure.create({ id: newId("fig"), asset: info.asset, page: info.page || 1, width: info.width, height: info.height,
      original: info.original || "", cropTop: info.crop_top || 0, cropBottom: info.crop_bottom || 0, autocrop: true,
      pageId: info.pageId || "", sourceSig: info.sourceSig || "" }, caption);
    return insertBlock(state, dispatch, node, 2, FIGURE_PLACEHOLDER.length);
  };
}

// Insert ▸ Code Box: the paragraphs selected become one code box (their lines kept); an empty
// paragraph becomes one; else an empty one after the cursor's paragraph
export function insertCodeBox(state, dispatch) {
  const { $from, $to, empty } = state.selection;
  if ($from.parent.type === N.code_block) return false;
  if (!dispatch) return true;
  const tr = state.tr;
  if (!empty && $from.depth >= 1) {
    const lines = [];
    let start = null, end = null;
    state.doc.nodesBetween($from.pos, $to.pos, (n, pos) => {
      if (n.type === N.paragraph && state.doc.resolve(pos).depth === $from.depth - 1) {
        lines.push(n.textContent);
        if (start === null) start = pos;
        end = pos + n.nodeSize;
        return false;
      }
      return true;
    });
    if (start !== null) {
      const text = lines.join("\n");
      tr.replaceWith(start, end, N.code_block.create(null, text ? schema.text(text) : null));
      tr.setSelection(TextSelection.create(tr.doc, start + 1 + text.length));
      dispatch(tr.scrollIntoView());
      return true;
    }
  }
  if ($from.parent.type === N.paragraph && !$from.parent.content.size) {
    tr.setBlockType($from.before(), $from.after(), N.code_block);
  } else {
    const after = $from.after($from.depth);
    tr.insert(after, N.code_block.create());
    tr.setSelection(TextSelection.create(tr.doc, after + 1));
  }
  dispatch(tr.scrollIntoView());
  return true;
}

// Code ▸ Remove Box: the code box the cursor is in back into ordinary paragraphs, one a line, its
// comments kept on their words; the cursor where it was
export function removeCodeBox(state, dispatch) {
  const { $from } = state.selection;
  let d = $from.depth;
  while (d > 0 && $from.node(d).type !== N.code_block) d--;
  if (!d) return false;
  if (!dispatch) return true;
  const box = $from.node(d), pos = $from.before(d), text = box.textContent, at = $from.pos - (pos + 1);
  const paras = [];
  let start = 0, cursor = pos + 1;
  for (const line of text.split("\n")) {
    const end = start + line.length;
    if (at >= start && at <= end) cursor = pos + 1 + paras.length + at;   // (each line before it: its paragraph's start and end)
    paras.push(N.paragraph.create(null, box.content.cut(start, end)));
    start = end + 1;
  }
  const tr = state.tr.replaceWith(pos, pos + box.nodeSize, paras);
  tr.setSelection(TextSelection.create(tr.doc, Math.min(cursor, tr.doc.content.size)));
  dispatch(tr.scrollIntoView());
  return true;
}

export function insertTable(rows = 3, cols = 3) {
  return (state, dispatch) => {
    const cell = (header) => (header ? N.table_header : N.table_cell).create(null, N.paragraph.create());
    const rowsNodes = Array.from({ length: rows }, (_, r) => N.table_row.create(null, Array.from({ length: cols }, () => cell(r === 0))));
    const node = N.table_figure.create({ id: newId("tbl") }, [N.table_caption.create(null, schema.text(TABLE_PLACEHOLDER)), N.table.create(null, rowsNodes)]);
    return insertBlock(state, dispatch, node, 2, TABLE_PLACEHOLDER.length);
  };
}

// A table made from a file's rows (datalinks.js), its caption selected: typing writes it
export function insertMadeTable(node) {
  return (state, dispatch) => insertBlock(state, dispatch, node, 2, node.firstChild.content.size);
}

// An inline item (equation, footnote, citation, cross-reference) at the cursor. With a whole
// block selected (a figure, an equation), it goes in a new paragraph after that block instead.
function placeInline(state, node, select) {
  const { selection } = state;
  let tr = state.tr, at;
  if ((selection instanceof NodeSelection && selection.node.isBlock) || !selection.$from.parent.inlineContent) {
    const pos = selection instanceof NodeSelection ? selection.to : selection.from;
    tr = tr.insert(pos, N.paragraph.create(null, node));
    at = pos + 1;
  } else {
    at = selection.from;
    tr = tr.replaceSelectionWith(node);
  }
  if (select) tr.setSelection(NodeSelection.create(tr.doc, at));
  else tr.setSelection(TextSelection.create(tr.doc, at + node.nodeSize));
  return tr.scrollIntoView();
}

export function insertMathInline(tex = "x") {
  return (state, dispatch) => {
    if (dispatch) dispatch(placeInline(state, N.math_inline.create({ tex }), true));
    return true;
  };
}

export function insertMathDisplay(tex = "x = y") {
  return (state, dispatch) => insertBlock(state, dispatch, N.math_display.create({ tex, id: newId("eq") }));
}

// The Equation tab's Inline and Numbered: an equation in the text taken out onto its own numbered
// line (the text either side stays in its paragraph), or a numbered one put into a paragraph of its
// own in the text (as Word's Change to Inline). The equation stays selected.
export function equationKind(pos, display) {
  return (state, dispatch) => {
    const node = state.doc.nodeAt(pos);
    if (!node) return false;
    if (display && node.type === N.math_inline) {
      const $p = state.doc.resolve(pos);
      const para = $p.parent, off = $p.parentOffset;
      const head = para.cut(0, off), tail = para.cut(off + node.nodeSize);
      const block = N.math_display.create({ tex: node.attrs.tex, id: newId("eq") });
      const parts = [...(head.content.size ? [head] : []), block, ...(tail.content.size ? [tail] : [])];
      const $b = state.doc.resolve($p.before());
      if (!$b.parent.canReplace($b.index(), $b.index() + 1, Fragment.from(parts))) return false;
      if (dispatch) {
        const tr = state.tr.replaceWith($p.before(), $p.after(), parts);
        const at = $p.before() + (head.content.size ? head.nodeSize : 0);
        dispatch(tr.setSelection(NodeSelection.create(tr.doc, at)).scrollIntoView());
      }
      return true;
    }
    if (!display && node.type === N.math_display) {
      const para = N.paragraph.create(null, N.math_inline.create({ tex: node.attrs.tex }));
      const $p = state.doc.resolve(pos);
      if (!$p.parent.canReplace($p.index(), $p.index() + 1, Fragment.from(para))) return false;
      if (dispatch) {
        const tr = state.tr.replaceWith(pos, pos + node.nodeSize, para);
        dispatch(tr.setSelection(NodeSelection.create(tr.doc, pos + 1)).scrollIntoView());
      }
      return true;
    }
    return false;
  };
}

// The table the selection is in (with its caption): its position and node, or null
export function tableAt(state) {
  const sel = state.selection;
  if (sel.node && sel.node.type === N.table_figure) return { pos: sel.from, node: sel.node };
  const $f = sel.$from;
  for (let d = $f.depth; d > 0; d--) if ($f.node(d).type === N.table_figure) return { pos: $f.before(d), node: $f.node(d) };
  return null;
}

// The Table tab's Delete Table: the table and its caption
export function deleteTableFigure(state, dispatch) {
  const t = tableAt(state);
  if (!t) return false;
  if (dispatch) dispatch(state.tr.delete(t.pos, t.pos + t.node.nodeSize).scrollIntoView());
  return true;
}

// Is the table's first row a header row (lit on the Table tab)?
export function headerRowOn(state) {
  const t = tableAt(state);
  const table = t && t.node.lastChild;
  const row = table && table.firstChild;
  if (!row || !row.childCount) return false;
  let all = true;
  row.forEach((cell) => { if (cell.type !== N.table_header) all = false; });
  return all;
}

export function insertFootnote(state, dispatch) {
  if (dispatch) dispatch(placeInline(state, N.footnote.create(), true));
  return true;
}

// Insert ▸ Table of Contents / List of Figures / List of Tables
export function insertToc(kind = "contents") {
  return (state, dispatch) => insertBlock(state, dispatch, N.toc.create({ kind }));
}

// Whether the document has one (its References button lit), and the button again taking it out
export function hasToc(state, kind) {
  let found = false;
  state.doc.descendants((n) => { if (n.type === N.toc && n.attrs.kind === kind) found = true; return !found && !n.isTextblock; });
  return found;
}

export function toggleToc(kind = "contents") {
  return (state, dispatch) => {
    if (!hasToc(state, kind)) return insertToc(kind)(state, dispatch);
    if (dispatch) {
      const at = [];
      state.doc.descendants((n, pos) => { if (n.type === N.toc && n.attrs.kind === kind) at.push([pos, n.nodeSize]); return !n.isTextblock; });
      const tr = state.tr;
      for (const [pos, size] of at.reverse()) tr.delete(pos, pos + size);
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

export function insertPageBreak(state, dispatch) {
  return insertBlock(state, dispatch, N.page_break.create());
}

export function insertLandscape(state, dispatch) {
  const { $from, $to } = state.selection;
  const range = $from.blockRange($to);
  if (range && dispatch) {
    // The selected blocks go onto a landscape page
    const tr = state.tr.wrap(range, [{ type: N.landscape }]);
    dispatch(tr.scrollIntoView());
    return true;
  }
  return insertBlock(state, dispatch, N.landscape.create(null, N.paragraph.create()), 2);
}

export function insertAbstract(state, dispatch) {
  let found = -1;
  state.doc.forEach((n, off) => { if (n.type === N.abstract) found = off; });
  if (dispatch) {
    const tr = state.tr;
    if (found >= 0) {
      tr.setSelection(TextSelection.near(tr.doc.resolve(found + 2)));
    } else {
      const at = state.doc.firstChild.type === N.title ? state.doc.firstChild.nodeSize : 0;
      tr.insert(at, N.abstract.create(null, N.paragraph.create()));
      tr.setSelection(TextSelection.near(tr.doc.resolve(at + 2)));
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
}

export function insertInline(node) {
  return (state, dispatch) => {
    if (dispatch) dispatch(placeInline(state, node, false));
    return true;
  };
}

// The stretch of one link around a position: {from, to, href}, or null
export function linkRange(state, pos) {
  const $p = state.doc.resolve(pos);
  if (!$p.parent.inlineContent) return null;
  const isLink = (m) => m.type === M.link;
  const mark = ($p.nodeAfter && $p.nodeAfter.marks.find(isLink)) || ($p.nodeBefore && $p.nodeBefore.marks.find(isLink));
  if (!mark) return null;
  let from = null, to = null, found = null;
  $p.parent.forEach((child, offset) => {
    if (found) return;
    const start = $p.start() + offset, end = start + child.nodeSize;
    if (mark.isInSet(child.marks)) {
      if (from === null) from = start;
      to = end;
    } else {
      if (from !== null && from <= pos && pos <= to) found = { from, to };
      from = null;
    }
  });
  if (!found && from !== null && from <= pos && pos <= to) found = { from, to };
  return found ? { ...found, href: mark.attrs.href } : null;
}

export function setLink(href) {
  return (state, dispatch) => {
    const { from, to, empty } = state.selection;
    if (dispatch) {
      const tr = state.tr;
      if (empty) {
        tr.insert(from, schema.text(href, [M.link.create({ href })]));
      } else if (href) {
        tr.addMark(from, to, M.link.create({ href }));
      } else {
        tr.removeMark(from, to, M.link);
      }
      dispatch(tr);
    }
    return true;
  };
}

// ---------------------------------------------------------------------------------------------
// Sections, as Word's Navigation pane moves them: a heading with everything under it, up to the
// next heading of its level or above (in the same container)
export function sectionRange(doc, pos) {
  const node = doc.nodeAt(pos);
  if (!node) return null;
  if (node.type !== N.heading) return { from: pos, to: pos + node.nodeSize };
  const $p = doc.resolve(pos);
  const parent = $p.parent;
  let to = $p.end();
  let p = pos + node.nodeSize;
  for (let i = $p.index() + 1; i < parent.childCount; i++) {
    const c = parent.child(i);
    if (c.type === N.heading && c.attrs.level <= node.attrs.level) { to = p; break; }
    p += c.nodeSize;
  }
  return { from: pos, to };
}

// Move the blocks from..to to target (a position between blocks; one inside them does nothing):
// one change, which Track Changes records and Undo takes back
export function moveBlocks(from, to, target) {
  return (state, dispatch) => {
    if (target >= from && target <= to) return false;
    const $t = state.doc.resolve(target);
    if ($t.parent.inlineContent) return false;
    if (dispatch) {
      const content = state.doc.slice(from, to).content;
      const tr = state.tr.delete(from, to);
      const at = tr.mapping.map(target);
      tr.insert(at, content);
      tr.setSelection(TextSelection.near(tr.doc.resolve(Math.min(at + 1, tr.doc.content.size))));
      dispatch(closeHistory(tr).scrollIntoView());   // (its own Undo, however soon after another change)
    }
    return true;
  };
}

// The sections either side of a heading's at its own level, in its parent section: where Move Up
// and Move Down take it (null at the start or end of its parent section)
function siblingSections(doc, pos) {
  const node = doc.nodeAt(pos);
  if (!node || node.type !== N.heading) return { before: null, after: null };
  const { to } = sectionRange(doc, pos);
  const $p = doc.resolve(pos);
  const parent = $p.parent, start = $p.start();
  let before = null;
  let p = start;
  for (let i = 0; i < $p.index(); i++) {
    const c = parent.child(i);
    if (c.type === N.heading && c.attrs.level <= node.attrs.level) before = c.attrs.level === node.attrs.level ? p : null;
    p += c.nodeSize;
  }
  const next = doc.nodeAt(to);
  const after = next && next.type === N.heading && next.attrs.level === node.attrs.level ? sectionRange(doc, to).to : null;
  return { before, after };
}

export function moveSection(pos, dir) {
  return (state, dispatch) => {
    const range = sectionRange(state.doc, pos);
    if (!range) return false;
    const { before, after } = siblingSections(state.doc, pos);
    const target = dir < 0 ? before : after;
    return target === null ? false : moveBlocks(range.from, range.to, target)(state, dispatch);
  };
}

// Promote (-1) or demote (+1) a heading with the headings under it; nothing if one would leave
// Heading 1–3
export function shiftSection(pos, delta) {
  return (state, dispatch) => {
    const range = sectionRange(state.doc, pos);
    if (!range || state.doc.nodeAt(pos).type !== N.heading) return false;
    const tr = state.tr;
    let ok = true;
    state.doc.nodesBetween(range.from, range.to, (n, p) => {
      if (n.type === N.heading) {
        const level = n.attrs.level + delta;
        if (level < 1 || level > 3) ok = false;
        else tr.setNodeMarkup(p, null, { ...n.attrs, level });
      }
      return n.type !== N.heading && !n.isTextblock;
    });
    if (!ok || !tr.docChanged) return false;
    if (dispatch) dispatch(closeHistory(tr));
    return true;
  };
}

export function selectSection(pos) {
  return (state, dispatch) => {
    const range = sectionRange(state.doc, pos);
    if (!range) return false;
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.between(state.doc.resolve(range.from + 1), state.doc.resolve(range.to - 1))).scrollIntoView());
    return true;
  };
}

export function deleteSection(pos) {
  return (state, dispatch) => {
    const range = sectionRange(state.doc, pos);
    if (!range) return false;
    if (dispatch) {
      // (the document keeps one paragraph at least)
      let others = 0;
      state.doc.forEach((c, offset) => { if (c.type.spec.group === "block" && (offset < range.from || offset >= range.to)) others++; });
      const tr = others ? state.tr.delete(range.from, range.to) : state.tr.replaceWith(range.from, range.to, N.paragraph.create());
      dispatch(closeHistory(tr).scrollIntoView());
    }
    return true;
  };
}

// ---------------------------------------------------------------------------------------------
// Alignment (Home ▸ Paragraph, ⌘L ⌘E ⌘R ⌘J): the paragraphs and headings in the selection;
// the document's own alignment (justified, or left with Layout ▸ Justify Text off) is kept as no
// alignment of their own
export function setAlign(value, documentAlign = "justify") {
  return (state, dispatch) => {
    const { from, to } = state.selection;
    const tr = state.tr;
    state.doc.nodesBetween(from, to, (n, pos) => {
      if (n.isTextblock && "align" in n.attrs) {
        const align = value === documentAlign ? null : value;
        if (n.attrs.align !== align) tr.setNodeMarkup(pos, null, { ...n.attrs, align });
        return false;
      }
      return true;
    });
    if (!tr.docChanged) return false;
    if (dispatch) dispatch(tr);
    return true;
  };
}

// The alignment where the selection starts (its own, else the document's)
export function currentAlign(state, documentAlign = "justify") {
  const { $from } = state.selection;
  for (let d = $from.depth; d >= 0; d--) {
    const n = $from.node(d);
    if (n.isTextblock) return ("align" in n.attrs && n.attrs.align) || documentAlign;
  }
  return documentAlign;
}
