// Abbreviations spelled out where they're first used: definitions found in typed text (Schwartz and
// Hearst's way), the first use in each part (abstract, main text, chapters, legends where a journal
// asks), one used too few times printed as its long form, plurals, the journal's abstract rule, the
// exports, the list of abbreviations, and what's used with no definition.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { history } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { docToPandoc, stringify } from "../src/pandoc.js";
import { definitions, expansions, expansionMap, definitionsIn, longFormFor, undefinedAbbreviations, takeInDefinitions, abbreviationList,
  abbrevPlugin, abbrevKey, abbreviationReport, typedDefinitions, takeInTyped, undoAbbrev } from "../src/abbrev.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const p = (s) => N.paragraph.create(null, t(s));
const DEFS = definitions([{ short: "SNP", long: "single-nucleotide polymorphism" }, { short: "QTL", long: "quantitative trait locus" }]);

const plain = (pd) => pd.blocks.map((b) => stringify(b.c.length === 2 && Array.isArray(b.c[1]) ? b.c[1] : b.c)).join(" | ");

test("long forms found as Schwartz and Hearst find them; definitions in typed text", () => {
  assert.equal(longFormFor("we called single-nucleotide polymorphism", "SNP"), "single-nucleotide polymorphism");
  assert.equal(longFormFor("a heat shock protein", "HSP"), "heat shock protein");
  assert.equal(longFormFor("of the genome-wide association study", "GWAS"), "genome-wide association study");
  assert.equal(longFormFor("deoxyribonucleic acid", "DNA"), "deoxyribonucleic acid");
  assert.equal(longFormFor("the trees we saw", "SNP"), null);
  const found = definitionsIn("Each single-nucleotide polymorphisms (SNPs) and a quantitative trait locus (QTL) here.");
  assert.deepEqual(found.map((f) => [f.short, f.long, f.plural]), [["SNP", "single-nucleotide polymorphism", true], ["QTL", "quantitative trait locus", false]]);
});

test("the first use in each part is spelled out; too few uses: the long form; plurals; the journal's abstract rule", () => {
  const doc = N.doc.create(null, [
    N.title.create(null, t("SNP calling")),
    N.abstract.create(null, [p("We found SNPs and one QTL.")]),
    N.heading.create({ level: 1 }, t("Results")),
    p("Each SNP was called; the SNP set was large."),
    p("The QTL mapped to chromosome 1."),
  ]);
  const ex = expansions(doc, DEFS, {});
  const texts = ex.map((e) => e.text);
  assert.deepEqual(texts, ["single-nucleotide polymorphisms", "quantitative trait locus", "single-nucleotide polymorphism (SNP)", "quantitative trait locus"],
    "in the abstract each is used once: long forms; in the main text SNP twice (spelled out once), QTL once (long form)");
  const none = expansions(doc, DEFS, { abstract: "none" });
  assert.equal(none[0].text, "single-nucleotide polymorphisms", "the abstract of a journal that wants none: long forms");
  const plos = expansions(doc, DEFS, { min: 3 });
  assert.equal(plos.find((e) => e.from > 40).kind, "long", "PLOS: fewer than three uses, the long form");
  // The title isn't touched
  assert.ok(!ex.some((e) => e.from < 10));
});

test("legends define their own where the journal asks; a dissertation's chapters too", () => {
  const fig = N.figure.create({ id: "fig-a", asset: "a.png" }, N.figcaption.create(null, t("SNP density along each SNP-rich chromosome, SNP by SNP.")));
  const doc = N.doc.create(null, [p("Each SNP and every SNP."), fig, N.heading.create({ level: 1 }, t("Chapter two")), p("One SNP and another SNP.")]);
  assert.equal(expansions(doc, DEFS, {}).filter((e) => e.kind === "first").length, 1, "by default, once in the main text");
  assert.equal(expansions(doc, DEFS, { legends: true }).filter((e) => e.kind === "first").length, 2, "the legend defines its own");
  assert.equal(expansions(doc, DEFS, {}, true).filter((e) => e.kind === "first").length, 2, "the second chapter defines its own");
});

test("exports: spelled out in the pandoc document, nothing written into the text; the list; undefined ones", () => {
  const doc = N.doc.create(null, [p("Each SNP and every SNP, one QTL; the GWAS found RNA."), N.toc.create({ kind: "abbreviations" })]);
  const ex = expansions(doc, DEFS, {});
  const pd = docToPandoc(doc, {}, { abbrevAt: expansionMap(doc, ex), abbrevList: abbreviationList(doc, DEFS) });
  assert.match(plain(pd), /^Each single-nucleotide polymorphism \(SNP\) and every SNP, one quantitative trait locus; the GWAS found RNA\./);
  assert.equal(pd.blocks[1].t, "Header", "the list's heading");
  assert.equal(pd.blocks[2].t, "Table");
  assert.equal(doc.textContent.includes("single-nucleotide"), false, "the document itself unchanged");
  assert.deepEqual(abbreviationList(doc, DEFS), [["QTL", "quantitative trait locus"], ["SNP", "single-nucleotide polymorphism"]]);
  assert.deepEqual(undefinedAbbreviations(doc, DEFS).map((u) => u.short), ["GWAS"], "RNA needs no definition");
  // Saved as it is: the list stays a list (its contents made only for the pages and exports)
  assert.equal(docToPandoc(doc, {}).blocks[1].t, "Div");
});

