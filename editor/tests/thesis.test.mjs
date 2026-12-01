// A dissertation's numbers go by chapter: Figure 2.3, equation (1.1), each chapter's references
// numbered from 1; front matter (unnumbered headings) and back matter don't start chapters
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { computeNumbers, citeLabel, xrefLabel, numberingStyle, labelStyle } from "../src/numbering.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const h = (s, unnumbered = false) => N.heading.create({ level: 1, unnumbered }, t(s));
const fig = (id) => N.figure.create({ id, asset: "a.png", width: 80, height: 40 }, N.figcaption.create(null, t("Caption.")));
const cite = (...keys) => N.paragraph.create(null, [t("Text"), N.citation.create({ keys })]);
const doc = N.doc.create(null, [h("Acknowledgments"), N.paragraph.create(null, t("Thanks.")), fig("fig-front"),
  h("Introduction"), fig("fig-a"), fig("fig-b"), cite("jones", "smith"), N.math_display.create({ tex: "x", id: "eq-1" }),
  h("Methods"), fig("fig-c"), cite("smith"), h("References")]);

test("by chapter: figures 1.1, 1.2, 2.1; equations (1.1); front matter before chapter 1 is 0", () => {
  numberingStyle.byChapter = true;
  labelStyle.fig = "Figure";
  try {
    const n = computeNumbers(doc);
    assert.equal(n.fig.get("fig-a"), "1.1");
    assert.equal(n.fig.get("fig-b"), "1.2");
    assert.equal(n.fig.get("fig-c"), "2.1");
    assert.equal(n.fig.get("fig-front"), "0.1");
    assert.equal(n.eq.get("eq-1"), "1.1");
    assert.equal(xrefLabel("fig-c", n), "Figure 2.1");
    // Each chapter's references from 1: "smith" is 2 in chapter 1, 1 in chapter 2
    let introPos = null, methodsPos = null;
    doc.descendants((node, pos) => { if (node.type.name === "citation") { if (introPos === null) introPos = pos; else methodsPos = pos; } return true; });
    assert.equal(citeLabel(["smith"], n, introPos), "2");
    assert.equal(citeLabel(["smith"], n, methodsPos), "1");
  } finally {
    numberingStyle.byChapter = false;
    labelStyle.fig = "Fig.";
  }
});

test("not a dissertation: one sequence, as before", () => {
  const n = computeNumbers(doc);
  assert.equal(n.fig.get("fig-c"), 4);
  assert.equal(citeLabel(["smith"], n, 999), "2");
});
