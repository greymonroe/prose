// A figure or table moved up or down the page (movefigure.js): past the block beside it, its
// legend with it, within its part of the document
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, NodeSelection, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { moveItem, canMove, movableAt } from "../src/movefigure.js";
import { computeNumbers } from "../src/numbering.js";

const N = schema.nodes;
const h = (text) => N.heading.create({ level: 1 }, schema.text(text));
const p = (text) => N.paragraph.create(null, schema.text(text));
const fig = (id) => N.figure.create({ id, asset: "x.pdf", width: 80, height: 60 }, [N.figcaption.create(null, schema.text(`Legend of ${id}.`))]);
const outline = (doc) => { const out = []; doc.forEach((n) => out.push(n.type === N.figure ? `[${n.attrs.id}: ${n.textContent}]` : n.type === N.supplement ? "<supplement>" : n.textContent)); return out; };
const DOC = () => N.doc.create(null, [N.title.create(null, schema.text("T")), N.abstract.create(null, [p("abstract")]),
  h("Results"), p("one"), fig("fig-a"), p("two"), fig("fig-b"), p("three"), N.supplement.create(null, [p("s"), fig("sfig-c")])]);
const select = (doc, id) => { let at = null; doc.descendants((n, pos) => { if (n.type === N.figure && n.attrs.id === id) at = pos; return at === null; }); return EditorState.create({ doc, schema, selection: NodeSelection.create(doc, at) }); };
const run = (state, dir) => { let next = null; const ok = moveItem(dir)(state, (tr) => { next = state.apply(tr); }); return ok ? next : null; };

test("a figure moves past the block below it and above it, its legend with it, and stays selected", () => {
  let state = select(DOC(), "fig-a");
  state = run(state, 1);
  assert.deepEqual(outline(state.doc).slice(2, 8), ["Results", "one", "two", "[fig-a: Legend of fig-a.]", "[fig-b: Legend of fig-b.]", "three"]);
  assert.equal(state.selection.node.attrs.id, "fig-a");
  state = run(state, 1);   // (past another figure: they change places, and numbers)
  assert.deepEqual(outline(state.doc).slice(5, 8), ["[fig-b: Legend of fig-b.]", "[fig-a: Legend of fig-a.]", "three"]);
  const nums = computeNumbers(state.doc);
  assert.deepEqual([nums.fig.get("fig-b"), nums.fig.get("fig-a")], [1, 2]);
  state = run(run(run(state, -1), -1), -1);
  assert.deepEqual(outline(state.doc).slice(2, 5), ["Results", "[fig-a: Legend of fig-a.]", "one"]);
});

test("it stays below the title and abstract, above the supplement, and within the supplement", () => {
  let state = select(DOC(), "fig-a");
  state = run(run(run(state, -1), -1), -1) || run(run(state, -1), -1);
  assert.deepEqual(outline(state.doc).slice(0, 3), ["T", "abstract", "[fig-a: Legend of fig-a.]"]);
  assert.equal(canMove(state, -1), false);
  assert.equal(run(state, -1), null);
  let last = select(DOC(), "fig-b");
  last = run(last, 1);
  assert.equal(canMove(last, 1), false);   // (the supplement is next)
  assert.deepEqual(outline(last.doc).slice(-3), ["three", "[fig-b: Legend of fig-b.]", "<supplement>"]);
  let supp = select(DOC(), "sfig-c");
  assert.equal(canMove(supp, 1), false);
  supp = run(supp, -1);
  assert.deepEqual(supp.doc.lastChild.firstChild.attrs.id, "sfig-c");
  assert.equal(canMove(supp, -1), false);   // (it doesn't leave the supplement this way)
});

test("with the cursor in its legend the figure is the one that moves; in plain text nothing does", () => {
  const doc = DOC();
  let at = null;
  doc.descendants((n, pos) => { if (n.type === N.figcaption && at === null) at = pos + 2; return at === null; });
  const inLegend = EditorState.create({ doc, schema, selection: TextSelection.create(doc, at) });
  assert.equal(movableAt(inLegend).node.attrs.id, "fig-a");
  assert.equal(outline(run(inLegend, -1).doc)[3], "[fig-a: Legend of fig-a.]");
  const inText = EditorState.create({ doc, schema, selection: TextSelection.create(doc, 12) });
  assert.equal(movableAt(inText), null);
  assert.equal(moveItem(1)(inText), false);
});
