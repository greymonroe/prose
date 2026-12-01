// Keep capitals in Find and Replace: the replacement takes the found text's capitals; acronyms,
// gene symbols and words with capitals inside stay as typed; only capitals change, never length.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { keepCase, typedLower } from "../src/keepcase.js";
import { searchPlugin, setSearch, replaceAll, replaceCurrent, findFirst, findAll } from "../src/search.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const doc = (...paras) => N.doc.create(null, [N.title.create(null, t("Find")), ...paras.map((p) => N.paragraph.create(null, p))]);
const k = (found, typed, query = found.toLowerCase(), mode = "plain") => keepCase(found, typed, { query, mode });

test("found with a capital first letter: the replacement's first letter a capital", () => {
  assert.equal(k("Gene", "locus"), "Locus");
  assert.equal(k("Gene", "allele frequency"), "Allele frequency");
  assert.equal(k("Gene expression", "transcript abundance", "gene expression"), "Transcript abundance");
  assert.equal(k("Gene", "Locus"), "Locus", "already a capital");
  assert.equal(k("Gene", "DNA"), "DNA");
  // (a word with capitals of its own stays as typed, even at a sentence start)
  assert.equal(k("Gene", "mRNA"), "mRNA");
  assert.equal(k("Gene", "iPhone"), "iPhone");
  assert.equal(k("Gene", "eQTL"), "eQTL");
  assert.equal(k("Gene", "pH"), "pH");
  // (a replacement starting with a number: as typed)
  assert.equal(k("Gene", "3' end"), "3' end");
});

test("found starting lower case: an ordinary capitalised word goes lower case; acronyms and mixed case stay", () => {
  assert.equal(k("gene", "Locus"), "locus");
  assert.equal(k("gene", "Allele frequency"), "allele frequency");
  assert.equal(k("gene", "Allele-specific expression"), "allele-specific expression");
  assert.equal(k("gene", "locus"), "locus");
  for (const w of ["DNA", "SNPs", "iPhone", "RNA-seq", "PacBio", "Hi-C", "B73", "X", "TP53", "McClintock"]) {
    assert.equal(k("gene", w), w, w);
  }
  // (species and genera typed with their capital are ordinary capitalised words: lower case after
  // a lower-case match, as the rule says; a binomial's second word is untouched)
  assert.equal(k("plant", "Helianthus annuus"), "helianthus annuus");
});

test("found in capitals: the replacement in capitals when the search was typed in lower or mixed case", () => {
  assert.equal(k("GENE", "locus", "gene"), "LOCUS");
  assert.equal(k("GENE", "Allele frequency", "Gene"), "ALLELE FREQUENCY");
  assert.equal(k("GENE-LEVEL", "locus-level", "gene-level"), "LOCUS-LEVEL");
  // (the search typed in capitals: an acronym; the replacement as typed)
  assert.equal(k("DNA", "RNA-seq", "DNA"), "RNA-seq");
  assert.equal(k("SNP", "variant", "SNP"), "variant");
  // (wildcards and regular expressions: \d, \b, [a-z] are not typed letters)
  assert.equal(k("ABC1", "locus", "[a-z]@[0-9]", "wildcards"), "locus");
  assert.equal(k("ABC1", "locus", "\\b\\w+\\d\\b", "regex"), "locus");
  assert.equal(k("ABC1", "locus", "abc\\d", "regex"), "LOCUS");
  assert.equal(typedLower("\\p{Lu}+", "regex"), false);
  assert.equal(typedLower("\\p{Lu}+", "plain"), true, "plain text: every letter typed counts");
});

test("one letter or none: as typed", () => {
  assert.equal(k("A", "locus"), "locus");
  assert.equal(k("a", "Locus"), "Locus");
  assert.equal(k("(A)", "locus"), "locus");
  assert.equal(k("1984", "Locus"), "Locus");
  assert.equal(k("—", "Locus"), "Locus");
  assert.equal(k("Gene", ""), "");
});

