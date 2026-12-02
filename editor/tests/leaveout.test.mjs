// Leave Out (Format ▸ Leave Out, ⌘/): the paragraph the cursor is in or exactly the selection, whole
// figures, tables and equations; ⌘/ again puts it back. What's left out has no number, isn't counted,
// is kept in the saved file and left out of the pages and every export.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection, NodeSelection } from "prosemirror-state";
import { suggestChanges, suggestChangesKey } from "@handlewithcare/prosemirror-suggest-changes";
import { history, undo, redo } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";
import { computeNumbers, rememberNumbers, resetXrefMemory, standingTarget, xrefLabel, referencedNumbers } from "../src/numbering.js";
import { inferLost } from "../src/lostrefs.js";
import { countParts } from "../src/wordcount.js";
import { checkDocument } from "../src/check.js";
import {
  toggleLeaveOut, putBackIn, leaveOut, leaveOutState, leaveOutLabel, withoutLeftOut, cutsOf, allLeftOut, goneNode, leftOut,
  leaveOutDecorations,
} from "../src/leaveout.js";

const N = schema.nodes, M = schema.marks, LO = M.leftout.create();
const t = (s, marks = []) => schema.text(s, marks);
const p = (...kids) => N.paragraph.create(null, kids.map((k) => (typeof k === "string" ? t(k) : k)));
const fig = (id, cap) => N.figure.create({ id, asset: `${id}.pdf`, width: 80, height: 40 }, N.figcaption.create(null, t(cap)));
const eq = (id) => N.math_display.create({ id, tex: "x = y" });
const tbl = (id, cap) => N.table_figure.create({ id }, [N.table_caption.create(null, t(cap)),
  N.table.create(null, [N.table_row.create(null, [N.table_cell.create(null, p("cell words"))])])]);
const doc = (...blocks) => N.doc.create(null, [N.title.create(null, t("Leaf shape")), ...blocks]);
const run = (state, cmd) => { let s = state; const ok = cmd(s, (tr) => { s = s.apply(tr); }); return { s, ok }; };
const at = (state, from, to = from) => state.apply(state.tr.setSelection(TextSelection.create(state.doc, from, to)));
// (where some text is in the document)
const posOf = (d, text) => { let found = -1; d.descendants((n, pos) => { if (found < 0 && n.isText && n.text.includes(text)) found = pos + n.text.indexOf(text); return found < 0; }); return found; };
const marked = (d, text) => { const a = posOf(d, text); return d.rangeHasMark(a, a + text.length, M.leftout) && !hasPlain(d, a, a + text.length); };
const hasPlain = (d, a, b) => { let plain = false; d.nodesBetween(a, b, (n) => { if (n.isText && !leftOut(n)) plain = true; }); return plain; };
const words = (pd) => JSON.stringify(pd);

test("⌘/ with the cursor in a paragraph leaves out the whole paragraph; ⌘/ again puts it back", () => {
  const d = doc(p("Keep this."), p("Roots grew in shade."), p("And this."));
  let s = EditorState.create({ schema, doc: d });
  s = at(s, posOf(s.doc, "grew"));
  assert.equal(leaveOutState(s), "in");
  assert.equal(leaveOutLabel(s).label, "Leave Out Paragraph");
  let r = run(s, toggleLeaveOut);
  assert.ok(r.ok);
  assert.ok(marked(r.s.doc, "Roots grew in shade."));
  assert.ok(allLeftOut(r.s.doc.child(2)));
  assert.ok(!r.s.doc.child(1).textContent.includes("Roots") && !someMarked(r.s.doc.child(1)) && !someMarked(r.s.doc.child(3)), "the paragraphs around it untouched");
  assert.equal(leaveOutState(r.s), "out");
  assert.equal(leaveOutLabel(r.s).label, "Put Back In");
  r = run(r.s, toggleLeaveOut);
  assert.ok(!someMarked(r.s.doc.child(2)), "back in");
  assert.ok(r.s.doc.eq(d));
});
const someMarked = (n) => { let any = false; n.descendants((c) => { if (leftOut(c)) any = true; }); return any; };

