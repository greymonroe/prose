// Claude and the document: a passage as text Claude can rewrite, and its rewrite back as tracked
// changes by "Claude" (claudepane.js runs it; prose/app/claude.py starts Claude Code).
//
// A passage is the paragraphs (or headings) the selection touches. Each goes to Claude as text with
// its formatting as a few tags (<i>, <b>, <sup>, <sub>, <sc>, <u>) and everything that isn't text
// (citations, cross-references, equations, line breaks) as a numbered placeholder, ⟦1⟧, that
// Claude must keep exactly once and may not invent. So Claude can't add, drop or change a citation:
// a reply that does is refused here, whatever Claude was told. Claude's version comes back as one
// <p> per paragraph, and each paragraph is compared word by word with its original: what's kept
// keeps every mark it had (comments, links, colours), what changed is marked as Claude's insertion
// or deletion, as a co-author's would be.

import { Mark } from "prosemirror-model";
import { schema } from "./schema.js";
import { lcs, inlineNodes } from "./compare.js";

const M = schema.marks;
export const CLAUDE = "Claude";
const TRACK = new Set(["insertion", "deletion", "modification"]);
// Formatting Claude sees and may change, as tags
const TAGS = [["em", "i"], ["strong", "b"], ["superscript", "sup"], ["subscript", "sub"], ["smallcaps", "sc"], ["underline", "u"]];
const TAG_OF = Object.fromEntries(TAGS);
const MARK_OF = Object.fromEntries(TAGS.map(([m, t]) => [t, m]));
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const unesc = (s) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const fmtNames = (marks) => marks.filter((m) => TAG_OF[m.type.name]).map((m) => m.type.name).sort();

// 1. The passage: the textblocks the selection touches, in order ({pos, node}); null when there's
// none, or a reason it can't go to Claude
export function passageOf(state) {
  const { from, to } = state.selection;
  return passageIn(state, from, to);
}

// The textblocks from `from` to `to` (a comment's words: claudepane.js answerComment)
export function passageIn(state, from, to) {
  const blocks = [];
  state.doc.nodesBetween(from, to, (node, pos) => {
    if (node.isTextblock) { blocks.push({ pos, node }); return false; }
    return true;
  });
  if (!blocks.length) {
    const $f = state.doc.resolve(from);
    for (let d = $f.depth; d > 0; d--) if ($f.node(d).isTextblock) { blocks.push({ pos: $f.before(d), node: $f.node(d) }); break; }
  }
  const usable = blocks.filter((b) => b.node.textContent.trim() || b.node.childCount);
  if (!usable.length) return { error: "Select the text for Claude to work on (or put the cursor in a paragraph)" };
  if (usable.some((b) => hasTracked(b.node))) {
    return { error: "This passage has tracked changes: accept or reject them first, so Claude works on one version of it", tracked: usable };
  }
  return { blocks: usable };
}

const hasTracked = (node) => {
  let found = false;
  node.descendants((n) => { if (n.marks.some((m) => TRACK.has(m.type.name))) found = true; return !found; });
  return found || node.marks.some((m) => TRACK.has(m.type.name));
};

// 2. A paragraph as Claude's text; atoms: the placeholders' objects, shared across the passage
export function toMarkup(node, atoms) {
  let out = "";
  let open = [];   // the tags open, outermost first
  const setTags = (want) => {
    let keep = 0;
    while (keep < open.length && keep < want.length && open[keep] === want[keep]) keep++;
    for (let k = open.length - 1; k >= keep; k--) out += `</${open[k]}>`;
    for (let k = keep; k < want.length; k++) out += `<${want[k]}>`;
    open = want.slice();
  };
  node.forEach((child) => {
    const want = TAGS.filter(([m]) => child.marks.some((x) => x.type.name === m)).map(([, t]) => t);
    if (child.isText) { setTags(want); out += esc(child.text); return; }
    setTags([]);
    atoms.push(child);
    out += `⟦${atoms.length}⟧`;
  });
  setTags([]);
  return out;
}

