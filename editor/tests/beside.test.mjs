// Pages Beside (beside.js): the divider's sums (the pane's width from the share remembered, the
// least room for the text and the pages, a narrow window's strip of small pages), the share
// remembered, the divider's keys, the typing column and its figures, the pictures' sizes in steps,
// and which page the pane marks and when it's scrolled to it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { BESIDE_DEFAULT, MIN_TEXT_PX, MIN_PANE_PX, THUMB_PANE_PX, COMMENTS_PX, HOLDER_PAD_PX, MAX_READ_PX, validFraction, textRoomPx,
  paneWidth, fractionOf, dragWidth, dragFrame, paced, RESIZE_PACE_MS, keyFraction, columnWidth, figureFit, clampPaneZoom, pictureScale, followPage, revealTop,
  COLLAPSE_PX, NARROW_TEXT_PX, columnLeft, COMMENTS_GAP_PX, COMMENTS_CARD_PX, COMMENTS_EDGE_PX, dragState, dragRelease, tooNarrow, hiddenPref, pagesHiddenNow, toggleHidden, arrowFor, typesetPagesChange, hiddenKey } from "../src/beside.js";

test("the pages pane takes its share of the window, 45% to start", () => {
  assert.equal(BESIDE_DEFAULT, 0.45);
  assert.deepEqual(paneWidth(0.45, 2000, 9, false), { width: 900, narrow: false });
  // (a share never set, or nonsense: the usual one)
  assert.deepEqual(paneWidth(undefined, 2000, 9, false), { width: 900, narrow: false });
  assert.deepEqual(paneWidth(7, 2000, 9, false), { width: 900, narrow: false });
  assert.equal(validFraction(0.45), true);
  assert.equal(validFraction(NaN), false);
  assert.equal(validFraction("0.4"), false);
});

test("the typing column keeps about 420 px (and the comments their column); the pages at least 240 px", () => {
  // (a 1480 px window, the Navigation pane (230) and the divider (9) open, comments shown)
  const fixed = 239;
  const { width } = paneWidth(0.45, 1480, fixed, true);
  assert.equal(width, 1480 - fixed - (MIN_TEXT_PX + HOLDER_PAD_PX + COMMENTS_PX));
  assert.ok(1480 - fixed - width >= MIN_TEXT_PX + COMMENTS_PX);
  // (no comments: the text needs less, so the pages get their 45%)
  assert.equal(paneWidth(0.45, 1480, 9, false).width, Math.round(0.45 * 1480));
  // (dragged very narrow: 240 px; very wide: the text keeps its room)
  assert.equal(paneWidth(0.05 + 1e-6, 1480, 9, false).width, MIN_PANE_PX);
  assert.equal(paneWidth(0.94, 1480, 9, false).width, 1480 - 9 - textRoomPx(false));
});

test("a window too narrow for both: the pages become a strip of small pages", () => {
  assert.deepEqual(paneWidth(0.45, 980, 239, true), { width: THUMB_PANE_PX, narrow: true });
  assert.equal(paneWidth(0.45, 980, 9, false).narrow, false);
});

test("the share is remembered, and kept as the window is resized", () => {
  // Dragged to 600 px of a 1500 px window: 40% remembered
  const f = fractionOf(600, 1500);
  assert.equal(f, 0.4);
  // The window made wider or narrower: the same share
  assert.equal(paneWidth(f, 2000, 9, false).width, 800);
  assert.equal(paneWidth(f, 1200, 9, false).width, 480);
  // (kept a sensible share)
  assert.equal(fractionOf(5, 1500), 0.06);
  assert.equal(fractionOf(1499, 1500), 0.94);
  assert.equal(fractionOf(100, 0), BESIDE_DEFAULT);
});

test("dragging the divider left widens the pages, right narrows them", () => {
  assert.equal(dragWidth(600, 800, 700), 700);
  assert.equal(dragWidth(600, 800, 900), 500);
});

