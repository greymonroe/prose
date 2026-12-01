// Front matter that differs between journals, kept in the document whatever the journal:
//
// - A structured abstract (Background / Results / Conclusions): its headings start each paragraph
//   ("Background: …"). A journal that wants them (structure.abstract.headings) gets them added;
//   one that doesn't prints the abstract as one paragraph with the headings left out, and they
//   stay in the document for the next journal.
// - Parts with rules of their own (structure limits): a significance statement of 50 to 120 words,
//   highlights of at most four bullets of 85 characters, an eTOC blurb of 50 words.

import { Fragment } from "prosemirror-model";
import { schema } from "./schema.js";
import { sectionsOf, useOf } from "./structure.js";
import { countWords } from "./wordcount.js";

const N = schema.nodes;
const LABEL = /^\s*([A-Z][A-Za-z][A-Za-z &/-]{1,28}?)\s*:\s*/;   // ("Background: ", "Methods and Results: ")
const words = countWords;   // (as Word Count counts them: wordcount.js)

// The abstract's paragraphs, wherever it is (the box under the title, or an "Abstract" section):
// [{node, pos, label (its heading, or null), cut (how many characters the heading takes)}]
export function abstractParagraphs(doc) {
  const out = [];
  const take = (node, pos) => {
    if (node.type !== N.paragraph || !node.textContent.trim()) return;
    const m = LABEL.exec(node.textContent);
    out.push({ node, pos, label: m ? m[1].trim() : null, cut: m ? m[0].length : 0 });
  };
  let box = false;
  doc.forEach((n, pos) => { if (n.type === N.abstract) { box = box || !!n.textContent.trim(); n.forEach((p, off) => take(p, pos + 1 + off)); } });
  if (box) return out;
  let open = null;
  doc.forEach((n, pos) => {
    if (n.type === N.heading) open = /^\s*(abstract|summary)\s*$/i.test(n.textContent) ? n.attrs.level : (open !== null && n.attrs.level <= open ? null : open);
    else if (open !== null) take(n, pos);
  });
  return out;
}

// A structured abstract: at least two of its paragraphs start with a heading
export function isStructured(paras) {
  return paras.filter((p) => p.label).length >= 2;
}

// What the journal's abstract headings ask of the abstract: {structured, missing: [headings to add],
// extra: [headings it doesn't use], hidden: [headings left out of its pages]}
export function planAbstract(doc, headings) {
  const paras = abstractParagraphs(doc);
  const has = paras.filter((p) => p.label).map((p) => p.label);
  const structured = isStructured(paras);
  if (!headings || !headings.length) return { structured, missing: [], extra: [], hidden: structured ? has : [] };
  const lower = has.map((h) => h.toLowerCase());
  return { structured, missing: headings.filter((h) => !lower.includes(h.toLowerCase())),
    extra: has.filter((h) => !headings.some((x) => x.toLowerCase() === h.toLowerCase())), hidden: [] };
}

// The journal's headings put at the start of the abstract's paragraphs, in order: a paragraph
// without one takes the next heading the abstract lacks; headings left over get a paragraph each
// (to fill in). A transaction, or null when there's an abstract with every heading (or none at all).
export function addAbstractHeadings(state, headings) {
  const paras = abstractParagraphs(state.doc);
  const plan = planAbstract(state.doc, headings);
  if (!paras.length || !plan.missing.length) return null;
  const tr = state.tr;
  const bold = [schema.marks.strong.create()];
  const todo = [...plan.missing];
  const bare = paras.filter((x) => !x.label);
  const used = Math.min(todo.length, bare.length);
  for (let i = used - 1; i >= 0; i -= 1) tr.insert(bare[i].pos + 1, schema.text(`${todo[i]}: `, bold));   // (from the last back: earlier positions stay right)
  const last = paras[paras.length - 1];
  let at = tr.mapping.map(last.pos + last.node.nodeSize);
  for (const h of todo.slice(used)) {
    const node = N.paragraph.create(null, schema.text(`${h}: `, bold));
    tr.insert(at, node);
    at += node.nodeSize;
  }
  return tr.docChanged ? tr : null;
}

// For the pages and exports of a journal with a plain abstract: the paragraphs without their
// headings, as one (ProseMirror paragraph nodes in, the nodes to print out)
export function plainAbstract(paragraphNodes) {
  const paras = paragraphNodes.map((node) => { const m = LABEL.exec(node.textContent); return { node, cut: m ? m[0].length : 0 }; });
  if (paras.filter((p) => p.cut).length < 2) return paragraphNodes;
  let content = null;
  for (const p of paras) {
    const piece = p.node.cut(p.cut).content;
    content = content ? content.append(Fragment.from(schema.text(" "))).append(piece) : piece;
  }
  return [N.paragraph.create(paras[0].node.attrs, content)];
}

// The parts with rules of their own: [{name, pos, text}] for each rule not met. A part's limit
// (structure.js useOf): {words (most), min (fewest words), items (most bullets), chars (most per bullet)}
export function partIssues(doc, spec, journalName) {
  const out = [];
  if (!spec) return out;
  for (const s of sectionsOf(doc)) {
    const use = useOf(spec, s.kind);
    if (!use || use === "unused" || !use.limit) continue;
    const lim = use.limit;
    const items = [];
    let text = "";
    doc.nodesBetween(s.pos + s.node.nodeSize, s.end, (n) => {
      if (n.isTextblock) { const t = n.textContent.trim(); if (t) { items.push(t); text += ` ${t}`; } return false; }
      return true;
    });
    if (!items.length) continue;   // (an empty part is said elsewhere)
    const w = words(text);
    const name = s.name.trim();
    if (lim.min && w < lim.min) out.push({ name, pos: s.pos + 1, text: `${name}: ${w} words; ${journalName} asks for at least ${lim.min}.` });
    if (lim.items && items.length > lim.items) out.push({ name, pos: s.pos + 1, text: `${name}: ${items.length} points; ${journalName} takes up to ${lim.items}.` });
    if (lim.chars) {
      const long = items.filter((t) => t.length > lim.chars);
      if (long.length) out.push({ name, pos: s.pos + 1, text: `${name}: ${long.length === 1 ? "one point is" : `${long.length} points are`} over ${journalName}’s ${lim.chars} characters (“${long[0].slice(0, 40)}…” has ${long[0].length}).` });
    }
  }
  return out;
}