// What Claude sees of each atom, so it can write around it (it gets no say in what it is)
export function atomNote(node, i) {
  const kind = { citation: "a citation", xref: "a cross-reference", math_inline: "an equation", hard_break: "a line break",
    footnote: "a footnote", value: "a number linked to a data file", linecite: "a line reference" }[node.type.name] || "an object";
  const txt = node.type.name === "math_inline" ? node.attrs.tex || node.textContent : node.textContent;
  return `⟦${i}⟧ ${kind}${txt ? `: ${txt.slice(0, 80)}` : ""}`;
}

// 3. Claude's reply: its answer for a comment thread (<reply>), if any, and the rest
export function commentReply(text) {
  const m = /<reply>([\s\S]*?)<\/reply>/i.exec(text || "");
  return m ? { reply: m[1].trim(), rest: (text.slice(0, m.index) + text.slice(m.index + m[0].length)).trim() } : { reply: "", rest: text || "" };
}
export const hasPassage = (text) => /<passage>[\s\S]*?<\/passage>/i.test(text || "");

// The <p> paragraphs in its <passage>, and what it said around them
export function readReply(text) {
  const m = /<passage>([\s\S]*?)<\/passage>/i.exec(text || "");
  if (!m) return { error: "Claude didn't send the passage back", note: (text || "").trim() };
  const paras = [...m[1].matchAll(/<p(?:\s[^>]*)?>([\s\S]*?)<\/p>/gi)].map((x) => x[1].replace(/\s*\n\s*/g, " ").trim());
  const note = (text.slice(0, m.index) + text.slice(m.index + m[0].length)).trim();
  return { paras, note };
}

// A paragraph's text back as inline tokens: [{text, marks}] and [{atom}]; or an error
export function fromMarkup(text, atoms) {
  const toks = [];
  const stack = [];
  const re = /<(\/?)(i|b|sup|sub|sc|u)>|⟦(\d+)⟧|([^<⟦]+|[<⟦])/g;
  let m;
  while ((m = re.exec(text))) {
    if (m[2]) {
      if (m[1]) { const k = stack.lastIndexOf(m[2]); if (k >= 0) stack.splice(k, 1); } else stack.push(m[2]);
    } else if (m[3]) {
      const i = Number(m[3]);
      if (!atoms[i - 1]) return { error: `Claude's version has ⟦${i}⟧, which the passage hasn't` };
      toks.push({ atom: i });
    } else {
      const marks = [...new Set(stack)].map((t) => M[MARK_OF[t]].create());
      toks.push({ text: unesc(m[4]), marks: Mark.setFrom(marks) });
    }
  }
  return { toks };
}

// Every placeholder once in the whole passage; and no citation typed as text
export function checkReply(paras, originals, atoms) {
  if (paras.length !== originals.length) {
    return `Claude sent ${paras.length} paragraph${paras.length === 1 ? "" : "s"} back for ${originals.length}: ask again, keeping the paragraphs as they are`;
  }
  const seen = new Map();
  for (const p of paras) for (const x of p.matchAll(/⟦(\d+)⟧/g)) seen.set(x[1], (seen.get(x[1]) || 0) + 1);
  for (let i = 1; i <= atoms.length; i++) {
    const n = seen.get(String(i)) || 0;
    if (n !== 1) return `Claude's version ${n ? "repeats" : "drops"} ${atomNote(atoms[i - 1], i).replace(/^⟦\d+⟧ /, "")}: nothing was changed`;
  }
  const before = originals.join(" ").replace(/<[^>]+>/g, "");
  const typedCite = /\bet al\.|\(\s*[A-Z][\p{L}'-]+(?:\s+(?:and|&)\s+[A-Z][\p{L}'-]+)?,?\s+(?:19|20)\d\d[a-z]?\s*[;)]|\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]/u;
  for (const p of paras) {
    const hit = typedCite.exec(p.replace(/<[^>]+>/g, ""));
    if (hit && !before.includes(hit[0])) return `Claude's version types a citation (“${hit[0]}”), which it may not add: nothing was changed`;
  }
  return null;
}

