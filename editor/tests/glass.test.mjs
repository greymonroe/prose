// Liquid Glass (View ▸ Glass: glass.js, css/glass.css): the levels, reading WebKit's colours for the
// Mac's title bar, the <html> attributes the stylesheet reads, and what the page does with no app
// behind it (its own imitation). The colours over the glass: tests/test_glass.py; in the window:
// selftest.js.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

globalThis.location = { pathname: "/ui/index.html", search: "" };
globalThis.fetch = async () => { throw new Error("no app here"); };
const { GLASS_LEVELS, GLASS_DEFAULT, glassLevel, rgba, paint, Glass } = await import("../src/glass.js");

const fakeRoot = () => ({ dataset: {} });

test("four levels, Standard unless another was chosen", () => {
  assert.deepEqual(GLASS_LEVELS.map(([k]) => k), ["off", "subtle", "standard", "clear"]);
  assert.equal(GLASS_DEFAULT, "standard");
  assert.equal(glassLevel(undefined), "standard");
  assert.equal(glassLevel("clear"), "clear");
  assert.equal(glassLevel("frosty"), "standard");
});

test("colours as WebKit gives them, for the title bar's tint", () => {
  assert.deepEqual(rgba("rgb(243, 243, 245)"), [243, 243, 245, 1]);
  assert.deepEqual(rgba("rgba(243, 243, 245, 0.62)"), [243, 243, 245, 0.62]);
  assert.deepEqual(rgba("color(srgb 0.952941 0.952941 0.960784 / 0.62)"), [243, 243, 245, 0.62]);
  assert.deepEqual(rgba("color(srgb 1 1 1)"), [255, 255, 255, 1]);
  assert.equal(rgba("transparent"), null);
});

test("the attributes the stylesheet reads", () => {
  const root = fakeRoot();
  paint(root, "clear", "glass", true);
  assert.deepEqual(root.dataset, { glass: "clear", glassMaterial: "glass", glassContrast: "more" });
  paint(root, "off", "glass", false);
  assert.deepEqual(root.dataset, { glass: "off", glassMaterial: "glass" });
});

test("with no app behind the page, its own frosted imitation at the chosen level; Reduce Transparency turns it off", async () => {
  const root = fakeRoot();
  globalThis.document = { documentElement: root };
  globalThis.getComputedStyle = () => ({ backgroundColor: "rgba(243, 243, 245, 0.62)" });
  const app = { prefs: { glass: "subtle" }, info: { platform: "linux" }, el: { ribbon: {} } };
  const g = new Glass(app);
  assert.equal(g.tint("standard", "css")[3], 0.62);
  assert.deepEqual(root.dataset, {}, "working out the tint leaves nothing behind");
  const st = await g.apply();
  assert.equal(st.material, "css");
  assert.equal(root.dataset.glass, "subtle");
  await g.systemChanged({ reduceTransparency: true, increaseContrast: false });
  assert.equal(root.dataset.glass, "off");
  await g.systemChanged({ reduceTransparency: false, increaseContrast: true });
  assert.equal(root.dataset.glass, "subtle");
  assert.equal(root.dataset.glassContrast, "more");
});

test("the stylesheet is loaded after app.css, and keeps the page solid", () => {
  const html = readFileSync(new URL("../../prose/ui/index.html", import.meta.url), "utf8");
  assert.ok(html.indexOf("css/glass.css") > html.indexOf("css/app.css"));
  const css = readFileSync(new URL("../../prose/ui/css/glass.css", import.meta.url), "utf8");
  assert.match(css, /#scroller \{ background: var\(--desk\); \}/);
  assert.doesNotMatch(css, /\.ProseMirror|#preview\b/, "neither the page nor the typeset pages are made see-through");
});

test("no blur on a dialog or the chrome themselves: it would hold what's fixed inside them (the equation's on-screen keyboard) to them, not the window", () => {
  const css = readFileSync(new URL("../../prose/ui/css/glass.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  for (const rule of css.split("}")) {
    if (!/backdrop-filter/.test(rule)) continue;
    const sel = rule.split("{")[0];
    assert.doesNotMatch(sel, /dialog\.prose-dialog(?!:not\(\.dialog-moved\)::backdrop)|#ribbon|#nav\b|#status/, sel.trim());
  }
});
