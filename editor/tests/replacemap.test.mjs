// Replace Figure File (replacemap.js): which figures a new file replaces and which page each takes —
// the same file's figures by their pages (a mosaic document's by page id), or every figure in order;
// pages left over and figures left as they are; the one transaction (one ⌘Z), fresh size and crop with
// the legend and hand-written alt text kept; Link's and the before-export question's lists.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { undo, history } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { replaceTargets, replaceMapping, extraPages, linedUp, replaceTr, replacedAttrs, linkableFigures, lackingLabels, figureList } from "../src/replacemap.js";

const N = schema.nodes;
const p = (text) => N.paragraph.create(null, schema.text(text));
const fig = (id, attrs = {}, legend = "Legend.") => N.figure.create({ id, asset: "old.pdf", width: 170, height: 120, ...attrs }, [N.figcaption.create(null, schema.text(legend))]);

// Fig A and B from pages 1 and 2 of main.pdf; C from its own file; D from page 3 of main.pdf; a supplement with S1 and S2
function sample() {
  const supp = N.supplement ? N.supplement.create(null, [N.heading.create({ level: 1 }, schema.text("Supplementary Information")),
    fig("sfig-one", { original: "/f/supp.pdf", page: 1 }), fig("sfig-two", { original: "/f/supp.pdf", page: 2 })]) : null;
  return N.doc.create(null, [N.title.create(null, schema.text("T")), p("One."), fig("fig-a", { original: "/f/main.pdf", page: 1 }),
    fig("fig-b", { original: "/f/main.pdf", page: 2 }), p("Two."), fig("fig-c", { original: "/f/plot.pdf", page: 1 }),
    fig("fig-d", { original: "/f/main.pdf", page: 3 }), ...(supp ? [supp] : [])]);
}
const posOf = (doc, id) => figureList(doc).find((f) => f.attrs.id === id).pos;

test("the same file's figures, each keeping its page; extra pages and missing ones", () => {
  const doc = sample();
  const targets = replaceTargets(doc, posOf(doc, "fig-b"), "same");
  assert.deepEqual(targets.map((f) => f.attrs.id), ["fig-a", "fig-b", "fig-d"]);
  const four = replaceMapping(targets, { count: 4 }, "same");
  assert.deepEqual(four.rows.map((r) => [r.id, r.page]), [["fig-a", 1], ["fig-b", 2], ["fig-d", 3]]);
  assert.deepEqual(four.extra, [4]);
  assert.equal(linedUp(four), false);
  assert.equal(linedUp(replaceMapping(targets, { count: 3 }, "same")), true, "everything lines up: one click");
  // Fewer pages: the figure with no page is left as it is
  const two = replaceMapping(targets, { count: 2 }, "same");
  assert.deepEqual(two.rows.map((r) => r.page), [1, 2, null]);
  assert.deepEqual(two.extra, []);
});

test("every figure in order: the main figures, or the supplement's when the figure clicked is in it", () => {
  const doc = sample();
  const main = replaceTargets(doc, posOf(doc, "fig-c"), "order");
  assert.deepEqual(main.map((f) => f.attrs.id), ["fig-a", "fig-b", "fig-c", "fig-d"]);
  assert.deepEqual(replaceMapping(main, { count: 3 }, "order").rows.map((r) => r.page), [1, 2, 3, null]);
  const none = replaceTargets(doc, null, "order");
  assert.deepEqual(none.map((f) => f.attrs.id), ["fig-a", "fig-b", "fig-c", "fig-d"], "no figure chosen: the main figures");
  if (N.supplement) {
    const supp = replaceTargets(doc, posOf(doc, "sfig-two"), "order");
    assert.deepEqual(supp.map((f) => f.attrs.id), ["sfig-one", "sfig-two"]);
  }
});

