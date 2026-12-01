// Code boxes: command-line text kept as typed (pandoc's CodeBlock both ways; with tracked changes in
// it, a Div.code-box that keeps them), Insert ▸ Code Box from selected paragraphs, and the text
// checks (house style, figure references, spelling's text) leaving it alone.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";
import { insertCodeBox } from "../src/commands.js";
import { planHouse } from "../src/housestyle.js";
import { textblocks } from "../src/grammarcore.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const doc = (...blocks) => N.doc.create(null, [N.title.create(null, t("Code")), ...blocks]);
const CODE = "bwa mem -t 8 ref.fa r1.fq r2.fq \\\n  | samtools sort -o out.bam\n\n# p<0.05 in 10kb windows";

test("a code box through pandoc's JSON: a CodeBlock with its language; with a tracked change, the change kept", () => {
  const d = doc(N.code_block.create({ lang: "bash" }, t(CODE)));
  const pd = docToPandoc(d, {});
  assert.deepEqual(pd.blocks[0], { t: "CodeBlock", c: [["", ["bash"], []], CODE] });
  const back = pandocToDoc(pd).doc;
  assert.equal(back.child(1).type, N.code_block);
  assert.equal(back.child(1).textContent, CODE);
  assert.equal(back.child(1).attrs.lang, "bash");
  const ins = M.insertion.create({ id: 3, author: "Nora" });
  const tracked = doc(N.code_block.create({ lang: "R" }, [t("x <- 1\n"), t("y <- 2", [ins])]));
  const pd2 = docToPandoc(tracked, {});
  assert.equal(pd2.blocks[0].t, "Div");
  assert.deepEqual(pd2.blocks[0].c[0][1], ["code-box"]);
  const back2 = pandocToDoc(pd2).doc.child(1);
  assert.equal(back2.type, N.code_block);
  assert.equal(back2.textContent, "x <- 1\ny <- 2");
  assert.ok(back2.lastChild.marks.some((m) => m.type === M.insertion && m.attrs.author === "Nora"), "the change kept");
});

test("Insert ▸ Code Box: the paragraphs selected become one box, their lines kept; an empty paragraph becomes one", () => {
  const d = doc(N.paragraph.create(null, t("cd results")), N.paragraph.create(null, t("ls -lh")), N.paragraph.create(null, t("After.")));
  let state = EditorState.create({ schema, doc: d });
  const start = d.child(0).nodeSize + 1;
  const end = start + d.child(1).nodeSize + d.child(2).nodeSize - 2;
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, start + 1, end - 1)));
  insertCodeBox(state, (tr) => { state = state.apply(tr); });
  assert.equal(state.doc.child(1).type, N.code_block);
  assert.equal(state.doc.child(1).textContent, "cd results\nls -lh");
  assert.equal(state.doc.child(2).textContent, "After.");
  let empty = EditorState.create({ schema, doc: doc(N.paragraph.create()) });
  empty = empty.apply(empty.tr.setSelection(TextSelection.atEnd(empty.doc)));
  insertCodeBox(empty, (tr) => { empty = empty.apply(tr); });
  assert.equal(empty.doc.child(1).type, N.code_block);
});

test("the text checks leave a code box alone", () => {
  const d = doc(N.paragraph.create(null, t("Trees differed (p<0.05) in 10kb windows.")), N.code_block.create(null, t("awk '$3 > 10000' p<0.05 10kb")));
  const style = { p: { letter: "P", italic: true, space: true, zero: true }, unit_space: "nbsp", thousands: { sep: ",", from: 4 } };
  const fixes = planHouse(d, style);
  const codeStart = d.child(0).nodeSize + d.child(1).nodeSize;
  assert.ok(fixes.length >= 2 && fixes.every((f) => f.from < codeStart), "only the paragraph's");
  assert.deepEqual(textblocks(d).map((b) => b.node.type.name), ["title", "paragraph"], "spelling and grammar don't read it");
});

test("plain text with LaTeX pasted: $x^2$ and \\(…\\) inline, $$…$$ on a line of its own; $5 isn't one", async () => {
  const { textWithMath } = await import("../src/paste.js");
  assert.equal(textWithMath("It cost $5 and $10.", schema), null);
  const s = textWithMath("Growth is $y = ax^2$ and \\(\\alpha\\) here.\n$$\\frac{a}{b}$$\nDone.", schema);
  const kinds = [];
  s.content.forEach((n) => kinds.push(n.type.name));
  assert.deepEqual(kinds, ["paragraph", "math_display", "paragraph"]);
  const tex = [];
  s.content.firstChild.forEach((n) => { if (n.type === N.math_inline) tex.push(n.attrs.tex); });
  assert.deepEqual(tex, ["y = ax^2", "\\alpha"]);
  assert.equal(s.content.child(1).attrs.tex, "\\frac{a}{b}");
  assert.equal(s.openStart, 1);
});
