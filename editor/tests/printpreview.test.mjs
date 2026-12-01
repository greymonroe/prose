// Print Preview opens at 100% (actual size) every time, whatever zoom it was last left at. (A
// small stand-in for the page: just what the preview uses.)
import { test } from "node:test";
import assert from "node:assert/strict";

class El {
  constructor() { this.children = []; this.style = {}; this.dataset = {}; this.found = {}; this.clientWidth = 1200; this.clientHeight = 800; }
  appendChild(c) { this.children.push(c); return c; }
  remove() {}
  setAttribute() {}
  addEventListener() {}
  removeEventListener() {}
  set innerHTML(h) { this.children = []; this.found = {}; }
  get innerHTML() { return ""; }
  querySelector(sel) { return this.found[sel] || (this.found[sel] = new El()); }
  querySelectorAll() { return []; }
  getBoundingClientRect() { return { top: 0, left: 0, right: 1200, bottom: 800 }; }
}

globalThis.location = { pathname: "/ui/index.html", search: "" };
globalThis.window = { addEventListener() {}, removeEventListener() {}, devicePixelRatio: 2 };
globalThis.document = { createElement: () => new El(), body: new El(), addEventListener() {}, removeEventListener() {} };
const { PrintPreview } = await import("../src/printpreview.js");

test("Print Preview opens at 100% every time", async () => {
  const app = { lastRender: { rev: 1, pages: [{ w: 210, h: 297 }, { w: 210, h: 297 }] }, docId: "d", view: { focus() {} }, scheduleRender() {} };
  const pp = new PrintPreview(app);
  await pp.show();
  assert.equal(pp.zoom, "100");
  assert.equal(pp.scale, 1, "actual size");
  // Fit Width, then closed: the next time it opens at 100% again
  pp.setZoom("fit");
  assert.notEqual(pp.scale, 1);
  pp.close();
  await pp.show();
  assert.equal(pp.scale, 1);
  // Bigger, closed, opened: 100% again
  pp.setZoom("in");
  assert.ok(pp.scale > 1);
  pp.close();
  await pp.show();
  assert.equal(pp.scale, 1);
});