test("with a selection, exactly what's selected, even half a sentence; ⌘/ on it again puts it back", () => {
  const d = doc(p("The cat sat on the mat."));
  let s = EditorState.create({ schema, doc: d });
  const a = posOf(s.doc, "sat on");
  s = at(s, a, a + "sat on".length);
  let r = run(s, toggleLeaveOut);
  assert.ok(marked(r.s.doc, "sat on"));
  assert.ok(!r.s.doc.rangeHasMark(posOf(r.s.doc, "The"), posOf(r.s.doc, "The") + 7, M.leftout), "not the words around it");
  assert.equal(leaveOutState(r.s), "out");
  r = run(r.s, toggleLeaveOut);
  assert.ok(r.s.doc.eq(d));
  // (Leave Out only leaves out; Put Back In only puts back)
  assert.equal(run(r.s, putBackIn).ok, false, "nothing to put back");
  const once = run(r.s, leaveOut);
  assert.ok(once.ok && marked(once.s.doc, "sat on"));
  assert.equal(run(once.s, leaveOut).ok, false, "already left out");
});

test("the cursor in or just after left-out words: ⌘/ puts back that stretch", () => {
  const d = doc(p(t("Kept "), t("gone words", [LO]), t(" kept again.")));
  let s = EditorState.create({ schema, doc: d });
  for (const where of [posOf(d, "gone") + 2, posOf(d, "gone"), posOf(d, "words") + 5]) {
    const r = run(at(s, where), toggleLeaveOut);
    assert.ok(!someMarked(r.s.doc), `put back from ${where}`);
  }
  // (the cursor in its plain words: the whole paragraph goes)
  const r = run(at(s, posOf(d, "again")), toggleLeaveOut);
  assert.ok(allLeftOut(r.s.doc.child(1)));
});

test("whole blocks: a figure (selected, or the cursor in its legend), a table (its caption), a numbered equation, a list item", () => {
  const d = doc(p("Text."), fig("fig-a", "Leaves in shade."), tbl("tbl-a", "Counts."), eq("eq-a"),
    N.bullet_list.create(null, [N.list_item.create(null, p("first item")), N.list_item.create(null, p("second item"))]));
  let s = EditorState.create({ schema, doc: d });
  const figPos = d.child(0).nodeSize + d.child(1).nodeSize;
  // (the figure selected)
  let r = run(s.apply(s.tr.setSelection(NodeSelection.create(s.doc, figPos))), toggleLeaveOut);
  assert.ok(leftOut(r.s.doc.nodeAt(figPos)));
  assert.equal(leaveOutLabel(s.apply(s.tr.setSelection(NodeSelection.create(s.doc, figPos)))).label, "Leave Out Figure");
  // (the cursor in its legend: the figure; again, it's back)
  r = run(at(s, posOf(d, "shade")), toggleLeaveOut);
  assert.ok(leftOut(r.s.doc.nodeAt(figPos)) && !someMarked(r.s.doc.nodeAt(figPos)), "the figure itself carries it, not its legend's words");
  assert.equal(leaveOutState(at(r.s, posOf(d, "shade"))), "out");
  r = run(at(r.s, posOf(d, "shade")), toggleLeaveOut);
  assert.ok(!leftOut(r.s.doc.nodeAt(figPos)));
  // (a table, by its caption)
  r = run(at(s, posOf(d, "Counts")), toggleLeaveOut);
  const tblPos = figPos + d.child(2).nodeSize;
  assert.ok(leftOut(r.s.doc.nodeAt(tblPos)));
  // (a cell's text: only that)
  r = run(at(s, posOf(d, "cell")), toggleLeaveOut);
  assert.ok(!leftOut(r.s.doc.nodeAt(tblPos)) && marked(r.s.doc, "cell words"));
  // (the equation)
  const eqPos = tblPos + d.child(3).nodeSize;
  r = run(s.apply(s.tr.setSelection(NodeSelection.create(s.doc, eqPos))), toggleLeaveOut);
  assert.ok(leftOut(r.s.doc.nodeAt(eqPos)));
  // (a list item: its paragraph, so the item goes whole)
  r = run(at(s, posOf(d, "second")), toggleLeaveOut);
  const list = r.s.doc.lastChild;
  assert.ok(goneNode(list.child(1)) && !goneNode(list.child(0)) && !goneNode(list));
  // (a selection across the figure and the text after it: the figure whole, the words too)
  const from = posOf(d, "Text"), to = posOf(d, "Counts") + 3;
  r = run(at(s, from, to), toggleLeaveOut);
  assert.ok(leftOut(r.s.doc.nodeAt(figPos)) && marked(r.s.doc, "Text.") && marked(r.s.doc, "Cou"));
});

