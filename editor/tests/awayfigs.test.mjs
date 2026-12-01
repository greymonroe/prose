// Print Layout's moved figures (awayfigs.js, pages.js): a figure printed on another page than the one
// it's typed on leaves the text's flow (a slim bar stays), and the sheet of the page it prints on gets a
// band of its printed height with its picture beside it. Keep Here figures and those printed on their
// own page stay; the one selected opens where it's typed; Draft keeps them all.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, NodeSelection, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { pagesPlugin, pagesKey, awayNow } from "../src/pages.js";
import { typedPage, awayFigures, bandSlots, bandHeightPt, thumbGeometry, openAway, paneWidth, PANE_PX, PANE_NARROW_PX } from "../src/awayfigs.js";

const N = schema.nodes;
const p = (text) => N.paragraph.create(null, schema.text(text));
const fig = (id, extra = {}) => N.figure.create({ id, asset: "x.pdf", width: 170, height: 120, ...extra }, [N.figcaption.create(null, schema.text("Legend."))]);

// title, p1, Fig A, p2, p3, Fig B (kept here), p4, Fig C
function sample() {
  const doc = N.doc.create(null, [N.title.create(null, schema.text("T")), p("One."), fig("fig-a"), p("Two."), p("Three."), fig("fig-b", { pin: true }), p("Four."), fig("fig-c")]);
  const at = {};
  doc.forEach((n, pos) => { if (n.type === N.figure) at[n.attrs.id] = pos; else if (n.type === N.paragraph) at[n.textContent] = pos; });
  return { doc, at };
}

test("the page a figure is typed on is the last page starting at or before it", () => {
  const starts = [{ page: 1, pos: 0 }, { page: 2, pos: 20 }, { page: 3, pos: null }, { page: 4, pos: 50 }];
  assert.equal(typedPage(starts, 5), 1);
  assert.equal(typedPage(starts, 20), 2);
  assert.equal(typedPage(starts, 49), 2);
  assert.equal(typedPage(starts, 60), 4);
});

test("only figures printed on another page leave the flow: not Keep Here, not on their own page, not tables", () => {
  const { doc, at } = sample();
  const starts = [{ page: 1, pos: 0 }, { page: 2, pos: at["Three."] }, { page: 3, pos: at["Four."] }];
  const floats = [
    { page: 2, pos: at["fig-a"], where: "top", top: 70, bottom: 420 },   // typed on 1, printed at the top of 2
    { page: 2, pos: at["fig-b"], where: "bottom" },                      // kept here (pinned): stays
    { page: 3, pos: at["fig-c"], where: "top" },                         // typed on 3, printed on 3: stays
    { page: 3, pos: at["One."], where: "top" },                          // not a figure
  ];
  const away = awayFigures(doc, starts, floats, N.figure);
  assert.deepEqual(away.map((f) => [f.id, f.typed, f.page, f.where, f.top, f.bottom]), [["fig-a", 1, 2, "top", 70, 420]]);
  assert.equal(away[0].size, doc.nodeAt(at["fig-a"]).nodeSize);
});

test("each band goes with its page's break: a page's top after the break into it, its bottom before the next", () => {
  const away = [{ id: "a", page: 3, where: "top", top: 70 }, { id: "b", page: 3, where: "bottom", top: 500 }, { id: "c", page: 1, where: "top" },
    { id: "d", page: 6, where: "bottom" }, { id: "e", page: 3, where: "top", top: 300 }, { id: "f", page: 5, where: "top" }];
  const starts = [{ page: 1, pos: 0 }, { page: 2, pos: 10 }, { page: 3, pos: 20 }, { page: 4, pos: 30 }, { page: 5, pos: null }, { page: 6, pos: 50 }];
  const slots = bandSlots(away, starts);
  assert.deepEqual(slots.get(3).top.map((f) => f.id), ["a", "e"]);
  assert.deepEqual(slots.get(4).bottom.map((f) => f.id), ["b"], "page 3's bottom: before the break into page 4");
  assert.deepEqual(slots.get("head").top.map((f) => f.id), ["c"], "page 1's top: the first sheet's top");
  assert.deepEqual(slots.get("tail").bottom.map((f) => f.id), ["d"], "the last page's bottom: the last sheet's");
  assert.deepEqual(slots.get("tail").top.map((f) => f.id), ["f"], "a page whose start isn't known: at the end, not lost");
});

test("a band is as tall as the figure printed, legend and all; before the pages say, its picture and room for a legend", () => {
  assert.equal(bandHeightPt({ top: 70.9, bottom: 410 }), 339.1);
  const guess = bandHeightPt({ attrs: { height: 100, cropTop: 10, cropBottom: 5 } });
  assert.ok(Math.abs(guess - (85 * 72 / 25.4 + 48)) < 0.1, guess);
});

