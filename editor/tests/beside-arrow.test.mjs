// The arrow on Pages Beside's divider (app.css): at the divider's top, level with the pages' own bar
// of − Fit Width + (the bar's top padding, its buttons' height), the same with the pages hidden (the
// thin strip), not over the middle where the grip is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const css = readFileSync(new URL("../../prose/ui/css/app.css", import.meta.url), "utf8");
const rule = (sel) => {
  const i = css.indexOf(sel + " {");
  assert.ok(i >= 0, `no rule for ${sel}`);
  return css.slice(i, css.indexOf("}", i));
};
const px = (r, prop) => {
  const m = new RegExp(`(?:^|[;{\\s])${prop}:\\s*(-?\\d+)px`).exec(r);
  return m ? Number(m[1]) : null;
};

test("the arrow sits at the divider's top, level with the pages' bar of buttons", () => {
  const arrow = rule("#pages-divider .pd-toggle");
  const bar = rule("body.layout-beside:not(.beside-narrow) .preview-bar");
  const button = rule(".preview-bar button");
  const barTop = Number(/padding:\s*(\d+)px/.exec(bar)[1]);
  assert.equal(px(arrow, "top"), barTop);                 // its top level with the buttons' top
  assert.equal(px(arrow, "height"), px(button, "height")); // as tall as the buttons
  assert.ok(!/top:\s*50%/.test(arrow) && !/margin-top/.test(arrow));   // not in the middle by the grip
  assert.match(rule("#pages-divider .pd-grip"), /top:\s*50%/);         // the grip alone in the middle
});

test("with the pages hidden the arrow stays at the same height in the strip", () => {
  const hidden = rule("body.layout-beside.beside-hidden #pages-divider .pd-toggle");
  assert.equal(px(hidden, "top"), null);   // (only its left changes)
  assert.equal(px(hidden, "left"), -1);
});