test("a mosaic document's pages followed by their ids; the page number when a figure has none", () => {
  const doc = N.doc.create(null, [fig("fig-a", { original: "/f/m.mff", page: 1, pageId: "pg_a" }), fig("fig-b", { original: "/f/m.mff", page: 2, pageId: "pg_b" }),
    fig("fig-c", { original: "/f/m.mff", page: 3 })]);
  const targets = replaceTargets(doc, 0, "same");
  const m = replaceMapping(targets, { count: 4, pageIds: ["pg_new", "pg_b", "pg_x", "pg_a"] }, "same");
  assert.deepEqual(m.rows.map((r) => r.page), [4, 2, 3]);
  assert.deepEqual(m.extra, [1]);
  assert.deepEqual(extraPages([{ page: 2 }, { page: null }], 3), [1, 3]);
});

test("a pasted picture's figures are from the same file when they show the same picture", () => {
  const doc = N.doc.create(null, [fig("fig-a", { asset: "x.pdf", page: 1 }), fig("fig-b", { asset: "x.pdf", page: 2 }), fig("fig-c", { asset: "y.png" })]);
  assert.deepEqual(replaceTargets(doc, 0, "same").map((f) => f.attrs.id), ["fig-a", "fig-b"]);
});

test("one transaction: fresh size and crop, legend, id and hand-written alt text kept; extra pages placed after the last", () => {
  const doc = N.doc.create(null, [N.title.create(null, schema.text("T")),
    fig("fig-a", { original: "/f/main.pdf", page: 1, alt: "Typed by hand.", journalCopy: "/f/main_cell.pdf", cropLeft: 3, autocrop: false, panels: "a,b" }, "First legend."),
    fig("fig-b", { original: "/f/main.pdf", page: 2, alt: "From mosaic.", altAuto: "From mosaic." }, "Second legend."), p("After.")]);
  let state = EditorState.create({ doc, plugins: [history()] });
  const info = { asset: "new.pdf", original: "/f/main.mff", sourceSig: "abc", pageIds: ["pg_1", "pg_2", "pg_3"] };
  const sizes = new Map([[1, { width: 180, height: 90, crop_top: 2, crop_bottom: 3 }], [2, { width: 180, height: 100, crop_top: 1, crop_bottom: 1 }],
    [3, { width: 90, height: 60, crop_top: 0, crop_bottom: 0 }]]);
  const { tr, replaced, placed } = replaceTr(state, [{ id: "fig-a", page: 2 }, { id: "fig-b", page: 1 }], info, sizes, [3]);
  assert.equal(replaced, 2);
  assert.equal(placed.length, 1);
  state = state.apply(tr);
  const figs = figureList(state.doc);
  assert.deepEqual(figs.map((f) => f.attrs.id), ["fig-a", "fig-b", placed[0]]);
  const [a, b, c] = figs.map((f) => f.attrs);
  assert.deepEqual([a.asset, a.page, a.height, a.cropTop, a.cropBottom, a.cropLeft, a.autocrop], ["new.pdf", 2, 100, 1, 1, 0, true]);
  assert.deepEqual([a.original, a.journalCopy, a.pageId, a.sourceSig, a.panels, a.alt], ["/f/main.mff", "", "pg_2", "abc", "", "Typed by hand."]);
  assert.deepEqual([b.page, b.pageId, b.alt, b.altAuto], [1, "pg_1", "", ""], "alt text taken from the old file goes; the new page's comes");
  assert.equal(figureList(state.doc)[0].pos < figureList(state.doc)[2].pos, true);
  assert.equal(state.doc.child(1).textContent, "First legend.");
  assert.equal(state.doc.child(2).textContent, "Second legend.");
  assert.deepEqual([c.page, c.width, c.pageId], [3, 90, "pg_3"]);
  assert.equal(state.doc.lastChild.textContent, "After.", "the new figure placed after the last one replaced");
  // One ⌘Z puts it all back
  undo(state, (t) => { state = state.apply(t); });
  assert.ok(state.doc.eq(doc));
});

