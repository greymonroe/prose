// A manuscript's cover letter (File ▸ Cover Letter…): a document of its own beside the manuscript,
// in the Cover Letter template (its letterhead your details, its date the day's). Its opening names
// the manuscript, the article type and the journal in fields that follow the manuscript (to another
// journal, a new title); its paragraphs start from what the journal asks a letter to cover
// (journals.py COVER_LETTER), highlighted to rewrite; the suggested and excluded reviewers go in it
// where the journal takes them in the letter. (Browser-free: the tests import it.)

import { schema } from "./schema.js";

const N = schema.nodes, M = schema.marks;
export const MANUSCRIPT = "@manuscript";   // (a field's source: the linked manuscript)
const t = (s, marks) => schema.text(s, marks);
const field = (name, text) => N.value.create({ source: MANUSCRIPT, name, text: text || "…" });
const todo = () => [M.highlight.create({ color: "yellow" })];
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const SUGGESTED = "Suggested reviewers", EXCLUDED = "Reviewers to exclude";

// The fields' values from the manuscript: its title, its journal's name, its article type there
export function fieldValues({ title = "", journal = null } = {}) {
  const type = ((journal && journal.cover_letter && journal.cover_letter.type) || "Article").toLowerCase();
  // (the type with its "a" or "an", so a move to another journal gets both right)
  return { title: (title || "").trim() || "Untitled manuscript", journal: journal ? journal.name : "the journal",
    type: `${/^[aeiou]/i.test(type) ? "an" : "a"} ${type}` };
}

// Whether the letter takes the reviewers: {suggested, excluded}
export function reviewersInLetter(mode) {
  return { suggested: mode === "letter" || mode == null, excluded: mode === "letter" || mode === "excluded" || mode == null };
}

// The reviewers' paragraphs: a heading and a list for each kind the letter takes (with someone in it)
export function reviewerBlocks(reviewers = {}, mode = null, force = false) {
  const take = force ? { suggested: true, excluded: true } : reviewersInLetter(mode);
  const out = [];
  const item = (text) => N.list_item.create(null, N.paragraph.create(null, text ? t(text) : null));
  const line = (r, extra) => [r.name, r.institution].filter(Boolean).join(", ") + (r.email ? ` (${r.email})` : "") + (extra ? `: ${extra}` : "");
  const sug = (reviewers.suggested || []).filter((r) => r.name && r.name.trim());
  const exc = (reviewers.excluded || []).filter((r) => r.name && r.name.trim());
  if (take.suggested && sug.length) out.push(N.heading.create({ level: 2, unnumbered: true }, t(SUGGESTED)), N.bullet_list.create(null, sug.map((r) => item(line(r, r.expertise)))));
  if (take.excluded && exc.length) out.push(N.heading.create({ level: 2, unnumbered: true }, t(EXCLUDED)), N.bullet_list.create(null, exc.map((r) => item(line(r, r.reason)))));
  return out;
}

// 1. The letter to start from
export function letterDoc({ title = "", journal = null, reviewers = {} } = {}) {
  const v = fieldValues({ title, journal });
  const spec = (journal && journal.cover_letter) || { points: [], reviewers: null };
  const blocks = [
    N.paragraph.create(null, t("Dear Editors,")),
    N.paragraph.create(null, [t("Please consider our manuscript, “"), field("title", v.title), t("”, for publication as "),
      field("type", v.type), t(" in "), field("journal", v.journal), t(".")]),
  ];
  // (what the journal asks the letter to cover: highlighted, to rewrite; its questions asked as they are)
  for (const p of spec.points || []) {
    const q = /^(.*\?)\s*(\(.*\))?$/.exec(p);
    if (q) blocks.push(N.paragraph.create(null, [t(q[1], [M.strong.create()]), t(q[2] ? ` ${q[2]} ` : " "), t("[Your answer.]", todo())]));
    else blocks.push(N.paragraph.create(null, t(`[${cap(p)}.]`, todo())));
  }
  if (!(spec.points || []).length) blocks.push(N.paragraph.create(null, t("[What the work found, why it matters, and why it suits the journal.]", todo())));
  blocks.push(N.paragraph.create(null, t("This manuscript has not been published and is not under consideration elsewhere, and all authors have approved its submission.")));
  blocks.push(...reviewerBlocks(reviewers, spec.reviewers));
  blocks.push(N.paragraph.create(null, t("Thank you for considering our work.")));
  return N.doc.create(null, blocks);
}

// 2. The reviewers' section put in again (Insert ▸ Suggested Reviewers…): in place of the one there,
// else before the last paragraph ("Thank you…"); a transaction, or null when nothing changes
export function withReviewers(state, reviewers, mode, force = false) {
  const doc = state.doc;
  const blocks = reviewerBlocks(reviewers, mode, force);
  let from = null, to = null;
  doc.forEach((n, pos) => {
    if (n.type === N.heading && (n.textContent === SUGGESTED || n.textContent === EXCLUDED)) {
      if (from === null) from = pos;
      to = pos + n.nodeSize;
    } else if (from !== null && to === pos && n.type === N.bullet_list) to = pos + n.nodeSize;
  });
  const tr = state.tr;
  if (from !== null) tr.replaceWith(from, to, blocks);
  else if (blocks.length) {
    const last = doc.lastChild;
    const at = last && /^thank you/i.test(last.textContent) ? doc.content.size - last.nodeSize : doc.content.size;
    tr.insert(at, blocks);
  }
  return tr.docChanged ? tr : null;
}

// What the letter still has to do: its highlighted placeholders ([…])
export function placeholdersLeft(doc) {
  let n = 0;
  doc.descendants((node) => {
    if (node.isText && node.marks.some((m) => m.type === M.highlight) && /^\[.*\]$/.test(node.text.trim())) n++;
    return true;
  });
  return n;
}
