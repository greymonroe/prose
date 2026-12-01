// Paragraph indents (parindent.js): under each heading the first paragraph flush and every later one
// indented, whatever comes between; the front matter, lists, empty, centred and deleted paragraphs not
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { laterParagraphs } from "../src/parindent.js";

const N = schema.nodes, M = schema.marks;
const t = (s) => schema.text(s);
const p = (s, attrs = null, marks = []) => N.paragraph.create(attrs, s ? t(s) : null, marks);
const h = (s, level = 1) => N.heading.create({ level }, t(s));

test("under each heading: the first paragraph flush, every later one indented, a list or equation between", () => {
  const doc = N.doc.create(null, [N.title.create(null, t("Roots")), p("Front matter line."), p("Another front line."),
    h("Introduction"), p("First."), p("Second."), N.math_display.create({ tex: "x" }), p("Third, after an equation."),
    N.bullet_list.create(null, [N.list_item.create(null, [p("An item.")])]), p("Fourth, after a list."),
    h("Methods"), p(""), p("First of Methods."), p("Centred.", { align: "center" }), p("Later of Methods."),
    h("Sub", 2), p("First of Sub.")]);
  const texts = laterParagraphs(doc).map(({ pos }) => doc.nodeAt(pos).textContent);
  assert.deepEqual(texts, ["Second.", "Third, after an equation.", "Fourth, after a list.", "Later of Methods."]);
});

test("a paragraph deleted with Track Changes on isn't counted; a landscape section's paragraphs are", () => {
  const del = M.deletion.create({ id: 1, author: "A", date: "" });
  const doc = N.doc.create(null, [h("Results"), p("Gone.", null, [del]), p("First shown."), p("Second shown."),
    N.landscape.create(null, [p("In the landscape page.")])]);
  const texts = laterParagraphs(doc).map(({ pos }) => doc.nodeAt(pos).textContent);
  assert.deepEqual(texts, ["Second shown.", "In the landscape page."]);
});
