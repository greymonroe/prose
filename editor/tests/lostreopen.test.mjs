// References to a deleted figure show ?? until a figure is put in its place, in the session and after
// a save and reopen (fix plan 2026-11-16, figrefs2): never the figure that took its number as the
// rest renumbered, and never pointed at it for good. A figure put in after the deletion takes them
// at once (d0's replacement, in a session or across one) and is made theirs on the next open; a
// document saved before prose kept the deletion behaves as before (W5's open pass)
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { computeNumbers, rememberNumbers, resetXrefMemory, standingTarget, xrefLabel, xrefMemory } from "../src/numbering.js";
import { lostReferences, repointChoices, tidyReferences } from "../src/lostrefs.js";
import { contextFor } from "../src/figrefs.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";
import { checkDocument } from "../src/check.js";

const N = schema.nodes;
const NATURE = { name: "Nature", label: "Fig.", look: {}, figure_refs: { main: ["Fig.", "Figs."], panels: { case: "lower", style: null },
  supp: { one: ["Supplementary Fig. ", ""], many: ["Supplementary Figs. ", ""], s: false } } };
const t = (x) => schema.text(x);
const p = (...parts) => N.paragraph.create(null, parts.map((x) => (typeof x === "string" ? t(x) : x)));
const ref = (target) => N.xref.create({ target, form: "label" });
const fig = (id, legend = "A figure.") => N.figure.create({ id, asset: "a.pdf", width: 89, height: 50 }, N.figcaption.create(null, t(legend)));
const TEXT = () => [N.title.create(null, t("Leaf area")),
  p("Trees (", ref("fig-a"), "a), leaves (", ref("fig-b"), "b) and roots (", ref("fig-c"), "c)."), p("Leaves again (", ref("fig-b"), "d).")];
const docOf = (...figs) => N.doc.create(null, [...TEXT(), ...figs]);
const targets = (doc) => { const out = []; doc.descendants((n) => { if (n.type === N.xref) out.push(n.attrs.target); return true; }); return out; };

// An editing session: the document as it changes, its numbers remembered after each change (app.js docChangedSoon)
const session = (doc) => { rememberNumbers(computeNumbers(doc)); return doc; };
// Saved and opened again (app.js payload, load): the open pass run on it; {doc (after it), res}
const reopen = (doc, { strip = false } = {}) => {
  const pd = docToPandoc(doc, {});
  if (strip) delete pd.meta["prose-xref-gone"];   // (as a document saved before prose kept deletions)
  const back = pandocToDoc(pd);
  resetXrefMemory(back.meta["prose-xref-numbers"], back.meta["prose-xref-gone"]);
  rememberNumbers(computeNumbers(back.doc));
  const state = EditorState.create({ schema, doc: back.doc });
  const res = tidyReferences(state, contextFor(state.doc, NATURE));
  return { doc: res ? res.tr.doc : state.doc, res, pd };
};

test("Fig. 2 deleted: ?? in the session and after saving and opening again (Check, Point Them…), never the Fig. 3 that's Fig. 2 now", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  const deleted = session(docOf(fig("fig-a"), fig("fig-c")));
  // In the session: ??, not the old Fig. 3 that renumbered into Fig. 2
  let nums = computeNumbers(deleted);
  assert.equal(standingTarget("fig-b", nums), null);
  assert.equal(xrefLabel("fig-b", nums), "Fig. ??");
  assert.equal(xrefLabel("fig-c", nums), "Fig. 2");
  assert.deepEqual(xrefMemory.gone.get("fig-b"), ["fig-a", "fig-c"]);
  // Saved with the deletion's record; opened again: nothing pointed
  const { doc, res, pd } = reopen(deleted);
  assert.deepEqual(pandocToDoc(pd).meta["prose-xref-gone"], { "fig-b": ["fig-a", "fig-c"] });
  assert.equal(res, null);
  assert.deepEqual(targets(doc), ["fig-a", "fig-b", "fig-c", "fig-b"]);
  // Lost exactly as in the session: ??, in Check, and in Point Them…
  nums = computeNumbers(doc);
  assert.equal(xrefLabel("fig-b", nums), "Fig. ??");
  const groups = lostReferences(doc, nums);
  assert.deepEqual(groups.map((g) => [g.target, g.count]), [["fig-b", 2]]);
  assert.deepEqual(repointChoices(doc, nums, groups)[0].options.map((o) => o.id), ["fig-a", "fig-c"]);
  const check = checkDocument({ doc, journal: NATURE, meta: {}, references: [], nums }).filter((i) => /cross-reference/.test(i.text));
  assert.equal(check[0].text, "2 cross-references to a figure you deleted: they show ?? until a figure is put in its place.");
  assert.equal(check[0].severity, "error");
  assert.equal(check[0].fix.key, "repointRefs");
  // And again, any number of times: still lost, still recorded
  const again = reopen(doc);
  assert.equal(again.res, null);
  assert.deepEqual(pandocToDoc(again.pd).meta["prose-xref-gone"], { "fig-b": ["fig-a", "fig-c"] });
});

