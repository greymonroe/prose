// Inserting blocks and inline items from awkward places (a caption, a selected equation)
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, NodeSelection, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import * as cmd from "../src/commands.js";

const N = schema.nodes;
const start = () => EditorState.create({ schema, doc: N.doc.create(null, [N.title.create(null, schema.text("T")), N.paragraph.create(null, schema.text("Hello."))]) });
const apply = (state, c) => { let s = state; c(s, (tr) => { s = s.apply(tr); }); return s; };
const top = (state) => { const out = []; state.doc.forEach((n) => out.push(n.type.name)); return out; };

test("an equation inserted from a table caption goes after the table, not inside it", () => {
  let s = start();
  s = apply(s, (st, d) => d(st.tr.setSelection(TextSelection.create(st.doc, st.doc.content.size - 1))));
  s = apply(s, cmd.insertTable(3, 3));          // the caption's placeholder now selected
  s = apply(s, cmd.insertMathInline("x^2"));    // inline maths in the caption, in its place
  s = apply(s, cmd.insertMathDisplay("E=mc^2"));
  assert.deepEqual(top(s), ["title", "paragraph", "table_figure", "math_display"]);
  const caption = s.doc.child(2).child(0);
  assert.equal(caption.childCount, 1);
  assert.equal(caption.firstChild.type, N.math_inline);
});

test("a figure placed: its legend's placeholder selected, so typing writes the legend", () => {
  let s = start();
  s = apply(s, (st, d) => d(st.tr.setSelection(TextSelection.create(st.doc, st.doc.content.size - 1))));
  s = apply(s, cmd.insertFigure({ asset: "0123abcd.pdf", width: 89, height: 55 }));
  assert.equal(s.selection.$from.parent.type, N.figcaption);
  assert.equal(s.doc.textBetween(s.selection.from, s.selection.to), "Figure caption.");
  s = apply(s, (st, d) => d(st.tr.insertText("Leaf area in the field.")));
  const fig = s.doc.child(2);
  assert.equal(fig.type, N.figure);
  assert.equal(fig.child(0).textContent, "Leaf area in the field.");
});

test("a citation inserted with an equation selected goes in a new paragraph after it", () => {
  let s = start();
  s = apply(s, (st, d) => d(st.tr.setSelection(TextSelection.create(st.doc, st.doc.content.size - 1))));
  s = apply(s, cmd.insertMathDisplay("a=b"));
  assert.ok(s.selection instanceof NodeSelection);
  s = apply(s, cmd.insertInline(N.citation.create({ keys: ["k"] })));
  assert.deepEqual(top(s), ["title", "paragraph", "math_display", "paragraph"]);
  assert.equal(s.doc.lastChild.firstChild.type, N.citation);
});

test("a figure inserted in a list item stays in the list", () => {
  let s = EditorState.create({ schema, doc: N.doc.create(null, [N.bullet_list.create(null, [N.list_item.create(null, N.paragraph.create(null, schema.text("item")))])]) });
  s = apply(s, (st, d) => d(st.tr.setSelection(TextSelection.create(st.doc, 4))));
  s = apply(s, cmd.insertFigure({ asset: "a.pdf", width: 89, height: 60 }));
  assert.deepEqual(top(s), ["bullet_list"]);
  assert.equal(s.doc.firstChild.firstChild.childCount, 2);
});

test("Find: matches by case and whole words, skips text a tracked change deleted, and handles accents", async () => {
  const { findAll } = await import("../src/search.js");
  const del = schema.marks.deletion.create({ id: 1, author: "A" });
  const doc = N.doc.create(null, [
    N.title.create(null, schema.text("Rare mutations")),
    N.paragraph.create(null, [schema.text("Mutation rates; a mutation, mutations and "), schema.text("mutation", [del]), schema.text(" in café trees.")]),
  ]);
  const texts = (q, o) => findAll(doc, q, o).map((m) => doc.textBetween(m.from, m.to));
  assert.deepEqual(texts("mutation"), ["mutation", "Mutation", "mutation", "mutation"], "any case, inside longer words too; not the deleted one");
  assert.deepEqual(texts("mutation", { caseSensitive: true }), ["mutation", "mutation", "mutation"]);
  assert.deepEqual(texts("mutation", { wholeWord: true }), ["Mutation", "mutation"]);
  assert.deepEqual(texts("café"), ["café"]);
  assert.deepEqual(texts("café", { wholeWord: true }), ["café"]);
  assert.deepEqual(texts("tion r"), ["tion r"], "across words");
  assert.deepEqual(findAll(doc, ""), []);
});

