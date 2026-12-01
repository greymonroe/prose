// The submission form helper's fields (formfields.js) and the journal comparison (journalfit.js)
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { formFields, abstractText, titleOf } from "../src/formfields.js";
import { fitFor, compareJournals, figureSizes } from "../src/journalfit.js";
import { countParts } from "../src/wordcount.js";

const N = schema.nodes;
const h = (text, level = 1) => N.heading.create({ level }, schema.text(text));
const p = (text) => N.paragraph.create(null, schema.text(text));
const fig = (id, width, height = 100) => N.figure.create({ id, asset: "x.pdf", width, height }, [N.figcaption.create(null, schema.text("A legend."))]);
const words = (k) => Array.from({ length: k }, (_, i) => `w${i}`).join(" ");

const META = { authors: [{ given: "Ana", family: "Lopez", affiliation: "1,2", corresponding: true, email: "ana@example.edu", orcid: "0000-0001-2345-6789" },
  { given: "Li", family: "Wei", affiliation: "2" }],
affiliations: [{ id: "1", name: "Department of Plant Sciences, A University" }, { id: "2", name: "Institute of Trees" }],
keywords: ["trees", "genomes"], "running-head": "Trees and genomes",
statements: { competing: { none: true }, data: "At Dryad." } };

const DOC = () => N.doc.create(null, [N.title.create(null, schema.text("A study of trees")),
  N.abstract.create(null, [p("First part."), p("Second part.")]),
  h("Introduction"), p(words(300)), h("Results"), p(words(500)), fig("fig-1", 85), fig("fig-2", 200, 260), h("Discussion"), p(words(200)), h("References")]);

test("the fields a submission system asks for, each ready to copy", () => {
  const doc = DOC();
  assert.equal(titleOf(doc), "A study of trees");
  assert.equal(abstractText(doc), "First part.\n\nSecond part.");
  const groups = formFields({ doc, meta: META, counts: countParts(doc, META, {}), supplementItems: 3,
    reviewers: { suggested: [{ name: "R. One", institution: "B University", email: "r@b.edu", expertise: "grafting" }], excluded: [] } });
  const get = (g, label) => (groups.find((x) => x.group === g) || { fields: [] }).fields.find((f) => f.label === label)?.text;
  assert.deepEqual(groups.map((g) => g.group), ["Manuscript", "Authors", "Author 1: Ana Lopez", "Author 2: Li Wei", "Counts", "Statements", "Reviewers"]);
  assert.equal(get("Manuscript", "Keywords"), "trees; genomes");
  assert.equal(get("Manuscript", "Short title"), "Trees and genomes");
  assert.equal(get("Authors", "All authors, in order"), "Ana Lopez, Li Wei");
  assert.equal(get("Authors", "Corresponding author"), "Ana Lopez, ana@example.edu");
  assert.equal(get("Author 1: Ana Lopez", "Affiliation"), "Department of Plant Sciences, A University; Institute of Trees");
  assert.equal(get("Author 1: Ana Lopez", "ORCID"), "0000-0001-2345-6789");
  assert.equal(get("Author 2: Li Wei", "Email"), undefined);   // (nothing to copy: left out)
  assert.equal(get("Counts", "Words in the main text"), "1,003")   // (the headings count);
  assert.equal(get("Counts", "Figures"), "2");
  assert.equal(get("Counts", "Supplementary figures and tables"), "3");
  assert.equal(get("Statements", "Competing interests"), "The authors declare no competing interests.");
  assert.equal(get("Statements", "Funding"), undefined);
  assert.equal(get("Reviewers", "Suggested reviewers"), "R. One, B University, r@b.edu, grafting");
  assert.equal(get("Reviewers", "Reviewers to exclude"), undefined);
  // An abstract typed as a section
  const sec = N.doc.create(null, [N.title.create(null, schema.text("T")), h("Abstract"), p("Only part."), h("Introduction"), p("i")]);
  assert.equal(abstractText(sec), "Only part.");
});

const J = (key, name, extra) => ({ key, name, paper: "a4", latex: true, citation_format: "numeric", figure_widths_mm: { single: 89, double: 183 }, figure_depth_mm: 247,
  structure: { front: [], body: [["introduction", "Introduction"], ["results", "Results"], ["discussion", "Discussion"]], back: [["references", "References"]] },
  word_limits: { limits: {}, count: {} }, ...extra });

test("journals side by side: what each would take", () => {
  const doc = DOC();
  assert.deepEqual(figureSizes(doc).map((f) => [f.id, f.width, f.height]), [["fig-1", 85, 100], ["fig-2", 200, 260]]);
  const roomy = fitFor(J("a", "Roomy", { figure_widths_mm: { full: 210 }, figure_depth_mm: 280 }), doc, META);
  assert.equal(roomy.work, 0);
  const tight = fitFor(J("b", "Tight", {
    word_limits: { limits: { main_text_words: 800, figures: 1 }, count: {} },
    structure: { front: [], body: [["introduction", "Background"], ["results", "Results"], ["discussion", "Discussion"]],
      back: [["references", "References"], ["data_availability", "Data availability", { required: true }]] } }), doc, META);
  assert.deepEqual(tight.over.map((o) => [o.count, o.limit]), [[1003, 800], [2, 1]]);
  assert.deepEqual(tight.missing, ["Data availability"]);
  assert.equal(tight.renamed, 1);
  assert.equal(tight.wide, 1);
  assert.equal(tight.deep, 1);
  assert.equal(tight.work, 2 + 1 + 1 + 1 + 1);
  const order = compareJournals([J("b", "Tight", tight && { word_limits: { limits: { main_text_words: 800 }, count: {} } }), J("z", "Zed", { figure_widths_mm: { full: 210 }, figure_depth_mm: 280 }),
    J("a", "Alpha", { figure_widths_mm: { full: 210 }, figure_depth_mm: 280 })], doc, META, {}, "z");
  assert.deepEqual(order.map((f) => f.key), ["z", "a", "b"]);   // (the least work first; the document's own journal first among equals)
  // bioRxiv: any width up to 180 mm, past its widest preset (177.8 mm); deeper than 241.3 mm is too deep
  const bx = (w) => fitFor(J("x", "bioRxiv", { figure_widths_mm: { "one column": 85.7, "full width": 177.8 }, figure_any_width: true,
    figure_max_width_mm: w, figure_depth_mm: 241.3 }), doc, META);
  assert.deepEqual([bx(200).wide, bx(200).deep, bx(180).wide], [0, 1, 1], "fig-2: 200 × 260 mm");
});
