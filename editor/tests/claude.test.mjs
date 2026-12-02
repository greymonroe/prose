// Claude's rewrite of a passage as tracked changes (claude.js): citations kept as they are, the
// marks of the words kept, accepting every change gives Claude's version and rejecting the original
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { suggestChanges } from "@handlewithcare/prosemirror-suggest-changes";
import { acceptAll as applySuggestions, rejectAll as revertSuggestions } from "../src/track.js";
import { schema } from "../src/schema.js";
import { passageOf, passageForClaude, rewritePassage, toMarkup, readReply } from "../src/claude.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const cite = (...keys) => N.citation.create({ keys });
const doc = (...blocks) => N.doc.create(null, blocks);
const para = (...kids) => N.paragraph.create(null, kids);

const original = doc(
  para(t("Mutation rates are "), t("very", [M.em.create()]), t(" variable across the genome "), cite("monroe2022"), t(".")),
  para(t("Our "), t("study", [M.comment.create({ id: "c1" })]), t(" tests this in "), t("Arabidopsis", [M.em.create()]), t(".")),
);
const stateOf = (d, from, to) => EditorState.create({ schema, doc: d, plugins: [suggestChanges()], selection: TextSelection.create(d, from, to) });
const all = (d) => stateOf(d, 1, d.content.size - 1);

const settle = (d, command) => {
  let state = EditorState.create({ schema, doc: d, plugins: [suggestChanges()] });
  command(state, (tr) => { state = state.apply(tr); });
  return state.doc;
};
const apply = (state, res) => {
  let tr = state.tr;
  for (const b of [...res.blocks].reverse()) tr = tr.replaceWith(b.pos, b.pos + b.old.nodeSize, b.node);
  return tr.doc;
};
const ids = () => { let n = 1; return () => n++; };

test("the passage as Claude sees it: tags for formatting, placeholders for citations", () => {
  const p = passageOf(all(original));
  assert.equal(p.blocks.length, 2);
  const seen = passageForClaude(p.blocks);
  assert.equal(seen.paras[0].text, "Mutation rates are <i>very</i> variable across the genome ⟦1⟧.");
  assert.equal(seen.paras[1].text, "Our study tests this in <i>Arabidopsis</i>.");
  assert.match(seen.atoms[0], /citation/);
});

test("Claude's version comes back as its tracked changes; accept gives it, reject the original", () => {
  const state = all(original);
  const p = passageOf(state);
  const reply = "Tightened it.\n<passage>\n<p>Mutation rates vary across the genome ⟦1⟧.</p>\n<p>Our study tests this in <i>Arabidopsis thaliana</i>.</p>\n</passage>";
  const res = rewritePassage(p.blocks, reply, { date: "2026-12-02T00:00:00Z", next: ids() });
  assert.equal(res.error, undefined, res.error);
  assert.equal(res.note, "Tightened it.");
  assert.ok(res.changes >= 2);
  const d = apply(state, res);
  // every change is Claude's
  d.descendants((n) => { for (const m of n.marks) if (m.type.name === "insertion" || m.type.name === "deletion") assert.equal(m.attrs.author, "Claude"); return true; });
  const accepted = settle(d, applySuggestions);
  assert.equal(toMarkup(accepted.child(0), []), "Mutation rates vary across the genome ⟦1⟧.");
  assert.equal(toMarkup(accepted.child(1), []), "Our study tests this in <i>Arabidopsis thaliana</i>.");
  const rejected = settle(d, revertSuggestions);
  assert.ok(rejected.eq(original));
  // the citation is the same node, and the comment stays on "study"
  let keys = null, commented = "";
  accepted.descendants((n) => { if (n.type === N.citation) keys = n.attrs.keys; if (n.isText && n.marks.some((m) => m.type === M.comment)) commented += n.text; return true; });
  assert.deepEqual(keys, ["monroe2022"]);
  assert.equal(commented, "study");
});

test("a citation dropped, repeated or typed as text: refused, nothing changed", () => {
  const p = passageOf(all(original));
  const tail = "<p>Our study tests this in <i>Arabidopsis</i>.</p>";
  for (const [first, why] of [["Mutation rates vary across the genome.", /drops a citation/],
    ["Mutation rates ⟦1⟧ vary across the genome ⟦1⟧.", /repeats a citation/],
    ["Mutation rates vary ⟦1⟧ (Smith et al., 2020).", /types a citation/],
    ["Mutation rates vary ⟦1⟧ ⟦2⟧.", /⟦2⟧/]]) {
    const res = rewritePassage(p.blocks, `<passage><p>${first}</p>${tail}</passage>`, { next: ids() });
    assert.match(res.error || "", why);
  }
  assert.match(rewritePassage(p.blocks, "<passage><p>One paragraph ⟦1⟧.</p></passage>", { next: ids() }).error, /1 paragraph back for 2/);
  assert.match(rewritePassage(p.blocks, "I'd rather not.", { next: ids() }).error, /didn't send the passage back/);
});

test("a passage with tracked changes in it isn't sent", () => {
  const ins = M.insertion.create({ id: 1, author: "Ann", date: null });
  const d = doc(para(t("Some "), t("new", [ins]), t(" words.")));
  assert.match(passageOf(all(d)).error, /tracked changes/);
});

test("no change: no tracked changes", () => {
  const state = all(original);
  const p = passageOf(state);
  const same = passageForClaude(p.blocks).paras.map((x) => `<p>${x.text}</p>`).join("");
  const res = rewritePassage(p.blocks, `<passage>${same}</passage>`, { next: ids() });
  assert.equal(res.changes, 0);
  assert.ok(apply(state, res).eq(original));
});

test("readReply: the note around the passage", () => {
  assert.deepEqual(readReply("Done.\n<passage><p>A &amp; B</p></passage>\nAlso shorter."), { paras: ["A &amp; B"], note: "Done.\n\nAlso shorter." });
});

test("a comment's answer: the reply for the thread, and the passage when there is one", async () => {
  const { commentReply, hasPassage } = await import("../src/claude.js");
  const both = commentReply("<reply>Done, as asked.</reply>\n<passage><p>x</p></passage>");
  assert.equal(both.reply, "Done, as asked.");
  assert.ok(hasPassage(both.rest));
  const only = commentReply("<reply>It's per generation.</reply>");
  assert.equal(only.reply, "It's per generation.");
  assert.ok(!hasPassage(only.rest));
  assert.deepEqual(commentReply("no tags"), { reply: "", rest: "no tags" });
});