test("while dragging, only the pages' width is worked out each frame, kept to the least room for text and pages", () => {
  const room = { total: 1480, fixed: 9, comments: false };
  const start = { x: 800, w: 666 };
  assert.equal(dragFrame(start, 800, room), 666);
  assert.equal(dragFrame(start, 700, room), 766);   // (100 px left: 100 px wider)
  assert.equal(dragFrame(start, 900, room), 566);
  // (far right: the pages at their least; far left: the text keeps its room)
  assert.equal(dragFrame(start, 5000, room), MIN_PANE_PX);
  assert.equal(dragFrame(start, -5000, room), 1480 - 9 - (MIN_TEXT_PX + 2 * HOLDER_PAD_PX));
  // (comments shown: they keep their column too)
  assert.equal(dragFrame(start, -5000, { ...room, comments: true }), 1480 - 9 - (MIN_TEXT_PX + HOLDER_PAD_PX + COMMENTS_PX));
});

// A clock and timers to drive paced() by hand
function fakeClock() {
  let t = 0, id = 0;
  const due = new Map();
  return {
    now: () => t,
    set: (f, ms) => { due.set(++id, { f, at: t + ms }); return id; },
    clear: (i) => due.delete(i),
    // (time passes: the timers due meanwhile fire in order)
    advance(ms) {
      const end = t + ms;
      for (;;) {
        const next = [...due.entries()].sort((a, b) => a[1].at - b[1].at)[0];
        if (!next || next[1].at > end) break;
        due.delete(next[0]);
        t = next[1].at;
        next[1].f();
      }
      t = end;
    },
  };
}

test("a window being resized: the costly layout at most every 150 ms meanwhile, and once when it stops", () => {
  assert.equal(RESIZE_PACE_MS, 150);
  const clock = fakeClock();
  const runs = [];
  const job = paced(() => runs.push(clock.now()), RESIZE_PACE_MS, clock);
  // (a resize event every 16 ms for one second)
  for (let k = 0; k < 63; k++) { job.poke(); clock.advance(16); }
  const during = runs.length;
  assert.ok(during >= 6 && during <= 8, `ran ${during} times in a second`);
  for (let i = 1; i < runs.length; i++) assert.ok(runs[i] - runs[i - 1] >= RESIZE_PACE_MS);
  // (it stops: one more run, for the final size, then nothing)
  clock.advance(1000);
  assert.equal(runs.length, during + 1);
  assert.ok(runs[runs.length - 1] >= 63 * 16);
  assert.equal(job.pending, false);
  // (a single event: run straight away, once)
  const one = [];
  const job2 = paced(() => one.push(clock.now()), RESIZE_PACE_MS, clock);
  const t0 = clock.now();
  job2.poke(); job2.poke();
  clock.advance(0);
  assert.deepEqual(one, [t0]);
  clock.advance(1000);
  assert.equal(one.length, 1);
  // (cancelled: nothing more)
  job2.poke(); job2.cancel(); clock.advance(1000);
  assert.equal(one.length, 1);
});

test("the divider's keys: ← wider, → narrower, ⇧ for bigger steps, Return for the usual width", () => {
  assert.equal(keyFraction(0.45, "ArrowLeft"), 0.47);
  assert.equal(keyFraction(0.45, "ArrowRight"), 0.43);
  assert.equal(keyFraction(0.45, "ArrowLeft", true), 0.55);
  assert.equal(keyFraction(0.3, "Enter"), BESIDE_DEFAULT);
  assert.equal(keyFraction(0.3, "Home"), BESIDE_DEFAULT);
  assert.equal(keyFraction(0.89, "ArrowLeft", true), 0.9);
  assert.equal(keyFraction(0.12, "ArrowRight", true), 0.1);
  assert.equal(keyFraction(0.45, "a"), null);
});

test("the typing column: the journal's text width at most, narrower in less room, never under 420 px", () => {
  // Nature (210 mm, 20 mm margins: 170 mm of text): 643 px of text and its margins
  const nature = columnWidth(170, 2000);
  assert.equal(nature, Math.round(170 * 96 / 25.4) + 64);
  // bioRxiv (8.5 in, 0.75 in margins: 7 in of text); wider text (a landscape page): capped
  assert.equal(columnWidth(177.8, 2000), 672 + 64);
  assert.equal(columnWidth(250, 2000), MAX_READ_PX);
  assert.equal(columnWidth(170, 500), 500);
  assert.equal(columnWidth(170, 300), MIN_TEXT_PX);
  // (a window too narrow even for the strip of small pages: narrower text, nothing to scroll sideways)
  assert.equal(columnWidth(170, 321, 280), 321);
  assert.equal(columnWidth(170, 200, 280), 280);
});

