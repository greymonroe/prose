// Word counts by part, as each journal counts its main text; limits from the journal, ≈ unconfirmed
// ones, or the document's own
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { countParts, countRangeFull, countWords, limitsFor, methodsInMain, overLimits } from "../src/wordcount.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const p = (s) => N.paragraph.create(null, t(s));
const h = (level, s) => N.heading.create({ level }, t(s));
const fig = (cap) => N.figure.create({ id: `fig-${cap.length}`, asset: "a.png", width: 80, height: 40 }, N.figcaption.create(null, t(cap)));
const doc = () => N.doc.create(null, [
  N.title.create(null, t("Leaf shape in a toy orchard")),
  N.abstract.create(null, [p("one two three four five")]),
  h(1, "Significance statement"), p("s1 s2 s3"),
  h(1, "Introduction"), p("a b c d e f g h i j"), fig("legend words here now"),
  h(1, "Methods"), h(2, "Plants"), p("m1 m2 m3 m4"),
  h(1, "Results"), p("r1 r2"), N.table_figure.create({ id: "tbl-1" }, [N.table_caption.create(null, t("Cap two")),
    N.table.create(null, [N.table_row.create(null, [N.table_cell.create(null, p("cellword"))])])]),
  h(1, "Acknowledgements"), p("thanks to many people"),
  N.paragraph.create(null, [t("cited"), N.citation.create({ keys: ["a", "b"] }), N.citation.create({ keys: ["a"] })]),
]);

test("each part is counted: title characters and words, abstract, short summary, Methods, legends, items", () => {
  const c = countParts(doc(), { keywords: ["x", "y", "z"] }, {});
  assert.equal(c.title, "Leaf shape in a toy orchard".length);
  assert.equal(c.title_words, 6);
  assert.equal(c.abstract, 5);
  assert.equal(c.summary, 3);
  assert.equal(c.summaryName, "Significance statement");
  assert.equal(c.methods, 1 + 1 + 4);   // "Methods", "Plants", m1-m4
  assert.equal(c.legend, 4);
  assert.equal(c.figures, 1);
  assert.equal(c.tables, 1);
  assert.equal(c.display, 2);
  assert.equal(c.references, 2);
  assert.equal(c.keywords, 3);
});

// (26 Nov 2026: a journal that doesn't say how it counts, bioRxiv's, used to count Methods in the main
// text: a real bioRxiv draft read 8,458 words there for 3,410 under its Main text heading)
test("the main text: by default without Methods, the abstract, legends, tables or back matter; Methods where the rules say", () => {
  const c = countParts(doc(), {}, {});
  // Introduction (1) + 10 + Results (1) + 2 + "cited" (after Acknowledgements: back matter, not counted)
  assert.equal(c.main, 1 + 10 + 1 + 2);
  assert.equal(c.methods, 6, "Methods still counted on their own");
  // With Methods (a journal that counts them, or the document's switch): + Methods (6)
  assert.equal(countParts(doc(), {}, { methods: true }).main, 1 + 10 + 6 + 1 + 2);
  assert.equal(methodsInMain({}), false);
  assert.equal(methodsInMain({ methods: false }), false);
  assert.equal(methodsInMain({ methods: true }), true);
  // Nature's way: the summary paragraph (abstract) in, Methods out
  const nature = countParts(doc(), {}, { abstract: true, methods: false, legends: false });
  assert.equal(nature.main, 5 + 1 + 10 + 1 + 2);
  // Cell's: legends and table captions counted too
  const cell = countParts(doc(), {}, { abstract: true, methods: false, legends: true });
  assert.equal(cell.main, 5 + 1 + 10 + 4 + 1 + 2 + 2);
});

test("text a tracked change deleted isn't counted", () => {
  const del = schema.marks.deletion.create({ id: 1 });
  const d = N.doc.create(null, [h(1, "Intro"), N.paragraph.create(null, [t("kept words "), schema.text("gone gone", [del])])]);
  assert.equal(countParts(d, {}, {}).main, 1 + 2);
});