test("an empty paragraph: the next words typed are left out, as ⌘B makes them bold", () => {
  let s = EditorState.create({ schema, doc: doc(p("Text."), N.paragraph.create()) });
  s = at(s, s.doc.content.size - 1);
  const r = run(s, toggleLeaveOut);
  assert.ok(r.ok && r.s.storedMarks.some((m) => m.type === M.leftout));
  const typed = r.s.apply(r.s.tr.insertText("draft"));
  assert.ok(marked(typed.doc, "draft"));
});

test("with Track Changes on, words left out are tracked as other formatting is; a figure is applied directly; one Undo each", () => {
  const d = doc(p("Roots grew."), fig("fig-a", "Leaves."));
  let s = EditorState.create({ schema, doc: d, plugins: [history(), suggestChanges()] });
  s = s.apply(s.tr.setMeta(suggestChangesKey, { enabled: true }).setMeta("addToHistory", false));
  let r = run(at(s, posOf(d, "grew")), toggleLeaveOut);
  assert.ok(run(r.s, undo).s.doc.eq(d), "one Undo takes it back");
  assert.ok(!run(run(r.s, undo).s, redo).s.doc.eq(d), "Redo does it again");
  const para = r.s.doc.child(1);
  const kinds = [];
  para.forEach((c) => kinds.push(c.marks.map((m) => m.type.name).sort().join("+")));
  assert.deepEqual(kinds, ["deletion", "insertion+leftout"], "the words struck through, the left-out copy inserted");
  const figPos = d.child(0).nodeSize + d.child(1).nodeSize;
  r = run(s.apply(s.tr.setSelection(NodeSelection.create(s.doc, figPos))), toggleLeaveOut);
  assert.deepEqual(r.s.doc.nodeAt(figPos).marks.map((m) => m.type.name), ["leftout"], "no tracked change on the figure");
  assert.ok(run(r.s, undo).s.doc.eq(d));
});

test("what's left out takes no number: figures, tables, equations, citations and headings after it number as if it weren't there", () => {
  const d = doc(N.heading.create({ level: 1 }, t("Gone heading", [LO])), N.heading.create({ level: 1, id: "sec-b" }, t("Results")),
    p(t("See "), N.citation.create({ keys: ["smith"] }, null, [LO]), t(" and "), N.citation.create({ keys: ["lee"] })),
    fig("fig-a", "A.").mark([LO]), fig("fig-b", "B."), tbl("tbl-a", "A.").mark([LO]), tbl("tbl-b", "B."), eq("eq-a").mark([LO]), eq("eq-b"));
  const nums = computeNumbers(d);
  assert.equal(nums.fig.has("fig-a"), false);
  assert.equal(nums.fig.get("fig-b"), 1);
  assert.equal(nums.tbl.get("tbl-b"), 1);
  assert.equal(nums.eq.get("eq-b"), 1);
  assert.equal(nums.cite.has("smith"), false);
  assert.equal(nums.cite.get("lee"), 1);
});

test("word counts, the number of figures and the references cited don't count what's left out", () => {
  const plain = doc(N.heading.create({ level: 1 }, t("Introduction")), p("one two three"), fig("fig-b", "legend words"),
    p(t("cited "), N.citation.create({ keys: ["lee"] })));
  const withOut = doc(N.heading.create({ level: 1 }, t("Introduction")), p(t("one two three "), t("four five six", [LO])), p(t("all of this gone", [LO])),
    fig("fig-a", "a long legend left out").mark([LO]), fig("fig-b", "legend words"),
    p(t("cited "), N.citation.create({ keys: ["lee"] }), t(" "), N.citation.create({ keys: ["smith"] }, null, [LO])));
  const a = countParts(plain, {}, {}), b = countParts(withOut, {}, {});
  assert.equal(b.main, a.main);
  assert.equal(b.figures, 1);
  assert.equal(b.references, 1);
  assert.deepEqual(b.chars.main, a.chars.main);
});

