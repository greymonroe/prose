// Zoom, as Word does it: 10% to 500%, the − and + buttons and ⌘+/⌘− in steps of 10%, a mouse
// wheel with ⌘ (Ctrl off the Mac) 10% a click, a trackpad pinch (or a smooth wheel) as far as the
// fingers go, the slider in the status bar (10%–100% on its left half, 100%–500% on its right),
// Page Width and Whole Page. Shared by the editing view (app.js) and Print Preview.
//
// A pinch or a run of wheel turns is shown at once by stretching the page as a picture (a CSS
// transform: nothing laid out again), the spot under the fingers or the pointer kept where it is;
// when the fingers lift (or the wheel has been still a moment) the zoom is set for real, once.
//
// How a pinch arrives: WebKit on the Mac (prose's window) sends gesturestart / gesturechange /
// gestureend with the pinch's scale; WebView2 (Windows) and Qt WebEngine (Linux) send it as wheel
// turns with the Ctrl key down, as Chrome does. Both are handled; while a gesture is going, Ctrl
// wheel turns are left alone, so one pinch is never counted twice. The window itself never zooms:
// WKWebView's own magnification is off (pywebview's default) and the web view's Ctrl-wheel zoom is
// stopped here as well as by pywebview.

export const ZOOM_MIN = 0.1;
export const ZOOM_MAX = 5;
// The Zoom box's choices
export const ZOOM_PRESETS = [0.5, 0.75, 1, 1.25, 1.5, 2];

// A zoom kept inside 10%–500%; to a whole percent unless exact is asked for (a pinch under way)
export function clampZoom(z, exact = false) {
  if (!Number.isFinite(z)) return 1;
  const c = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, z));
  return exact ? c : Math.round(c * 100) / 100;
}

// Zoom In / Zoom Out (⌘+ / ⌘−, the status bar's + and −): the next 10% up or down (105% → 110% or 100%)
export function stepZoom(z, dir) {
  const t = Math.round(clampZoom(z, true) * 100);
  const next = dir > 0 ? Math.floor(t / 10 + 1e-9) * 10 + 10 : Math.ceil(t / 10 - 1e-9) * 10 - 10;
  return clampZoom(next / 100);
}

// A mouse wheel's clicks in one turn (+ away from you = in), or 0 for a trackpad or a smooth wheel.
// WebKit and Chrome give a clicking wheel's turn as wheelDeltaY in 120s; a lines-mode wheel (Firefox)
// as lines, 3 a click. (A big accelerated spin counts as 3 clicks at most.)
export function wheelNotches(e) {
  let n = 0;
  if (e.deltaMode === 1) n = -Math.sign(e.deltaY) * Math.max(1, Math.round(Math.abs(e.deltaY) / 3));
  else if (e.deltaMode === 2) n = -Math.sign(e.deltaY);
  else if (e.wheelDeltaY && Math.abs(e.wheelDeltaY) >= 120 && e.wheelDeltaY % 120 === 0) n = e.wheelDeltaY / 120;
  return Math.max(-3, Math.min(3, n));
}

// The zoom after one ⌘-wheel turn: 10% a click of a mouse wheel; as far as the fingers go on a
// trackpad or a smooth wheel (mosaic's rate: e^(−deltaY / 100), so 100 px of scrolling is ×2.7)
export function wheelZoom(z, e) {
  const n = wheelNotches(e);
  if (n) {
    let out = z;
    for (let i = 0; i < Math.abs(n); i++) out = stepZoom(out, n);
    return out;
  }
  return clampZoom(z * Math.exp(-(e.deltaY || 0) * 0.01), true);
}

// The scroll that keeps a spot of the page under the pointer through a zoom: the page's corner was
// at `before` on screen at zoom z, is at `after` at zoom z2; the pointer at p. (One axis at a time.)
export function anchorShift(p, before, z, after, z2) {
  return after + ((p - before) / z) * z2 - p;
}

// A pinch under way, as a stretch of the page (translate t, then scale k, from the page's corner):
// one more step of it by `f`, keeping q (the fingers, from the page's corner) still
export function liveStep(live, qx, qy, f) {
  return { tx: qx + f * (live.tx - qx), ty: qy + f * (live.ty - qy), k: live.k * f };
}