test("limits: the document's own, else the journal's, else ≈ the journal's unconfirmed; and what's over", () => {
  const j = { limits: { abstract_words: 4, references: 50 }, unverified: { limits: { main_text_words: 10, abstract_words: 200 } } };
  const lim = limitsFor(j, { references: 1 });
  assert.deepEqual(lim.abstract_words, { value: 4, from: "journal" });
  assert.deepEqual(lim.main_text_words, { value: 10, from: "unconfirmed" });
  assert.deepEqual(lim.references, { value: 1, from: "document" });
  const over = overLimits(countParts(doc(), {}, {}), lim).map((o) => o.part);
  assert.deepEqual(over, ["abstract", "main", "references"]);
  // "" : no limit for this document, though the journal has one
  assert.equal(limitsFor(j, { abstract_words: "" }).abstract_words, undefined);
});

test("citations: none counted (prose's own, nor those typed as text), or each as the words it shows", async () => {
  const { withoutTypedCitations } = await import("../src/wordcount.js");
  const strip = (s) => withoutTypedCitations(s).replace(/\s+/g, " ").trim();
  assert.equal(strip("Roots grew (Smith et al., 2020; Lee and Kim 2019a)."), "Roots grew .");
  assert.equal(strip("As shown [1, 3–5] and [12]."), "As shown and .");
  assert.equal(strip("Smith et al. (2020) found it; Jones (2018, 2019) agreed."), "Smith et al. found it; Jones agreed.", "a sentence's names are its words");
  assert.equal(strip("(e.g. WHO 2020), (see de Vries 2018), (Smith 2020a,b), (O’Brien and Smith-Jones, 2017)"), ", , ,");
  const kept = "(Fig. 1) (n = 12) in (2020) [n = 3] (Table 1, 2020)";
  assert.equal(strip(kept), kept, "not citations: left as they are");
  // A paragraph with a prose citation and a typed one
  const d = N.doc.create(null, [h(1, "Introduction"), N.paragraph.create(null, [t("Trees grew fast "), N.citation.create({ keys: ["smith2020"] }),
    t(" as before (Lee and Kim, 2019).")])]);
  const off = countParts(d, {}, {}), on = countParts(d, {}, {}, { citations: true, citeText: () => "(Smith et al., 2020)" });
  assert.equal(off.main, 1 + 5, "the heading and 'Trees grew fast as before': no citations");
  assert.equal(on.main, 1 + 5 + 4 + 4, "with them: the prose citation's four words, the typed one's four");
  assert.equal(countParts(d, {}, {}, { citations: true }).main, 1 + 5 + 1 + 4, "a number's one word when no text is given");
});

// The status bar's "X of Y words" with text selected: the selection counted as the whole
// document's words are (Y: countParts' total)
test("the selection's words: across paragraphs, cut words once, deleted text and citations as the switch says", async () => {
  const { countRange } = await import("../src/wordcount.js");
  const del = schema.marks.deletion.create({ id: 1 });
  const d = N.doc.create(null, [N.title.create(null, t("Leaf shape")), h(1, "Introduction"),
    N.paragraph.create(null, [t("Trees grew fast "), N.citation.create({ keys: ["smith2020"] }), t(" as before (Lee and Kim, 2019). "), schema.text("gone words", [del]), t(" end")]),
    p("second paragraph here")]);
  const all = [{ from: 0, to: d.content.size }];
  // Everything selected: the whole document's count
  assert.equal(countRange(d, all), countParts(d, {}, {}).total);
  assert.equal(countRange(d, all, { citations: true, citeText: () => "(Smith et al., 2020)" }),
    countParts(d, {}, {}, { citations: true, citeText: () => "(Smith et al., 2020)" }).total);
  // Part of a paragraph, the selection starting in the middle of a word: that word counts once
  let start = null;
  d.descendants((n, pos) => { if (start === null && n.isText && n.text.startsWith("Trees")) start = pos; return start === null; });
  assert.equal(countRange(d, [{ from: start + 2, to: start + "Trees grew".length }]), 2, "'ees grew'");
  // Across two paragraphs: "end" and "second paragraph"
  const last = d.content.size - d.lastChild.nodeSize;
  const endAt = last - 1 - "end".length;
  assert.equal(countRange(d, [{ from: endAt, to: last + 1 + "second paragraph".length }]), 3);
  // Deleted text isn't counted; the typed citation is left out unless citations count
  const para = d.child(2), pAt = d.child(0).nodeSize + d.child(1).nodeSize;
  const whole = [{ from: pAt, to: pAt + para.nodeSize }];
  assert.equal(countRange(d, whole), 5 + 1, "'Trees grew fast as before end'");
  assert.equal(countRange(d, whole, { citations: true }), 5 + 1 + 1 + 4);
  // Several ranges (table cells) add up; an empty one is nothing
  assert.equal(countRange(d, [{ from: endAt, to: last - 1 }, { from: last + 1, to: last + 1 + "second".length }, { from: 5, to: 5 }]), 2);
});