test("saved: Span.leftout and Div.leftout, read back the same (Undo, copies and History keep it as any mark)", () => {
  const d = doc(p(t("The cat "), t("sat", [LO, M.strong.create()]), t(" on the mat.")), p(t("All of it.", [LO])),
    fig("fig-a", "Shade.").mark([LO]), eq("eq-a").mark([LO]), p(t("Code: "), t("x <- 1", [M.code.create(), LO])));
  const saved = docToPandoc(d, {});
  const json = words(saved);
  assert.ok(json.includes('"leftout"'));
  assert.ok(saved.blocks.some((b) => b.t === "Div" && b.c[0][1].includes("leftout")), "a whole figure in a Div.leftout");
  const back = pandocToDoc(saved).doc;
  assert.ok(back.eq(d), "the same document back");
});

test("the pages and exports: what's left out isn't there, nor a doubled space, nor a paragraph, list item or list left empty", () => {
  const d = doc(p(t("The cat "), t("sat", [LO]), t(" on the mat.")), p(t("Gone entirely.", [LO])), p(t("Ends with "), t("this bit", [LO])),
    p(t("Starts", [LO]), t(" here.")), fig("fig-a", "Shade.").mark([LO]), fig("fig-b", "Sun."),
    N.bullet_list.create(null, [N.list_item.create(null, p(t("dropped item", [LO]))), N.list_item.create(null, p("kept item"))]),
    N.bullet_list.create(null, [N.list_item.create(null, p(t("only item", [LO])))]));
  const exp = docToPandoc(d, {}, { leaveOut: true });
  const json = words(exp);
  for (const gone of ["sat", "Gone", "this", "bit", "Starts", "fig-a", "dropped", "only"]) assert.ok(!json.includes(`"${gone}`), `${gone} left out`);
  const text = (b) => b.c.map((x) => (x.t === "Str" ? x.c : x.t === "Space" ? " " : "")).join("");
  assert.deepEqual(exp.blocks.filter((b) => b.t === "Para").map(text), ["The cat on the mat.", "Ends with", "here."]);
  assert.equal(exp.blocks.filter((b) => b.t === "BulletList").length, 1);
  assert.equal(exp.blocks.filter((b) => b.t === "Figure").length, 1);
  // (the pages' markers: none for what's left out)
  const pages = docToPandoc(d, {}, { leaveOut: true, markers: true });
  assert.ok(!pages.blocks.some((b) => b.text.includes("Gone")) && !pages.blocks.some((b) => b.text.includes("sat on")));
});

test("the spaces a stretch leaves: one of two, the one at a paragraph's start or end, the one before punctuation", () => {
  const cut = (...parts) => {
    const tb = p(...parts.map((x) => (x.startsWith("[") ? t(x.slice(1, -1), [LO]) : t(x))));
    const keep = [];
    let last = 0;
    for (const [a, b] of cutsOf(tb)) { keep.push(tb.textBetween(last, a)); last = b; }
    keep.push(tb.textBetween(last, tb.content.size));
    return keep.join("");
  };
  assert.equal(cut("a ", "[b]", " c"), "a c");
  assert.equal(cut("[b]", " c"), "c");
  assert.equal(cut("a ", "[b]"), "a");
  assert.equal(cut("the cat ", "[sat]", "."), "the cat.");
  assert.equal(cut("[one]", " ", "[two]", " three"), "three");
  assert.equal(cut("no", "[space]", "here"), "nohere");
});