test("letters beyond A–Z: Ångström, accents, ß and İ keep their length", () => {
  assert.equal(k("Gene", "ångström"), "Ångström");
  assert.equal(k("gene", "Ångström"), "ångström");
  assert.equal(k("GENE", "ångström", "gene"), "ÅNGSTRÖM");
  assert.equal(k("Élan", "état"), "État");
  assert.equal(k("GENE", "straße", "gene"), "STRAßE", "ß stays one letter (no SS)");
  assert.equal(k("gene", "İstanbul"), "İstanbul", "İ stays (its lower case is two characters)");
  for (const [f, r, q] of [["GENE", "straße", "gene"], ["gene", "İzmir"], ["Gene", "ﬁsh"]]) {
    assert.equal([...k(f, r, q)].length, [...r].length);
    assert.equal(k(f, r, q).length, r.length);
  }
});

test("hyphens, quotes and brackets around the match or the replacement", () => {
  assert.equal(k("(Gene", "(locus"), "(Locus");
  assert.equal(k("“Gene", "“locus", "“gene"), "“Locus");
  assert.equal(k("(gene", "(Locus"), "(locus");
  assert.equal(k("Gene", "‘locus’"), "‘Locus’");
  assert.equal(k("Gene-level", "locus-level"), "Locus-level");
  assert.equal(k("gene-level", "Locus-level"), "locus-level");
  assert.equal(k("(GENE)", "(locus)", "(gene)"), "(LOCUS)");
});

// In the document: Replace All and Replace with Keep capitals, groups, formatting, tracked changes
const setup = (...paras) => {
  let state = EditorState.create({ schema, doc: doc(...paras), plugins: [searchPlugin()] });
  const view = { get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  return view;
};
const body = (view) => view.state.doc.lastChild.textContent;

test("Replace All: Gene/gene/GENE → Locus/locus/LOCUS; off: as typed; DNA stays DNA", () => {
  let view = setup([t("Gene one. gene two. GENE three.")]);
  setSearch(view, "gene", {});
  assert.equal(replaceAll(view, "locus", { keepCase: true }), 3);
  assert.equal(body(view), "Locus one. locus two. LOCUS three.");
  view = setup([t("Gene one. gene two. GENE three.")]);
  setSearch(view, "gene", {});
  replaceAll(view, "locus", { keepCase: false });
  assert.equal(body(view), "locus one. locus two. locus three.");
  view = setup([t("Dna was extracted. The dna was clean.")]);
  setSearch(view, "dna", {});
  replaceAll(view, "DNA", { keepCase: true });
  assert.equal(body(view), "DNA was extracted. The DNA was clean.");
  // (Match case on: only "gene" found, still made to fit)
  view = setup([t("Gene one. gene two.")]);
  setSearch(view, "gene", { caseSensitive: true });
  replaceAll(view, "Locus", { keepCase: true });
  assert.equal(body(view), "Gene one. locus two.");
});

test("Replace one at a time, wildcard groups, formatting kept, tracked changes untouched", () => {
  let view = setup([t("Gene one and gene two.")]);
  setSearch(view, "gene", {});
  findFirst(view);
  replaceCurrent(view, "locus", { keepCase: true });
  replaceCurrent(view, "locus", { keepCase: true });
  assert.equal(body(view), "Locus one and locus two.");
  // Wildcards with groups: the rule on the whole result (only its first letter changes; a group
  // keeps the capitals it was found with)
  view = setup([t("Leaf area and leaf size.")]);
  setSearch(view, "(<leaf>) ([a-z]@>)", { mode: "wildcards" });
  replaceAll(view, "\\2 of the \\1", { mode: "wildcards", keepCase: true });
  assert.equal(body(view), "Area of the Leaf and size of the leaf.");
  // Replacing with formatting: the whole replacement bold, its capitals kept
  view = setup([t("Gene here.")]);
  setSearch(view, "gene", {});
  replaceAll(view, "locus", { keepCase: true, format: { bold: true } });
  assert.equal(body(view), "Locus here.");
  assert.deepEqual(findAll(view.state.doc, "", { format: { bold: true } }).map((m) => m.text), ["Locus"]);
  // A deleted (tracked) word is not searched, and stays as it was
  view = setup([t("GENE", [M.deletion.create({ id: "d1", author: "M", date: "" })]), t(" Gene two.")]);
  setSearch(view, "gene", {});
  assert.equal(replaceAll(view, "locus", { keepCase: true }), 1);
  assert.equal(body(view), "GENE Locus two.");
});
