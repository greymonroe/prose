// Zoom's sums (zoom.js): Word's range and steps, the wheel, the spot under the fingers kept still,
// Page Width and Whole Page, the status bar's slider, and pinches and ⌘-wheel turns as they arrive.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  ZOOM_MIN, ZOOM_MAX, clampZoom, stepZoom, wheelNotches, wheelZoom, anchorShift, liveStep,
  fitWidthZoom, wholePageZoom, sliderToZoom, zoomToSlider, SLIDER_MAX, watchZoomGestures,
} from "../src/zoom.js";

const near = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol, `${a} ≉ ${b}`);

test("10% to 500%, as in Word, to a whole percent", () => {
  assert.equal(ZOOM_MIN, 0.1);
  assert.equal(ZOOM_MAX, 5);
  assert.equal(clampZoom(0.01), 0.1);
  assert.equal(clampZoom(9), 5);
  assert.equal(clampZoom(1.234), 1.23);
  assert.equal(clampZoom(NaN), 1);
  near(clampZoom(1.2345, true), 1.2345);
});

test("Zoom In and Zoom Out go in steps of 10%, stopping at 10% and 500%", () => {
  assert.equal(stepZoom(1, 1), 1.1);
  assert.equal(stepZoom(1, -1), 0.9);
  assert.equal(stepZoom(1.05, 1), 1.1);
  assert.equal(stepZoom(1.05, -1), 1);
  assert.equal(stepZoom(0.1, -1), 0.1);
  assert.equal(stepZoom(5, 1), 5);
  assert.equal(stepZoom(4.95, 1), 5);
  let z = 1;
  for (let i = 0; i < 60; i++) z = stepZoom(z, 1);
  assert.equal(z, 5);
});

test("A mouse wheel zooms 10% a click; a trackpad or smooth wheel as far as it goes", () => {
  // (WebKit and Chrome: a click is wheelDeltaY 120; scrolling up, away from you, zooms in)
  assert.equal(wheelNotches({ deltaMode: 0, deltaY: -4, wheelDeltaY: 120 }), 1);
  assert.equal(wheelZoom(1, { deltaMode: 0, deltaY: -4, wheelDeltaY: 120 }), 1.1);
  assert.equal(wheelZoom(1, { deltaMode: 0, deltaY: 8, wheelDeltaY: -240 }), 0.8);
  assert.equal(wheelZoom(1, { deltaMode: 1, deltaY: 3 }), 0.9);   // (Firefox: lines)
  assert.equal(wheelNotches({ deltaMode: 0, deltaY: -40, wheelDeltaY: 1200 }), 3);   // (an accelerated spin: 3 clicks at most)
  // A trackpad (pixels, no clicks): mosaic's rate, e^(−deltaY/100)
  assert.equal(wheelNotches({ deltaMode: 0, deltaY: 2.5, wheelDeltaY: -7 }), 0);
  near(wheelZoom(1, { deltaMode: 0, deltaY: -10 }), Math.exp(0.1));
  near(wheelZoom(2, { deltaMode: 0, deltaY: 10 }), 2 * Math.exp(-0.1));
  // and never past 10% or 500%
  assert.equal(wheelZoom(4.9, { deltaMode: 0, deltaY: -500 }), 5);
  assert.equal(wheelZoom(0.12, { deltaMode: 0, deltaY: 500 }), 0.1);
});

test("The spot under the pointer stays put through a zoom", () => {
  // The page's corner at 100 on screen; the pointer at 400 (300 px into the page at 100%)
  const p = 400, before = 100;
  for (const [z, z2] of [[1, 2], [1, 0.5], [1.5, 3.7], [0.25, 0.1]]) {
    // the page laid out again: its corner wherever the layout puts it (centred, say)
    for (const after of [100, 250, -40]) {
      const shift = anchorShift(p, before, z, after, z2);
      // the same spot of the page (in page units) under the pointer after scrolling by `shift`
      const spotBefore = (p - before) / z, spotAfter = (p - (after - shift)) / z2;
      near(spotAfter, spotBefore, 1e-9);
    }
  }
});

test("A pinch, step by step, keeps the spot under the fingers still", () => {
  // the page as a picture: shown at t + k·x from its corner
  const show = (l, x) => l.tx + l.k * x;
  let live = { tx: 0, ty: 0, k: 1 };
  const fingers = 320;                       // (from the page's corner)
  const spot = fingers;                      // the page's spot under them at the start
  for (const f of [1.05, 1.1, 0.97, 1.2, 0.8]) {
    live = liveStep(live, fingers, 50, f);
    near(show(live, spot), fingers, 1e-9);
  }
  near(live.k, 1.05 * 1.1 * 0.97 * 1.2 * 0.8, 1e-12);
  // the fingers moved: the spot now under them stays under them from then on
  const moved = 500, under = (moved - live.tx) / live.k;
  live = liveStep(live, moved, 50, 1.3);
  near(show(live, under), moved, 1e-9);
});

