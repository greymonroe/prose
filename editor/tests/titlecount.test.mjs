// The title's words and characters (wordcount.js countTitle, titlecount.js): the count rules journals
// mean, the badge under the title, the status bar's title and heading labels, and Check using the
// same count
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { countParts, countTitle, countTitleText, limitsFor, overLimits } from "../src/wordcount.js";
import { badgeAt, partsHTML, titleCountPlugin, titleParts } from "../src/titlecount.js";
import { sectionAt, sectionLabel } from "../src/sectioncount.js";
import { checkDocument } from "../src/check.js";

const N = schema.nodes;
const t = (s, marks) => schema.text(s, marks);
const p = (s) => N.paragraph.create(null, t(s));
const title = (...content) => N.title.create(null, content);
const em = [schema.marks.em.create()];
const sub = [schema.marks.subscript.create()];
const sup = [schema.marks.superscript.create()];

test("characters include spaces, words as Word Count counts them; italics and sub/superscripts change nothing", () => {
  assert.deepEqual(countTitleText("Shoot elongation in sunflower"), { words: 4, chars: 29, nospaces: 26 });
  const plain = countTitle(title(t("Leaf area in Pisum sativum and CO2 at 25 m2")));
  const styled = countTitle(title(t("Leaf area in "), t("Pisum sativum", em), t(" and CO"), t("2", sub), t(" at 25 m"), t("2", sup)));
  assert.deepEqual(styled, plain);
  assert.deepEqual(plain, { words: 10, chars: 43, nospaces: 34 });
  // (spaces in a row, at the ends, a no-break space: as printed, one space each)
  assert.deepEqual(countTitleText("  Leaf   area disease "), { words: 3, chars: 17, nospaces: 15 });
  assert.equal(countTitleText("é").chars, 1);   // (an accent typed as two characters is one)
});

test("citations, footnote marks and deleted text in a title aren't counted", () => {
  const cite = N.citation.create({ keys: ["smith2020"] });
  const note = N.footnote.create(null, t("Funded by a grant of seven words here"));
  const del = [schema.marks.deletion.create({ id: 1 })];
  const n = countTitle(title(t("Leaf area disease "), cite, t(" in sunflower"), note, t(" and old", del), t(".")));
  assert.deepEqual(n, countTitleText("Leaf area disease in sunflower."));
  // (a citation just before the full stop leaves no space behind it)
  assert.deepEqual(countTitle(title(t("Leaf area disease "), cite, t("."))), countTitleText("Leaf area disease."));
  // (citations typed as text, from a Word file)
  assert.deepEqual(countTitleText("Leaf area disease (Smith et al., 2020) in sunflower [1, 3]."), countTitleText("Leaf area disease in sunflower."));
  // (an equation as the characters it shows)
  assert.equal(countTitle(title(t("Rising "), N.math_inline.create({ tex: "\\mathrm{CO}_2" }))).chars, "Rising CO2".length);
});

test("the labels: both counts, each against its limit, over in red with how far, ≈ for a limit not confirmed", () => {
  const n = { words: 14, chars: 96 };
  assert.deepEqual(titleParts(n, {}).map((x) => x.text), ["14 words", "96 characters"]);
  assert.deepEqual(titleParts(n, { chars: { value: 150, from: "journal" } }), [{ text: "14 words", over: false }, { text: "96 of 150 characters", over: false }]);
  assert.deepEqual(titleParts({ words: 14, chars: 156 }, { chars: { value: 150, from: "journal" } })[1], { text: "156 of 150 characters · 6 over", over: true });
  assert.equal(titleParts(n, { chars: { value: 150, from: "unconfirmed" } })[1].text, "96 of ≈150 characters");
  assert.equal(titleParts(n, { words: { value: 12, from: "document" } })[0].text, "14 of 12 words · 2 over");
  assert.equal(titleParts({ words: 1, chars: 1 }, {}).map((x) => x.text).join(" · "), "1 word · 1 character");
  assert.equal(partsHTML(titleParts({ words: 14, chars: 156 }, { chars: { value: 150, from: "journal" } })),
    '14 words · <span class="tc-over">156 of 150 characters · 6 over</span>');
});