test("a limit's note from the journal goes with it: New Phytologist warns above 6,500 and says 6,500–7,500 is usual", () => {
  const data = { limits: { main_text_words: 6500 }, limit_notes: { main_text_words: "Its Full Papers are usually 6,500–7,500 words (author guidelines); prose warns above 6,500." } };
  const lim = limitsFor(data);
  assert.equal(lim.main_text_words.value, 6500);
  assert.ok(lim.main_text_words.note.includes("6,500–7,500"));
  const over = overLimits({ main: 7000 }, lim);
  assert.equal(over.length, 1);
  assert.ok(over[0].note.includes("usually 6,500–7,500"));
  assert.equal(limitsFor(data, { main_text_words: 8000 }).main_text_words.note, undefined, "not on your own limit");
});

// (26 Nov 2026: words as Word counts them, the runs between spaces; "25°C" used to be two words)
test("words as Word counts them: symbols inside a word keep it one word; a dash on its own isn't one", () => {
  assert.equal(countWords("held at ~25°C (A–Ci) in 2000 µmol m⁻² s⁻¹, 1b–x, US$100"), 11);
  assert.equal(countWords("L2/L3 and C>T, x — y – z"), 6);
  assert.equal(countWords("  "), 0);
  const d = N.doc.create(null, [h(1, "Methods"), p("Cooled to 4°C (A–Ci) overnight.")]);
  assert.equal(countParts(d, {}, { methods: true }).main, 1 + 5);
});

// (26 Nov 2026: a reference counted as nothing, and its panel letters, taken into it, with it)
test("a figure or table reference counts as what it prints: Fig. 1a,b two words", () => {
  const xref = (target, panels = "") => N.xref.create({ target, panels });
  const d = N.doc.create(null, [
    h(1, "Results"),
    N.paragraph.create(null, [t("Trees died ("), xref("fig-a", "a,b"), t(") and grew ("), xref("tbl-1"), t(").")]),
    N.figure.create({ id: "fig-a", asset: "a.png", width: 80, height: 40 }, N.figcaption.create(null, t("Legend"))),
    N.table_figure.create({ id: "tbl-1" }, [N.table_caption.create(null, t("Cap")), N.table.create(null, [N.table_row.create(null, [N.table_cell.create(null, p("x"))])])]),
  ]);
  const c = countParts(d, {}, {});
  // Results (1) + "Trees died (Fig. 1a,b) and grew (Table 1)." (8)
  assert.equal(c.main, 1 + 8);
  assert.equal(c.chars.main.spaces, "Results".length + "Trees died (Fig. 1a,b) and grew (Table 1).".length);
  // A selection of the paragraph: the same
  const para = d.child(1), from = d.child(0).nodeSize;
  assert.equal(countRangeFull(d, [{ from: from + 1, to: from + 1 + para.content.size }]).words, 8);
});

// (26 Nov 2026: a real draft's "Supplemental Materials", the bioRxiv template's own name, was main text)
test("a Supplemental Materials section is back matter, as a Supplementary one is", () => {
  const d = N.doc.create(null, [
    h(1, "Main text"), p("one two three"),
    h(1, "Supplemental Materials"), p("Supplemental materials for:"), h(2, "Supplemental figures"), p("four five"),
    h(1, "Supplementary Information"), p("six"),
  ]);
  const c = countParts(d, {}, {});
  assert.equal(c.main, 2 + 3);
  assert.deepEqual(c.sections.map((x) => [x.name, x.part]), [["Main text", "main"], ["Supplemental Materials", "back"], ["Supplementary Information", "back"]]);
});