// Page Width: the page's width (at 100%) filling the room there is (to the whole percent below, so it fits)
const fit = (z) => clampZoom(Math.floor(z * 100 + 1e-9) / 100);
// aside: the comments' column right of the page (the gap and the cards, at 100%), zoomed with it, so
// the page and its comments both fit (0: no comments shown)
export function fitWidthZoom(roomW, pageW, aside = 0) {
  return fit(roomW / (pageW + aside));
}

// Whole Page: one page, its width and height both, in the room there is (its comments beside it too)
export function wholePageZoom(roomW, roomH, pageW, pageH, aside = 0) {
  return fit(Math.min(roomW / (pageW + aside), roomH / pageH));
}

// The status bar's slider (0–1000): 10%–100% on the left half, 100%–500% on the right, as in Word.
// Dragging within a few percent of 100% stops at 100%.
export const SLIDER_MAX = 1000;
export function sliderToZoom(pos) {
  const p = Math.min(SLIDER_MAX, Math.max(0, Number(pos) || 0)) / SLIDER_MAX;
  const z = p <= 0.5 ? ZOOM_MIN + (p / 0.5) * (1 - ZOOM_MIN) : 1 + ((p - 0.5) / 0.5) * (ZOOM_MAX - 1);
  return Math.abs(z - 1) < 0.03 ? 1 : clampZoom(z);
}
export function zoomToSlider(z) {
  z = clampZoom(z, true);
  const p = z <= 1 ? ((z - ZOOM_MIN) / (1 - ZOOM_MIN)) * 0.5 : 0.5 + ((z - 1) / (ZOOM_MAX - 1)) * 0.5;
  return Math.round(p * SLIDER_MAX);
}

// Pinches and ⌘-wheel turns over `el`, given to `by(factor, clientX, clientY)` as they come and
// `end()` when the fingers lift or the wheel has been still for `settle` ms. `zoom()`: the zoom now.
// `skip(e)`: true where they mean something else (a dialog over the page). Returns a function that
// takes the listeners off again.
export function watchZoomGestures(el, { zoom, by, end, skip = () => false, settle = 250 }) {
  let gesture = null, timer = 0, wheeling = false, last = { x: 0, y: 0 };
  const where = (e) => (Number.isFinite(e.clientX) && (e.clientX || e.clientY) ? { x: e.clientX, y: e.clientY } : last);
  const finish = () => { clearTimeout(timer); timer = 0; if (wheeling) { wheeling = false; end(); } };
  const onMove = (e) => { last = { x: e.clientX, y: e.clientY }; };
  const onWheel = (e) => {
    if (!(e.ctrlKey || e.metaKey)) { finish(); return; }   // (plain scrolling: as ever, a zoom by the wheel set first)
    e.preventDefault();
    if (gesture || skip(e)) return;
    const z = zoom(), target = wheelZoom(z, e);
    const p = where(e);
    last = p;
    wheeling = true;
    if (target !== z) by(target / z, p.x, p.y);
    clearTimeout(timer);
    timer = setTimeout(finish, settle);
  };
  const onStart = (e) => {
    e.preventDefault();
    if (skip(e)) return;
    finish();
    gesture = { scale: 1 };
  };
  const onChange = (e) => {
    e.preventDefault();
    if (!gesture || !(e.scale > 0)) return;
    const f = e.scale / gesture.scale;
    gesture.scale = e.scale;
    const p = where(e);
    if (f !== 1) by(f, p.x, p.y);
  };
  const onEnd = (e) => {
    e.preventDefault();
    if (!gesture) return;
    gesture = null;
    end();
  };
  el.addEventListener("mousemove", onMove, { passive: true });
  el.addEventListener("wheel", onWheel, { passive: false });
  el.addEventListener("gesturestart", onStart);
  el.addEventListener("gesturechange", onChange);
  el.addEventListener("gestureend", onEnd);
  return () => {
    finish();
    el.removeEventListener("mousemove", onMove);
    el.removeEventListener("wheel", onWheel);
    el.removeEventListener("gesturestart", onStart);
    el.removeEventListener("gesturechange", onChange);
    el.removeEventListener("gestureend", onEnd);
  };
}

// The window never zooms as a whole: a pinch or a Ctrl-wheel turn anywhere else (the ribbon, a
// pane, the status bar) does nothing
export function stopWindowZoom(doc = document) {
  const stop = (e) => e.preventDefault();
  for (const t of ["gesturestart", "gesturechange", "gestureend"]) doc.addEventListener(t, stop);
  doc.addEventListener("wheel", (e) => { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
}