const doc = (titleText) => N.doc.create(null, [
  N.title.create(null, titleText ? t(titleText) : null),
  N.heading.create({ level: 1 }, t("Results")), p("one two three four"),
  N.heading.create({ level: 2 }, t("Growth of the trees in the orchard")), p("five six"),
]);
const at = (d, text) => {
  let pos = null;
  d.descendants((n, q) => { if (pos === null && n.isText && n.text.startsWith(text)) pos = q + 1; return pos === null; });
  return TextSelection.create(d, pos);
};
const state = (d, sel) => EditorState.create({ doc: d, selection: sel, plugins: [titleCountPlugin(() => ({}))] });

test("the badge: under the title while the cursor is in it, both counts; gone outside it or in an empty title", () => {
  const d = doc("Shoot elongation drives leaf area disease");
  const limits = limitsFor({ limits: { title_chars: 30 } });
  const b = badgeAt(state(d, at(d, "Shoot")), limits);
  assert.deepEqual(b.parts.map((x) => x.text), ["6 words", "41 of 30 characters · 11 over"]);
  assert.ok(b.over);
  assert.equal(b.at.end, d.child(0).nodeSize - 1);   // (at the title's end)
  assert.equal(badgeAt(state(d, at(d, "one")), limits), null);
  const empty = doc("");
  assert.equal(badgeAt(state(empty, TextSelection.create(empty, 1)), limits), null);
  // (a heading: no badge without a heading limit; with one, the same badge)
  assert.equal(badgeAt(state(d, at(d, "Growth")), limits), null);
  assert.deepEqual(badgeAt(state(d, at(d, "Growth")), { heading_chars: { value: 30, from: "journal" } }).parts.map((x) => x.text),
    ["7 words", "34 of 30 characters · 4 over"]);
  // (the plugin draws it as a widget at the title's end)
  const st = state(d, at(d, "Shoot"));
  const set = st.plugins[0].props.decorations.call(st.plugins[0], st);
  assert.equal(set.find().length, 1);
  assert.equal(st.plugins[0].props.decorations.call(st.plugins[0], state(d, at(d, "one"))), null);
});

test("the status bar: the title's words and characters; a heading's own counts ahead of its section's", () => {
  const d = doc("Shoot elongation drives leaf area disease");
  const counts = countParts(d, {}, {});
  const lab = (sel, limits = {}) => sectionLabel(sectionAt(d, sel), counts, limits, { doc: d, rules: {}, journal: "Nature", over: [] });
  assert.equal(lab(at(d, "Shoot"), limitsFor({ limits: { title_chars: 150 } })).text, "Title: 6 words · 41 of 150 characters");
  const over = lab(at(d, "Shoot"), limitsFor({ unverified: { limits: { title_chars: 30 } } }));
  assert.equal(over.text, "Title: 6 words · 41 of ≈30 characters · 11 over");
  assert.ok(over.over);
  assert.equal(lab(at(d, "Growth")).text, "Heading: 7 words · 34 characters · Results: 14 words · main text 14");
  assert.equal(lab(at(d, "Results")).text, "Heading: 1 word · 7 characters · Results: 14 words · main text 14");
  assert.equal(lab(at(d, "five")).text, "Results: 14 words · 67 characters · main text 14");
});

test("Check counts the title as the badge does (a citation in it left out)", () => {
  const d = N.doc.create(null, [N.title.create(null, [t("Shoot elongation "), N.citation.create({ keys: ["a"] }), t(" drives leaf area")]), p("text")]);
  const counts = countParts(d, {}, {});
  assert.equal(counts.title, countTitle(d.child(0)).chars);
  assert.equal(counts.title, "Shoot elongation drives leaf area".length);
  const limits = limitsFor({ limits: { title_chars: 30 } });
  const over = overLimits(counts, limits);
  const journal = { name: "Nature", label: "Fig.", look: {}, structure: null };
  const out = checkDocument({ doc: d, journal, meta: {}, references: [], placeholders: new Set(), limits: { counts, limits, over } });
  assert.ok(out.some((i) => i.text === "Title: 33 characters, over Nature’s limit of 30."), out.map((i) => i.text).join("\n"));
});