test("a figure wider than the column is shown smaller to fit it", () => {
  assert.equal(figureFit(680, 680), 1);
  assert.equal(figureFit(500, 680), 1);
  assert.equal(figureFit(800, 400), 0.5);
  assert.equal(figureFit(0, 400), 1);
});

test("the pages' own zoom keeps to its range; pictures are asked for in steps a little over the size shown", () => {
  assert.equal(clampPaneZoom(10), 4);
  assert.equal(clampPaneZoom(0.01), 0.3);
  assert.equal(clampPaneZoom(NaN), 1);
  for (const s of [0.5, 0.89, 1, 1.37, 2.18, 3.3]) {
    const k = pictureScale(s);
    assert.ok(k >= s - 0.005 && k <= s * 1.2 + 0.01, `${s} -> ${k}`);
  }
  // (a small move of the divider asks for the picture already made)
  assert.equal(pictureScale(2.05), pictureScale(2.15));
  assert.equal(pictureScale(100), 6);
  assert.equal(pictureScale(0), 1);
});

test("which page the pane marks: the one clicked, else the cursor's, else the text's top after scrolling", () => {
  assert.equal(followPage({ jumped: 5, lead: "cursor", cursorPage: 4, topPage: 3 }), 5);
  assert.equal(followPage({ lead: "cursor", cursorPage: 4, topPage: 3 }), 4);
  assert.equal(followPage({ lead: "scroll", cursorPage: 4, topPage: 3 }), 3);
});

test("the pane is scrolled to a page only when it isn't already in view, and gently to its top", () => {
  const pane = { top: 100, bottom: 900 };
  // Across the line 40% down the pane: left alone
  assert.equal(revealTop({ top: 0, bottom: 800 }, pane, 500), null);
  // Wholly in view (small pages): left alone
  assert.equal(revealTop({ top: 600, bottom: 850 }, pane, 500), null);
  // Below: its top just under the pane's top
  assert.equal(revealTop({ top: 1500, bottom: 2300 }, pane, 500), 500 + 1500 - 100 - 12);
  // Above
  assert.equal(revealTop({ top: -1200, bottom: -400 }, pane, 2000), 2000 - 1200 - 100 - 12);
  assert.equal(revealTop({ top: -1200, bottom: -400 }, pane, 50), 0);
});

// Hiding the pages (what Draft used to give: the clean column alone)

test("dragged past the pages' least width to the window's edge, the pages are hidden; dragged back out, shown at the width let go at", () => {
  const room = { total: 1480, fixed: 9, comments: false };
  const start = { x: 800, w: 666 };
  // (at the least width, 240 px, and a little past it: still shown at 240)
  assert.deepEqual(dragState(start, 800 + 666 - MIN_PANE_PX, room), { width: MIN_PANE_PX, hidden: false });
  assert.deepEqual(dragState(start, 800 + 666 - COLLAPSE_PX, room), { width: MIN_PANE_PX, hidden: false });
  // (further, towards the edge: hidden)
  assert.equal(COLLAPSE_PX, MIN_PANE_PX / 2);
  assert.deepEqual(dragState(start, 800 + 666 - COLLAPSE_PX + 1, room), { width: 0, hidden: true });
  assert.deepEqual(dragState(start, 1480, room), { width: 0, hidden: true });
  // Let go there: hidden, the width remembered left as it was (no width in the change)
  assert.deepEqual(dragRelease(false, { width: 0, hidden: true }, 666), { change: { pagesHidden: true } });
  // Hidden to start (the strip at the edge, x 1470): dragged out 500 px: shown at 500, remembered
  const fromEdge = { x: 1470, w: 0 };
  assert.deepEqual(dragState(fromEdge, 1470 - 60, room), { width: 0, hidden: true });
  const out = dragState(fromEdge, 1470 - 500, room);
  assert.deepEqual(out, { width: 500, hidden: false });
  assert.deepEqual(dragRelease(true, out, 0), { change: { pagesHidden: false }, width: 500 });
  // (a click on the strip, or a drag that stays at the edge: nothing changes)
  assert.deepEqual(dragRelease(true, { width: 0, hidden: true }, 0), { change: null });
  // (shown, let go where it began: nothing; somewhere else: the new width)
  assert.deepEqual(dragRelease(false, { width: 666, hidden: false }, 666), { change: null });
  assert.deepEqual(dragRelease(false, { width: 500, hidden: false }, 666), { change: {}, width: 500 });
});