test("the document without what's left out: positions there lead back; a legend or a table's cell keeps its place", () => {
  const d = doc(p(t("Placeholder [insert text here]", [LO])), p(t("Kept "), t("gone", [LO]), t(" text.")),
    N.figure.create({ id: "fig-b", asset: "b.pdf" }, N.figcaption.create(null, t("all legend", [LO]))),
    N.table_figure.create({ id: "tbl-a" }, [N.table_caption.create(null, t("Caption")),
      N.table.create(null, [N.table_row.create(null, [N.table_cell.create(null, p(t("cell", [LO])))])])]));
  const lo = withoutLeftOut(d);
  assert.equal(lo.same, false);
  assert.ok(!lo.doc.textContent.includes("Placeholder") && !lo.doc.textContent.includes("gone"));
  assert.ok(lo.doc.textContent.includes("Kept text."));
  let figs = 0, tables = 0;
  lo.doc.descendants((n) => { if (n.type === N.figure) figs++; if (n.type === N.table_figure) tables++; });
  assert.equal(figs, 1, "a figure whose legend is left out stays");
  assert.equal(tables, 1, "a table whose cell is left out stays");
  const kept = posOf(lo.doc, "Kept");
  assert.equal(d.textBetween(lo.back(kept), lo.back(kept) + 4), "Kept");
  assert.equal(withoutLeftOut(doc(p("x"))).same, true);
  // (Check for Submission doesn't see placeholder text that's left out)
  const issues = checkDocument({ doc: lo.doc, journal: { name: "Test", structure: null }, meta: {} });
  assert.ok(!issues.some((i) => /Placeholder/.test(i.text)));
  const before = checkDocument({ doc: d, journal: { name: "Test", structure: null }, meta: {} });
  assert.ok(before.some((i) => /Placeholder/.test(i.text)), "(it would without Leave Out)");
});

test("the % in the margin: beside each paragraph with something left out; an ordered list numbered as it prints", () => {
  const d = doc(p(t("Kept.")), p(t("a "), t("b", [LO])), fig("fig-a", "Shade.").mark([LO]),
    N.ordered_list.create(null, [N.list_item.create(null, p("one")), N.list_item.create(null, p(t("two", [LO]))), N.list_item.create(null, p("three"))]));
  const set = leaveOutDecorations(d);
  const found = set.find();
  const widgets = found.filter((x) => x.spec && x.spec.key === "leftout-pct");
  assert.equal(widgets.length, 2, "the paragraph and the left-out list item's paragraph; the figure has its own");
  const items = found.filter((x) => x.type && x.type.attrs);
  assert.ok(items.some((x) => x.type.attrs.class === "leftout-item"));
  assert.ok(items.some((x) => x.type.attrs.value === "2"), "three is numbered 2");
});

test("a reference to a left-out figure shows ?? as one to a deleted figure does, but is never taken by another figure, nor pointed at one on opening", () => {
  const ref = () => N.xref.create({ target: "fig-a" });
  const before = doc(p(t("See "), ref(), t(".")), fig("fig-a", "A."), fig("fig-b", "B."));
  resetXrefMemory({}, {});
  rememberNumbers(computeNumbers(before));
  // (fig-a left out, then a new figure put in at the top: it has Fig. 1 now)
  const out = doc(p(t("See "), ref(), t(".")), fig("fig-new", "New."), fig("fig-a", "A.").mark([LO]), fig("fig-b", "B."));
  const nums = computeNumbers(out);
  rememberNumbers(nums);
  assert.equal(nums.fig.get("fig-new"), 1);
  assert.ok(nums.leftOut.has("fig-a"));
  assert.equal(standingTarget("fig-a", nums), null, "not Fig. 1 (the new figure)");
  assert.equal(xrefLabel("fig-a", nums), "Fig. ??");
  assert.equal(inferLost(out, nums).settled.length, 0, "not pointed at another figure");
  assert.ok(!("fig-a" in referencedNumbers(out, nums)), "no number kept for it, so the exports show ?? too");
  // (the copy exports are made from, without it: the same)
  const stripped = withoutLeftOut(out).doc;
  assert.equal(standingTarget("fig-a", computeNumbers(stripped)), null);
  assert.ok(!("fig-a" in referencedNumbers(stripped)));
  // (put back in: Fig. 2 again)
  const back = doc(p(t("See "), ref(), t(".")), fig("fig-new", "New."), fig("fig-a", "A."), fig("fig-b", "B."));
  const bn = computeNumbers(back);
  rememberNumbers(bn);
  assert.equal(xrefLabel("fig-a", bn), "Fig. 2");
  resetXrefMemory({}, {});
});