test("definitions typed in a document taken in: the text left with the short form", () => {
  const doc = N.doc.create(null, [p("We mapped a quantitative trait locus (QTL) and two single-nucleotide polymorphisms (SNPs)."), p("The QTL held.")]);
  const st = EditorState.create({ doc });
  const res = takeInDefinitions(st);
  assert.deepEqual(res.defined.map((d) => d.short), ["QTL", "SNP"]);
  assert.equal(st.apply(res.tr).doc.firstChild.textContent, "We mapped a QTL and two SNPs.");
});

test("a definition written out by hand isn't spelled out again", () => {
  const defs = definitions([{ short: "HSP", long: "heat shock protein" }]);
  const doc = N.doc.create(null, [p("A heat shock protein (HSP) rose; the HSP fell, and HSP levels too.")]);
  assert.deepEqual(expansions(doc, defs, {}), [], "its first use is its own definition, written out");
});

// (the rework of 22 Nov: the page shows what prints, a pane lists each, a typed definition only offered)

test("the pane's report: each abbreviation's uses, and where it's spelled out in each part", () => {
  const doc = N.doc.create(null, [
    N.title.create(null, t("SNP calling")),
    N.abstract.create(null, [p("We found SNPs and one QTL.")]),
    N.heading.create({ level: 1 }, t("Results")),
    p("Each SNP was called; the SNP set was large."),
    p("A heat shock protein (HSP) and the HSP."),
  ]);
  const defs = definitions([{ short: "SNP", long: "single-nucleotide polymorphism" }, { short: "QTL", long: "quantitative trait locus" }, { short: "HSP", long: "heat shock protein" }, { short: "GWAS", long: "genome-wide association study" }]);
  const r = abbreviationReport(doc, defs, {});
  assert.deepEqual(r.map((x) => x.def.short), ["GWAS", "HSP", "QTL", "SNP"]);
  const by = Object.fromEntries(r.map((x) => [x.def.short, x]));
  assert.equal(by.GWAS.uses.length, 0);
  assert.equal(by.SNP.uses.length, 3);
  assert.deepEqual(by.SNP.parts.map((x) => [x.part, x.kind]), [["abstract", "long"], ["main", "first"]]);
  assert.deepEqual(by.QTL.parts.map((x) => [x.part, x.kind]), [["abstract", "long"]]);
  assert.deepEqual(by.HSP.parts.map((x) => [x.part, x.kind]), [["main", "typed"]]);
  // (the steps of Previous / Next: in document order)
  assert.ok(by.SNP.uses.every((u, i) => i === 0 || u.from > by.SNP.uses[i - 1].from));
  assert.equal(doc.textBetween(by.SNP.uses[1].from, by.SNP.uses[1].to), "SNP");
});

test("definitions typed out in the text are listed for Add; one defined the same way isn't", () => {
  const doc = N.doc.create(null, [p("A quantitative trait locus (QTL) and a heat shock protein (HSP).")]);
  const got = typedDefinitions(doc, (s) => (s === "HSP" ? "heat shock protein" : null));
  assert.deepEqual(got.map((d) => [d.short, d.long]), [["QTL", "quantitative trait locus"]]);
  assert.equal(doc.textBetween(got[0].from, got[0].to), "quantitative trait locus (QTL)");
});

test("typing a definition only offers it; Add takes it in, Backspace straight after puts it back", async () => {
  const offers = [];
  let defs = new Map();
  const plugin = abbrevPlugin({ on: () => true, definitions: () => defs, rules: () => ({}), byChapter: () => false, offer: (d) => offers.push(d) });
  let state = EditorState.create({ doc: N.doc.create(null, [N.paragraph.create()]), plugins: [history(), plugin] });
  state = state.apply(state.tr.setSelection(TextSelection.atEnd(state.doc)));
  const view = { get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  for (const ch of "We called single-nucleotide polymorphism (SNP)") {
    const { from, to } = state.selection;
    if (!plugin.props.handleTextInput(view, from, to, ch)) view.dispatch(state.tr.insertText(ch, from, to));
    await Promise.resolve();
  }
  await Promise.resolve();
  assert.equal(state.doc.textContent, "We called single-nucleotide polymorphism (SNP)", "nothing taken in unasked");
  assert.equal(offers.length, 1);
  assert.deepEqual([offers[0].short, offers[0].long], ["SNP", "single-nucleotide polymorphism"]);
  // Add: defined, and the text the short form; the page then shows "single-nucleotide polymorphism (SNP)"
  defs = definitions([{ short: "SNP", long: "single-nucleotide polymorphism" }]);
  let undefined_ = false;
  assert.equal(takeInTyped(view, offers[0], () => { undefined_ = true; }), true);
  assert.equal(state.doc.textContent, "We called SNP");
  const decos = abbrevKey.getState(state).decos.find();
  assert.ok(decos.length >= 2);
  // Backspace straight after: what was typed, and the definition taken out again
  assert.equal(undoAbbrev(state, (tr) => view.dispatch(tr)), true);
  assert.equal(state.doc.textContent, "We called single-nucleotide polymorphism (SNP)");
  assert.equal(undefined_, true);
  // (text changed since the offer: Add does nothing)
  assert.equal(takeInTyped(view, { ...offers[0], from: 1, to: 5 }), false);
});
