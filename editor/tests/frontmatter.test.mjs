// Front matter that differs between journals (frontmatter.js): a structured abstract's headings
// added, or left out of a plain abstract's pages and kept; parts with rules of their own
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { abstractParagraphs, planAbstract, addAbstractHeadings, plainAbstract, partIssues } from "../src/frontmatter.js";

const N = schema.nodes;
const h = (text, level = 1) => N.heading.create({ level }, schema.text(text));
const p = (text) => N.paragraph.create(null, schema.text(text));
const GB = ["Background", "Results", "Conclusions"];
const boxDoc = (...paras) => N.doc.create(null, [N.title.create(null, schema.text("T")), N.abstract.create(null, paras.map(p)), h("Introduction"), p("i")]);
const abstractOf = (doc) => abstractParagraphs(doc).map((x) => x.node.textContent);

test("a plain abstract gets the journal's headings, in order", () => {
  const doc = boxDoc("Trees vary.", "We sequenced them.");
  assert.deepEqual(planAbstract(doc, GB), { structured: false, missing: GB, extra: [], hidden: [] });
  const tr = addAbstractHeadings(EditorState.create({ doc, schema }), GB);
  assert.deepEqual(abstractOf(tr.doc), ["Background: Trees vary.", "Results: We sequenced them.", "Conclusions: "]);
  assert.ok(tr.doc.child(1).firstChild.firstChild.marks.some((m) => m.type === schema.marks.strong));
  assert.equal(addAbstractHeadings(EditorState.create({ doc: tr.doc, schema }), GB), null);   // (nothing more to add)
  assert.equal(addAbstractHeadings(EditorState.create({ doc: N.doc.create(null, [N.title.create(null, schema.text("T")), p("x")]), schema }), GB), null);
});

test("a structured abstract: only what's missing is added; other journals' headings are named", () => {
  const doc = boxDoc("Background: Trees vary.", "Methods: We sequenced them.", "They differ.");
  const plan = planAbstract(doc, GB);
  assert.deepEqual([plan.structured, plan.missing, plan.extra], [true, ["Results", "Conclusions"], ["Methods"]]);
  const tr = addAbstractHeadings(EditorState.create({ doc, schema }), GB);
  assert.deepEqual(abstractOf(tr.doc), ["Background: Trees vary.", "Methods: We sequenced them.", "Results: They differ.", "Conclusions: "]);
});

test("for a journal with a plain abstract the headings are left out of its pages and kept in the document", () => {
  const doc = boxDoc("Background: Trees vary.", "Results: They differ by layer.", "Conclusions: Layers matter.");
  assert.deepEqual(planAbstract(doc, null).hidden, GB);
  const out = plainAbstract(abstractParagraphs(doc).map((x) => x.node));
  assert.deepEqual(out.map((n) => n.textContent), ["Trees vary. They differ by layer. Layers matter."]);
  assert.deepEqual(abstractOf(doc)[0], "Background: Trees vary.");   // (the document is as it was)
  // One that only happens to start with a word and a colon isn't a structured abstract
  const plain = [p("Note: this is one paragraph."), p("And another.")];
  assert.deepEqual(plainAbstract(plain).map((n) => n.textContent), ["Note: this is one paragraph.", "And another."]);
  // An abstract typed as a section
  const sec = N.doc.create(null, [N.title.create(null, schema.text("T")), h("Abstract"), p("Background: a."), p("Results: b."), h("Introduction"), p("Conclusions: not the abstract.")]);
  assert.deepEqual(abstractParagraphs(sec).map((x) => x.label), ["Background", "Results"]);
});

test("parts with rules of their own: fewest words, most points, longest point", () => {
  const spec = { front: [["significance", "Significance Statement", { limit: { words: 120, min: 50 } }], ["highlights", "Highlights", { limit: { items: 4, chars: 85 } }]],
    body: [["introduction", "Introduction"]], back: [] };
  const doc = N.doc.create(null, [N.title.create(null, schema.text("T")), h("Significance Statement"), p("Too short to say why it matters."),
    h("Highlights"), p("One."), p("Two."), p("Three."), p("Four."), p(`Five is ${"very ".repeat(20)}long.`), h("Introduction"), p("i")]);
  const got = partIssues(doc, spec, "PNAS").map((i) => i.text);
  assert.equal(got.length, 3);
  assert.match(got[0], /Significance Statement: 7 words; PNAS asks for at least 50/);
  assert.match(got[1], /Highlights: 5 points; PNAS takes up to 4/);
  assert.match(got[2], /one point is over PNAS’s 85 characters/);
  assert.deepEqual(partIssues(doc, { front: [], body: [], back: [] }, "X"), []);
});