test("Change Case: each case, the word at the cursor, ⇧F3's cycle, and formatting kept", async () => {
  const { changeCase, cycleCase } = await import("../src/formatting.js");
  const bold = schema.marks.strong.create();
  const make = () => EditorState.create({ schema, doc: N.doc.create(null, [N.title.create(null, schema.text("T")),
    N.paragraph.create(null, [schema.text("hello "), schema.text("world", [bold]), schema.text(". second sentence")])]) });
  const para = (s) => s.doc.child(1);
  const all = (s) => s.apply(s.tr.setSelection(TextSelection.create(s.doc, 4, 4 + para(s).content.size)));
  const run = (s, c) => { let out = s; c(s, (tr) => { out = s.apply(tr); }); return out; };
  let s = run(all(make()), changeCase("upper"));
  assert.equal(para(s).textContent, "HELLO WORLD. SECOND SENTENCE");
  assert.ok(para(s).child(1).marks.some((m) => m.type.name === "strong") && para(s).child(1).text === "WORLD", "bold kept");
  assert.equal(para(run(all(s), changeCase("sentence"))).textContent, "Hello world. Second sentence");
  assert.equal(para(run(all(s), changeCase("title"))).textContent, "Hello World. Second Sentence");
  assert.equal(para(run(all(make()), changeCase("toggle"))).textContent, "HELLO WORLD. SECOND SENTENCE");
  // No selection: the word at the cursor
  const inWord = (st) => st.apply(st.tr.setSelection(TextSelection.create(st.doc, 4 + 8)));
  assert.equal(para(run(inWord(make()), changeCase("upper"))).textContent, "hello WORLD. second sentence");
  // ⇧F3: lowercase → Capitalize Each Word → UPPERCASE → lowercase
  s = run(all(make()), cycleCase);
  assert.equal(para(s).textContent, "Hello World. Second Sentence");
  s = run(all(s), cycleCase);
  assert.equal(para(s).textContent, "HELLO WORLD. SECOND SENTENCE");
  s = run(all(s), cycleCase);
  assert.equal(para(s).textContent, "hello world. second sentence");
});

test("Format Painter: a selection takes the character formatting; a click, the paragraph style", async () => {
  const { captureFormat, applyFormat } = await import("../src/formatting.js");
  const marks = [schema.marks.strong.create(), schema.marks.em.create()];
  let s = EditorState.create({ schema, doc: N.doc.create(null, [N.title.create(null, schema.text("T")),
    N.heading.create({ level: 1 }, schema.text("Methods")),
    N.paragraph.create(null, [schema.text("bold", marks), schema.text(" and plain words")])]) });
  const run = (st, c) => { let out = st; c(st, (tr) => { out = st.apply(tr); }); return out; };
  const pPos = 3 + s.doc.child(1).nodeSize;   // inside the paragraph
  // Carry "bold" (bold italic) onto "plain"
  s = s.apply(s.tr.setSelection(TextSelection.create(s.doc, pPos + 1, pPos + 5)));
  const fmt = captureFormat(s);
  s = s.apply(s.tr.setSelection(TextSelection.create(s.doc, pPos + 10, pPos + 15)));
  s = run(s, (st, d) => applyFormat(fmt, st, d));
  const painted = s.doc.child(2).childAfter(9).node;
  assert.equal(painted.text, "plain");
  assert.deepEqual(painted.marks.map((m) => m.type.name).sort(), ["em", "strong"]);
  // Carry Heading 1 onto the paragraph by clicking in it
  s = s.apply(s.tr.setSelection(TextSelection.create(s.doc, 4)));
  const head = captureFormat(s);
  s = s.apply(s.tr.setSelection(TextSelection.create(s.doc, pPos + 2)));
  s = run(s, (st, d) => applyFormat(head, st, d));
  assert.equal(s.doc.child(2).type.name, "heading");
});