test("Page Width and Whole Page", () => {
  // An A4 page (794 px wide, 1123 tall at 100%)
  assert.equal(fitWidthZoom(1588, 794), 2);
  assert.equal(fitWidthZoom(600, 794), 0.75);   // (75.6%: 75%, so it fits)
  // Whole Page: the height decides in a wide window, the width in a narrow one
  assert.equal(wholePageZoom(1600, 800, 794, 1123), 0.71);
  assert.equal(wholePageZoom(400, 2000, 794, 1123), 0.5);
  assert.equal(fitWidthZoom(100000, 794), 5);
  assert.equal(wholePageZoom(20, 20, 794, 1123), 0.1);
});

test("The slider: 10%–100% on its left half, 100%–500% on its right; 100% in the middle", () => {
  assert.equal(sliderToZoom(0), 0.1);
  assert.equal(sliderToZoom(SLIDER_MAX / 2), 1);
  assert.equal(sliderToZoom(SLIDER_MAX), 5);
  assert.equal(zoomToSlider(1), SLIDER_MAX / 2);
  assert.equal(zoomToSlider(0.1), 0);
  assert.equal(zoomToSlider(5), SLIDER_MAX);
  assert.equal(sliderToZoom(SLIDER_MAX * 0.75), 3);
  // (close to 100% stops there)
  assert.equal(sliderToZoom(SLIDER_MAX / 2 + 3), 1);
  for (const z of [0.25, 0.5, 0.75, 1.5, 2, 4]) near(sliderToZoom(zoomToSlider(z)), z, 0.01);
});

// A stand-in element: its listeners, and events sent to them
function stage() {
  const on = {};
  return {
    on,
    addEventListener: (t, fn) => { on[t] = fn; },
    removeEventListener: (t) => { delete on[t]; },
    fire: (t, e) => { let stopped = false; on[t]({ ...e, preventDefault: () => { stopped = true; } }); return stopped; },
  };
}

test("Pinches (WebKit's gesture events) and ⌘-wheel turns (Ctrl-wheel off the Mac) zoom; plain scrolling doesn't", async () => {
  const el = stage();
  let z = 1, ended = 0;
  const calls = [];
  const off = watchZoomGestures(el, { zoom: () => z, by: (f, x, y) => { calls.push([f, x, y]); z *= f; }, end: () => { ended++; }, settle: 20 });
  // A pinch: scale 1.2 then 1.5 (the gesture's scale counts from its start), lifted
  assert.equal(el.fire("gesturestart", { scale: 1, clientX: 300, clientY: 200 }), true);
  el.fire("gesturechange", { scale: 1.2, clientX: 300, clientY: 200 });
  el.fire("gesturechange", { scale: 1.5, clientX: 300, clientY: 200 });
  // (a Ctrl-wheel turn in the middle of it, as a web view may send for the same pinch: not counted twice)
  assert.equal(el.fire("wheel", { ctrlKey: true, deltaMode: 0, deltaY: -10, clientX: 300, clientY: 200 }), true);
  el.fire("gestureend", { scale: 1.5 });
  near(z, 1.5, 1e-12);
  assert.equal(ended, 1);
  near(calls[1][0], 1.5 / 1.2, 1e-12);
  assert.deepEqual(calls[0].slice(1), [300, 200]);
  // Plain scrolling: left alone
  assert.equal(el.fire("wheel", { deltaMode: 0, deltaY: 40, clientX: 10, clientY: 10 }), false);
  near(z, 1.5, 1e-12);
  // ⌘ + a mouse wheel's click: 10% (from 150% to 160%), set once the wheel's still
  el.fire("wheel", { metaKey: true, deltaMode: 0, deltaY: -4, wheelDeltaY: 120, clientX: 50, clientY: 60 });
  near(z, 1.6, 1e-12);
  assert.deepEqual(calls.at(-1).slice(1), [50, 60]);
  assert.equal(ended, 1);
  await new Promise((r) => setTimeout(r, 40));
  assert.equal(ended, 2);
  // Ctrl + a trackpad's pinch, as WebView2 and Qt send it
  el.fire("wheel", { ctrlKey: true, deltaMode: 0, deltaY: -5, clientX: 50, clientY: 60 });
  near(z, 1.6 * Math.exp(0.05), 1e-9);
  // plain scrolling straight after sets the zoom at once
  el.fire("wheel", { deltaMode: 0, deltaY: 5, clientX: 50, clientY: 60 });
  assert.equal(ended, 3);
  off();
  assert.deepEqual(Object.keys(el.on), []);
});