test("the picture beside the sheet is cropped as the figure is, at any width", () => {
  const g = thumbGeometry({ width: 180, height: 140, cropTop: 10, cropBottom: 10, cropLeft: 0, cropRight: 0 });
  assert.ok(Math.abs(g.ratio - 120 / 180) < 1e-9);
  assert.equal(g.imgWidth, "100%");
  assert.equal(g.marginTop, "-5.556%");
  const side = thumbGeometry({ width: 100, height: 50, cropLeft: 20, cropRight: 0 });
  assert.equal(side.imgWidth, "125%");
  assert.equal(side.marginLeft, "-25%");
  assert.equal(thumbGeometry({ width: 100 }).ratio, null, "no height known: the picture's own");
});

test("the pane's pictures are the same width on screen at any zoom, narrower in a narrow window", () => {
  assert.equal(paneWidth(1600), PANE_PX);
  assert.equal(paneWidth(1000), PANE_NARROW_PX);
  assert.ok(PANE_NARROW_PX < PANE_PX);
});

test("in the editor: the moved figure is out of the flow, opens while selected or typed in, comes back at once when kept here, and Draft keeps it", () => {
  const { doc, at } = sample();
  let state = EditorState.create({ doc, plugins: [pagesPlugin(() => {}, { label: (id) => `Fig. ${id}` })] });
  const starts = [{ page: 1, pos: 0 }, { page: 2, pos: at["Three."] }, { page: 3, pos: at["Four."] }];
  state = state.apply(state.tr.setMeta(pagesKey, { starts, floats: [{ page: 2, pos: at["fig-a"], where: "top", top: 70, bottom: 420 }] }));
  assert.deepEqual(awayNow(state).map((f) => f.id), ["fig-a"]);
  const decos = (s) => pagesKey.get(s).props.decorations(s).find(0, s.doc.content.size);
  const away = (s) => decos(s).filter((d) => d.spec.away).map((d) => d.from);
  assert.deepEqual(away(state), [at["fig-a"]]);
  // (its band rides with the break into page 2)
  assert.ok(decos(state).some((d) => d.spec.key && d.spec.key.startsWith("pb2-print-fig-a:top:2:1:350")), decos(state).map((d) => d.spec.key));
  // Typing before it: still away, at its new place
  state = state.apply(state.tr.insertText("New ", at["One."] + 1));
  assert.deepEqual(away(state), [at["fig-a"] + 4]);
  // Selected, or the cursor in its legend: open where it's typed
  const pos = at["fig-a"] + 4;
  state = state.apply(state.tr.setSelection(NodeSelection.create(state.doc, pos)));
  assert.deepEqual(away(state), []);
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, pos + 2)));
  assert.deepEqual(away(state), []);
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, 2)));
  assert.deepEqual(away(state), [pos]);
  // Keep Here: back in the flow at once, its band gone
  const pinned = state.apply(state.tr.setNodeMarkup(pos, null, { ...state.doc.nodeAt(pos).attrs, pin: true }));
  assert.deepEqual(awayNow(pinned), []);
  assert.ok(!decos(pinned).some((d) => d.spec.key && d.spec.key.includes("fig-a")));
  // Typed on to the page it prints on (page 2 now starts before it): back in the flow
  const moved = state.apply(state.tr.setMeta(pagesKey, { starts: [{ page: 1, pos: 0 }, { page: 2, pos: 1 }], floats: [{ page: 2, pos, where: "top" }] }));
  assert.deepEqual(awayNow(moved), []);
  // Deleted: gone, no band
  const gone = state.apply(state.tr.delete(pos, pos + state.doc.nodeAt(pos).nodeSize));
  assert.deepEqual(awayNow(gone), []);
  // Draft: in the text as before
  const draft = state.apply(state.tr.setMeta(pagesKey, { mode: "draft" }));
  assert.deepEqual(awayNow(draft), []);
  assert.deepEqual(away(draft), []);
});

test("a figure printed under the text that starts its page is marked where that text carries on under it, and keeps that place as you type", () => {
  const slots = bandSlots([{ id: "g", page: 3, where: "top", top: 218, under: 42 }], [{ page: 1, pos: 0 }, { page: 3, pos: 20 }]);
  assert.deepEqual([...slots.keys()], ["at:g"]);
  assert.equal(slots.get("at:g").at, 42);
  const { doc, at } = sample();
  let state = EditorState.create({ doc, plugins: [pagesPlugin(() => {})] });
  const starts = [{ page: 1, pos: 0 }, { page: 2, pos: at["Three."] }];
  const under = at["Four."] + 3;
  state = state.apply(state.tr.setMeta(pagesKey, { starts, floats: [{ page: 2, pos: at["fig-a"], where: "top", top: 218, bottom: 600, under }] }));
  const key = (s) => pagesKey.get(s).props.decorations(s).find(0, s.doc.content.size).find((d) => d.spec.key && d.spec.key.startsWith("pb-at:fig-a"));
  assert.equal(key(state).from, under);
  state = state.apply(state.tr.insertText("More ", at["Three."] + 1));
  assert.equal(key(state).from, under + 5);
  assert.equal(awayNow(state)[0].under, under + 5);
});