test("a figure as if just placed: attributes from the page", () => {
  const a = replacedAttrs({ id: "fig-x", pin: true, alt: "" }, { asset: "z.png", original: "/f/z.png" }, 1, { width: 50, height: 40 });
  assert.deepEqual([a.id, a.pin, a.asset, a.width, a.height, a.cropTop, a.sourceSig, a.pageId], ["fig-x", true, "z.png", 50, 40, 0, "", ""]);
});

test("Link to the mosaic document: exported PDFs with a .mff beside them, not yet linked", () => {
  const doc = N.doc.create(null, [fig("fig-a", { original: "/f/main.pdf" }), fig("fig-b", { original: "/f/main.mff" }), fig("fig-c", { original: "/f/plot.pdf" })]);
  const got = linkableFigures(doc, new Map([["/f/main.pdf", "/f/main.mff"]]));
  assert.deepEqual(got.map((f) => [f.attrs.id, f.mosaic]), [["fig-a", "/f/main.mff"]]);
  assert.deepEqual(linkableFigures(doc, new Map()), []);
});

test("before an export: the figures from mosaic lacking the journal's labels, as Check counts them", () => {
  const doc = N.doc.create(null, [fig("fig-a", { original: "/f/main.mff" }), fig("fig-b", { original: "/f/main.mff", journalCopy: "/f/main_cell.mff" }),
    fig("fig-c", { original: "/f/x.pdf" })]);
  const labels = { figures: [{ id: "fig-a", needs: true, copy: "/f/main_cell.mff" }, { id: "fig-b", needs: true, copy: "/f/main_cell.mff" }, { id: "fig-c", needs: false, copy: "" }] };
  assert.deepEqual(lackingLabels(doc, labels), ["fig-a"]);
  assert.deepEqual(lackingLabels(doc, null), []);
});

test("a figure from a mosaic document keeps its page id and the document's signature through saving and copying", async () => {
  const { docToPandoc, pandocToDoc } = await import("../src/pandoc.js");
  const doc = N.doc.create(null, [N.title.create(null, schema.text("T")), fig("fig-a", { original: "/f/m.mff", page: 2, pageId: "pg_b", sourceSig: "abc123" })]);
  const back = pandocToDoc(docToPandoc(doc, {})).doc;
  const a = figureList(back)[0].attrs;
  assert.deepEqual([a.original, a.page, a.pageId, a.sourceSig], ["/f/m.mff", 2, "pg_b", "abc123"]);
  // (copied between windows: the clipboard's HTML)
  const spec = N.figure.spec.toDOM(figureList(doc)[0] && doc.child(1));
  assert.equal(spec[1]["data-page-id"], "pg_b");
  assert.equal(spec[1]["data-source-sig"], "abc123");
});

test("Check for Submission: figures placed as exported PDFs with their mosaic document beside them, a note with a Fix", async () => {
  const { checkDocument } = await import("../src/check.js");
  const doc = N.doc.create(null, [N.title.create(null, schema.text("T")), fig("fig-a", { original: "/f/main.pdf" }), fig("fig-b", { original: "/f/main.pdf", page: 2 })]);
  const linkable = linkableFigures(doc, new Map([["/f/main.pdf", "/f/main.mff"]]));
  const out = checkDocument({ doc, journal: { name: "Cell", label: "Figure", look: {} }, meta: {}, references: [], linkable });
  const it = out.find((i) => i.fix && i.fix.key === "linkMosaic");
  assert.ok(it);
  assert.equal(it.severity, "note");
  assert.match(it.text, /^2 figures are placed from exported PDFs whose mosaic document is beside them \(main\.mff\)\. Linked to the mosaic document, they follow it each time mosaic saves it\.$/);
  assert.equal(it.fix.label, "Link Them");
  assert.equal(checkDocument({ doc, journal: { name: "Cell", label: "Figure", look: {} }, meta: {}, references: [] }).some((i) => i.fix && i.fix.key === "linkMosaic"), false);
});