test("shown again (double-click, the arrow, Typeset Pages): at the width remembered, since hiding never changes it", () => {
  // Hidden by any way: only pagesHidden changes, never pagesFraction
  for (const c of [dragRelease(false, { width: 0, hidden: true }, 666).change, toggleHidden(false).change, typesetPagesChange("beside", {}, false).change]) {
    assert.deepEqual(c, { pagesHidden: true });
  }
  // Shown: only pagesHidden; the pane is then the remembered share of the window
  const view = { layout: "beside", pagesFraction: 0.3, pagesHidden: true };
  const shown = { ...view, ...toggleHidden(true).change };
  assert.equal(shown.pagesHidden, false);
  assert.equal(paneWidth(shown.pagesFraction, 2000, 9, false).width, 600);
});

test("the arrow on the divider: › hides the pages, ‹ shows them, with a tooltip; Return or Space work on it as on any button", () => {
  assert.equal(arrowFor(false).text, "›");
  assert.equal(arrowFor(true).text, "‹");
  assert.match(arrowFor(false).title, /Hide the pages/);
  assert.match(arrowFor(true).title, /Show the pages/);
  assert.match(arrowFor(false).title, /View ▸ Typeset Pages/);
  assert.equal(arrowFor(false).label, "Hide the pages");
  // Clicking it: hidden ↔ shown, remembered
  assert.deepEqual(toggleHidden(false), { change: { pagesHidden: true }, showAnyway: false });
  assert.deepEqual(toggleHidden(true), { change: { pagesHidden: false }, showAnyway: false });
  // The divider's own keys with the pages hidden: ← or Return show them; → does nothing
  assert.equal(hiddenKey("ArrowLeft"), true);
  assert.equal(hiddenKey("Enter"), true);
  assert.equal(hiddenKey("ArrowRight"), false);
  assert.equal(hiddenKey("a"), false);
});

test("View ▸ Typeset Pages in Pages Beside hides and shows the pages and stays in Pages Beside; in Print Layout it's the small pane, as before", () => {
  const beside = typesetPagesChange("beside", { layout: "beside", pages: true }, false);
  assert.deepEqual(beside.change, { pagesHidden: true });
  assert.ok(!("layout" in beside.change), "never a change of view");
  assert.deepEqual(typesetPagesChange("beside", { layout: "beside" }, true).change, { pagesHidden: false });
  assert.deepEqual(typesetPagesChange("print", { layout: "print", pages: true }, false).change, { pages: false });
  assert.deepEqual(typesetPagesChange("print", { layout: "print", pages: false }, false).change, { pages: true });
});

test("a view saved as Draft opens as Pages Beside with the pages hidden", () => {
  assert.equal(hiddenPref({ layout: "draft" }), true);
  assert.equal(hiddenPref({ layout: "beside", pagesHidden: true }), true);
  assert.equal(hiddenPref({ layout: "beside" }), false);
  assert.equal(hiddenPref({ layout: "beside", pagesHidden: false }), false);
  assert.equal(hiddenPref(undefined), false);
  assert.equal(pagesHiddenNow({ layout: "draft" }), true);
});