test("in the session: a figure put in where Fig. 2 was takes them at once; one added at the end doesn't", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  session(docOf(fig("fig-a"), fig("fig-c")));
  // (at the end it is Fig. 3: nothing has Fig. 2 but the old Fig. 3, so still ??)
  const atEnd = session(docOf(fig("fig-a"), fig("fig-c"), fig("fig-end")));
  assert.equal(xrefLabel("fig-b", computeNumbers(atEnd)), "Fig. ??");
  const inPlace = session(docOf(fig("fig-a"), fig("fig-new"), fig("fig-c"), fig("fig-end")));
  assert.equal(standingTarget("fig-b", computeNumbers(inPlace)), "fig-new");
  assert.equal(xrefLabel("fig-b", computeNumbers(inPlace)), "Fig. 2");
});

test("its replacement put in after reopening takes them: shown at once, for good on the next open", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  const { doc } = reopen(session(docOf(fig("fig-a"), fig("fig-c"))));
  // The new figure where Fig. 2 was
  const replaced = session(N.doc.create(null, [...doc.content.content.slice(0, 4), fig("fig-new"), doc.lastChild]));
  assert.equal(standingTarget("fig-b", computeNumbers(replaced)), "fig-new");
  const next = reopen(replaced);
  assert.equal(next.res.settled.length, 1);
  assert.deepEqual(next.res.settled[0], { target: "fig-b", to: "fig-new", count: 2, remembered: true });
  assert.deepEqual(targets(next.doc), ["fig-a", "fig-new", "fig-c", "fig-new"]);
  assert.equal(next.pd.meta["prose-xref-gone"].c["fig-b"] !== undefined, true);   // (saved before; gone after the open pass)
  assert.equal(docToPandoc(next.doc, {}).meta["prose-xref-gone"], undefined);
});

test("d0's replacement in one session (the placeholder deleted, the real figure put in), saved and opened: pointed for good", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  session(docOf(fig("fig-a"), fig("fig-c")));
  const replaced = session(docOf(fig("fig-a"), fig("fig-real"), fig("fig-c")));
  assert.equal(xrefLabel("fig-b", computeNumbers(replaced)), "Fig. 2");
  const { doc, res } = reopen(replaced);
  assert.deepEqual(res.settled.map((s) => [s.target, s.to]), [["fig-b", "fig-real"]]);
  assert.deepEqual(targets(doc), ["fig-a", "fig-real", "fig-c", "fig-real"]);
  // The same in one change (a picture pasted over the placeholder): the new figure wasn't there before
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  const pasted = session(docOf(fig("fig-a"), fig("fig-pasted"), fig("fig-c")));
  assert.deepEqual(xrefMemory.gone.get("fig-b"), ["fig-a", "fig-c"]);
  assert.deepEqual(reopen(pasted).res.settled.map((s) => s.to), ["fig-pasted"]);
});

test("the last figure deleted: lost on reopening, not guessed at; Undo forgets the deletion", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  const gone = session(docOf(fig("fig-a"), fig("fig-b")));
  // (nothing has Fig. 3 now: ??; the place in the text would point the guess at Fig. 2)
  assert.equal(xrefLabel("fig-c", computeNumbers(gone)), "Fig. ??");
  const { doc, res } = reopen(gone);
  assert.equal(res, null);
  assert.deepEqual(targets(doc), ["fig-a", "fig-b", "fig-c", "fig-b"]);
  // Undo in the session: the figure back, nothing recorded
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  session(docOf(fig("fig-a"), fig("fig-c")));
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  assert.equal(xrefMemory.gone.size, 0);
  assert.equal(docToPandoc(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")), {}).meta["prose-xref-gone"], undefined);
});

test("a document saved before prose kept deletions behaves as before: the number remembered points them for good", () => {
  resetXrefMemory({});
  session(docOf(fig("fig-a"), fig("fig-b"), fig("fig-c")));
  const { doc, res } = reopen(session(docOf(fig("fig-a"), fig("fig-c"))), { strip: true });
  assert.deepEqual(res.settled.map((s) => [s.target, s.to, s.remembered]), [["fig-b", "fig-c", true]]);
  assert.deepEqual(targets(doc), ["fig-a", "fig-c", "fig-c", "fig-c"]);
  // (and one lost before prose was there at all, no number either: W5's guess, figlinks.test.mjs)
  resetXrefMemory({});
  assert.equal(xrefMemory.gone.size, 0);
});