// 4. One paragraph's original and Claude's version as one, the changes Claude's.
// next(): the next suggestion id. Returns the node and how many changes it has
export function trackedRewrite(node, toks, atoms, base, { date = new Date().toISOString(), next, author = CLAUDE }) {
  // the original's tokens, with their own marks (kept where the words are)
  const split = (s) => s.match(/\s+|\p{L}+(?:['’]\p{L}+)*|\p{N}+|[^\s\p{L}\p{N}]/gu) || [];
  const keyT = (text, marks) => `${/^\s+$/.test(text) ? " " : text}|${fmtNames(marks).join(",")}`;
  const ta = [];
  let k = base;
  node.forEach((child) => {
    if (child.isText) { for (const s of split(child.text)) ta.push({ key: keyT(s, child.marks), text: s, marks: child.marks }); return; }
    k++;
    ta.push({ key: `⟦${k}⟧`, node: child, marks: child.marks });
  });
  const tb = [];
  for (const t of toks) {
    if (t.atom) { const a = atoms[t.atom - 1]; tb.push({ key: `⟦${t.atom}⟧`, node: a, marks: a.marks }); continue; }
    for (const s of split(t.text)) tb.push({ key: keyT(s, t.marks), text: s, marks: t.marks });
  }
  const pairs = lcs(ta, tb, (x, y) => x.key === y.key);
  if (!pairs) return null;
  const out = [];
  let i = 0, j = 0, run = null, changes = 0;
  const mark = (kind) => M[kind].create({ id: run, author, date });
  const change = (t, kind) => {
    if (run === null) { run = next(); changes++; }
    out.push({ ...t, marks: mark(kind).addToSet(t.marks) });
  };
  for (const [pi, pj] of [...pairs, [ta.length, tb.length]]) {
    while (i < pi) change(ta[i++], "deletion");
    while (j < pj) change(tb[j++], "insertion");
    if (pi < ta.length) { out.push(ta[pi]); run = null; i++; j++; }
  }
  return { node: node.type.create(node.attrs, inlineNodes(out), node.marks), changes };
}

// 5. The whole round: the passage's blocks and Claude's reply → [{pos, node}] to put in their
// place, or an error. base atoms are numbered across the passage, in order
export function rewritePassage(blocks, replyText, { date, next }) {
  const atoms = [];
  const originals = blocks.map((b) => toMarkup(b.node, atoms));
  const { paras, note, error } = readReply(replyText);
  if (error) return { error, note };
  const bad = checkReply(paras, originals, atoms);
  if (bad) return { error: bad, note };
  const out = [];
  let base = 0, changes = 0;
  for (let n = 0; n < blocks.length; n++) {
    const got = fromMarkup(paras[n], atoms);
    if (got.error) return { error: got.error, note };
    const r = trackedRewrite(blocks[n].node, got.toks, atoms, base, { date, next });
    if (!r) return { error: "That passage is too long to compare word by word: select less of it", note };
    let a = 0; blocks[n].node.forEach((c) => { if (!c.isText) a++; });
    base += a;
    changes += r.changes;
    out.push({ pos: blocks[n].pos, old: blocks[n].node, node: r.node });
  }
  return { blocks: out, changes, note };
}

// The prompt's passage: each paragraph as Claude sees it, and what its placeholders are
export function passageForClaude(blocks) {
  const atoms = [];
  const paras = blocks.map((b) => ({ kind: b.node.type.name === "heading" ? "heading" : "paragraph", text: toMarkup(b.node, atoms) }));
  return { paras, atoms: atoms.map((a, i) => atomNote(a, i + 1)) };
}

// The paragraphs around the passage, as plain text (for Claude to read, not to change)
export function contextAround(state, blocks, n = 2) {
  const all = [];
  state.doc.descendants((node, pos) => { if (node.isTextblock) { all.push({ pos, text: node.textContent }); return false; } return true; });
  const first = all.findIndex((b) => b.pos === blocks[0].pos);
  const last = all.findIndex((b) => b.pos === blocks[blocks.length - 1].pos);
  return {
    before: first > 0 ? all.slice(Math.max(0, first - n), first).map((b) => b.text).filter(Boolean) : [],
    after: last >= 0 ? all.slice(last + 1, last + 1 + n).map((b) => b.text).filter(Boolean) : [],
  };
}