test("a window too narrow even for the strip of small pages: hidden there (not remembered), shown anyway when asked for", () => {
  // prose's smallest window (980 px) with the Navigation pane and comments: the strip still fits
  assert.equal(tooNarrow(980, 239, true), false);
  assert.equal(paneWidth(0.45, 980, 239, true).narrow, true);
  // ...with a side pane open as well (Thesaurus, 300 px): too narrow; the pages hidden
  assert.equal(tooNarrow(980, 539, true), true);
  assert.equal(980 - 539 - (NARROW_TEXT_PX + HOLDER_PAD_PX + COMMENTS_PX) < THUMB_PANE_PX, true);
  assert.equal(pagesHiddenNow({ layout: "beside" }, true, false), true);
  // Shown anyway (the arrow): not remembered as a choice, only for this window while it's narrow
  const t = toggleHidden(true, true);
  assert.deepEqual(t, { change: { pagesHidden: false }, showAnyway: true });
  assert.equal(pagesHiddenNow({ layout: "beside", pagesHidden: false }, true, t.showAnyway), false);
  // A wide window: never hidden unless chosen
  assert.equal(pagesHiddenNow({ layout: "beside" }, false, false), false);
  assert.equal(tooNarrow(1480, 239, true), false);
});

// Where the column sits: as near the window's middle as it can be

test("the typing column sits in the window's middle while it fits there, then moves left with the pages, then keeps the pane's margin; never a jump", () => {
  const W = 1480, col = 643, divider = 9;
  // (no Navigation pane: the text's pane starts at the window's left edge; the window's middle at 740)
  const at = (pages, comments = false) => {
    const paneWidth = pages ? W - divider - pages : W - 15;   // (hidden: the 15 px strip)
    return columnLeft({ center: W / 2, paneWidth, col, padL: 24, padR: comments ? COMMENTS_PX : 24 });
  };
  const middle = Math.round(W / 2 - col / 2);
  // The pages hidden, or narrow: the column in the window's middle
  assert.equal(at(0), middle);
  assert.equal(at(240), middle);
  assert.equal(at(W / 2 - col / 2 - 24 - divider), middle);   // (just touching the 24 px gap)
  // Wider: the column 24 px from the pages, moving left with them
  assert.equal(at(500), W - divider - 500 - 24 - col);
  assert.equal(at(700), W - divider - 700 - 24 - col);
  // No room left: at the pane's left margin (the column then narrows: columnWidth)
  assert.equal(at(900), 24);
  // Continuous: one pixel more of pages moves the column at most one pixel, at every width
  let last = at(0);
  for (let pages = 160; pages <= 1000; pages++) {
    const x = at(pages);
    assert.ok(Math.abs(x - last) <= 1, `a jump at ${pages} px: ${last} → ${x}`);
    assert.ok(x >= 24 && x + col <= Math.max(W - divider - pages - 24, 24 + col));
    last = x;
  }
});

test("other window widths, a Navigation pane on the left, and comments shown beside the column", () => {
  // A 2560 px window, Navigation pane 230 px: the window's middle 1280 is 1050 px into the text's pane
  assert.equal(columnLeft({ center: 1280 - 230, paneWidth: 2560 - 230 - 9 - 900, col: 643 }), Math.round(1050 - 643 / 2));
  // A small window (1000 px), pages 300 px: no room for the middle; 24 px from the pages
  assert.equal(columnLeft({ center: 500, paneWidth: 1000 - 9 - 300, col: 600 }), 1000 - 9 - 300 - 24 - 600);
  // Comments shown: they keep their column on the right (their 236 px), so the column stops sooner
  const paneWidth = 1480 - 9 - 400;
  const x = columnLeft({ center: 740, paneWidth, col: 643, padR: COMMENTS_PX });
  assert.equal(x, paneWidth - COMMENTS_PX - 643);
  assert.equal(COMMENTS_GAP_PX + COMMENTS_CARD_PX + COMMENTS_EDGE_PX, COMMENTS_PX);
  // ...and with the pages hidden they hang just right of the column in the window's middle
  assert.equal(columnLeft({ center: 740, paneWidth: 1465, col: 643, padR: COMMENTS_PX }), Math.round(740 - 643 / 2));
  // A column wider than the room (the window too narrow): the pane's left margin, as before
  assert.equal(columnLeft({ center: 400, paneWidth: 500, col: 600 }), 24);
});
