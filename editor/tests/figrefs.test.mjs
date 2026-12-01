// Typed figure references in the template's form: found in the text, linked to the figures that are
// placed (live, so they relabel and renumber), and the rest rewritten as text; as you type, and when
// switching templates
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { findRefs, blockText, contextFor, convert, planTyping, applyOps, otherPaper, formsOf, supplementaryFigures } from "../src/figrefs.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";
import { labelStyle, numberingStyle } from "../src/numbering.js";

const N = schema.nodes, M = schema.marks;
const NATURE = { label: "Fig.", look: {}, figure_refs: { main: ["Fig.", "Figs."], supp: { one: ["Supplementary Fig. ", ""], many: ["Supplementary Figs. ", ""], s: false } } };
const BIORXIV = { label: "Figure", look: { "xref-bold": true }, figure_refs: { main: ["Figure", "Figures"], supp: null } };
const SCIENCE = { label: "Fig.", look: {}, figure_refs: { main: ["Fig.", "Figs."], supp: { one: ["fig. ", ""], many: ["figs. ", ""], s: true } } };
const PLOS = { label: "Fig", look: {}, figure_refs: { main: ["Fig", "Figs"], supp: { one: ["", " Fig"], many: ["", " Figs"], s: true } } };
const THESIS = { label: "Figure", look: {}, thesis: true, figure_refs: { main: ["Figure", "Figures"], supp: null } };
// (legends say Figure, the text Fig.; the plural without a full stop, as Horticulture Research has them)
const HORT = { label: "Figure", look: {}, figure_refs: { main: ["Fig.", "Figs"], supp: { one: ["Fig. ", ""], many: ["Figs ", ""], s: true } } };
const NEWPHYT = { label: "Fig.", look: {}, figure_refs: { main: ["Fig.", "Figs"], supp: { one: ["Fig. ", ""], many: ["Figs ", ""], s: true, first: "Supporting Information " } } };

const fig = (id) => N.figure.create({ id, asset: "a.pdf", width: 89, height: 50 }, N.figcaption.create(null, schema.text("A figure.")));
const para = (...parts) => N.paragraph.create(null, parts.map((p) => (typeof p === "string" ? schema.text(p) : p)));
const docOf = (...blocks) => N.doc.create(null, [N.title.create(null, schema.text("T")), ...blocks]);
const kinds = (s) => findRefs(s).map((r) => `${r.kind}:${s.slice(r.start, r.end)}`);
// A paragraph read back: text as itself, a cross-reference as [target form]
const read = (node) => {
  let out = "";
  node.forEach((c) => { out += c.isText ? c.text : c.type === N.xref ? `[${c.attrs.target} ${c.attrs.form}]` : "?"; });
  return out;
};

test("references found: main figures with panels and ranges, supplementary in each journal's form, and what's left alone", () => {
  assert.deepEqual(kinds("As Fig. 2 shows (Figs. 2 and 3; Figures 4–6, FIGURE 7a,b)."),
    ["main:Fig. 2", "main:Figs. 2 and 3", "main:Figures 4–6", "main:FIGURE 7a,b"]);
  assert.deepEqual(kinds("Fig. S3, Supplementary Figure 3, SI Appendix, Fig. S2, S3 Fig and S4 and S5 Figs."),
    ["supp:Fig. S3", "supp:Supplementary Figure 3", "supp:SI Appendix, Fig. S2", "supp:S3 Fig", "supp:S4 and S5 Figs"]);
  assert.deepEqual(kinds("(supplementary figs. S3 and S4, Supplementary Material online)"), ["supp:supplementary figs. S3 and S4, Supplementary Material online"]);
  // (Nature's Extended Data: supplementary of its own kind; BMC's file numbers can't be made up)
  assert.deepEqual(kinds("Extended Data Fig. 3 and Additional file 1: Fig. S2"), ["supp:Extended Data Fig. 3", "keep:Additional file 1: Fig. S2"]);
  // (a singular label joins only a range: "and 30 trees" isn't a figure)
  assert.deepEqual(kinds("in Fig. 2 and 30 trees, and Fig. 2–4"), ["main:Fig. 2", "main:Fig. 2–4"]);
  assert.deepEqual(kinds("a Figure legend, Figures in 2023, configures 2 things"), []);
});

test("another paper's figure is left as text", () => {
  const t = (s) => { const r = findRefs(s)[0]; return otherPaper(s, r.start, r.end); };
  assert.equal(t("(Smith et al., Fig. 2)"), true);
  assert.equal(t("(ref. 12, Fig. 3)"), true);
  assert.equal(t("as in their Fig. 2"), true);
  assert.equal(t("Fig. 2 of Smith et al. shows it"), true);
  assert.equal(t("(, Fig. 2)"), true);
  assert.equal(t("Trees branch (Fig. 2)."), false);
  assert.equal(t("Smith et al. found it. Fig. 2 shows ours."), false);
});

test("switching to Nature: placed figures linked (Fig. 2; Figs. 1 and 2), the rest as text in Nature's form", () => {
  const doc = docOf(
    para("As Figure 1 shows (Figures 1 and 2), Figure 5 isn't placed yet; see Figure 2a and (Smith et al., Figure 2)."),
    fig("fig-one"), fig("fig-two"));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, NATURE));
  assert.ok(res);
  assert.equal(read(res.tr.doc.child(1)),
    "As [fig-one label] shows ([fig-one plural] and [fig-two number]), Fig. 5 isn't placed yet; see [fig-two label]a and (Smith et al., Fig. 2).");
  assert.deepEqual([res.linked, res.rewritten], [3, 2]);
  // (again: nothing more to do)
  assert.equal(convert(EditorState.create({ schema, doc: res.tr.doc }), contextFor(res.tr.doc, NATURE)), null);
});

test("supplementary figures in each journal's own form; a journal's form not confirmed leaves them as typed", () => {
  const doc = docOf(para("See Fig. S3 and Supplementary Figs. 4–5. S6 Fig shows more."));
  const to = (j) => {
    const res = convert(EditorState.create({ schema, doc }), contextFor(doc, j));
    return res ? res.tr.doc.child(1).textContent : doc.child(1).textContent;
  };
  assert.equal(to(NATURE), "See Supplementary Fig. 3 and Supplementary Figs. 4–5. Supplementary Fig. 6 shows more.");
  assert.equal(to(SCIENCE), "See fig. S3 and figs. S4–S5. Fig. S6 shows more.");
  assert.equal(to(PLOS), "See S3 Fig and S4–S5 Figs. S6 Fig shows more.");
  assert.equal(to(BIORXIV), "See Fig. S3 and Supplementary Figs. 4–5. S6 Fig shows more.");
});

test("the text's own forms, apart from the legends' label: Horticulture Research's Fig. and Figs; New Phytologist's first Supporting Information", () => {
  const doc = docOf(para("Figures 1 and 2 (Figure 1) and Figures 7 and 8, with Figure S2 and Supplementary Figures 3–4."), fig("fig-one"), fig("fig-two"));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, HORT));
  assert.equal(read(res.tr.doc.child(1)), "[fig-one plural] and [fig-two number] ([fig-one label]) and Figs 7 and 8, with Fig. S2 and Figs S3–S4.");
  const np = convert(EditorState.create({ schema, doc }), contextFor(doc, NEWPHYT));
  assert.equal(read(np.tr.doc.child(1)), "[fig-one plural] and [fig-two number] ([fig-one label]) and Figs 7 and 8, with Supporting Information Fig. S2 and Figs S3–S4.");
  // (a table first: it gets the words, not the figure)
  const tableFirst = docOf(para("See Table S1, then Supporting Information Fig. S2."));
  assert.equal(convert(EditorState.create({ schema, doc: tableFirst }), contextFor(tableFirst, NEWPHYT)).tr.doc.child(1).textContent, "See Table S1, then Fig. S2.");
});

test("where a reference stands: spelled out at a sentence's start (Nature), outside parentheses (Genome Research); Science's ranges with 'to'", () => {
  const NAT = { ...NATURE, figure_refs: { ...NATURE.figure_refs, start: ["Figure", "Figures"] } };
  const GR = { label: "Figure", look: {}, figure_refs: { main: ["Fig.", "Figs."], outside: ["Figure", "Figures"],
    supp: { one: ["Supplemental Fig. ", ""], many: ["Supplemental Figs. ", ""], s: true, outside: { one: ["Supplemental Figure ", ""], many: ["Supplemental Figures ", ""] } } } };
  const SCI = { ...SCIENCE, figure_refs: { ...SCIENCE.figure_refs, range: " to " } };
  const doc = docOf(para("Fig. 7 shows it. In Fig. 8 (Figs. 7–9) and Fig. S2 (Fig. S3) it grows."));
  const to = (j) => convert(EditorState.create({ schema, doc }), contextFor(doc, j)).tr.doc.child(1).textContent;
  assert.equal(to(NAT), "Figure 7 shows it. In Fig. 8 (Figs. 7–9) and Supplementary Fig. 2 (Supplementary Fig. 3) it grows.");
  assert.equal(to(GR), "Figure 7 shows it. In Figure 8 (Figs. 7–9) and Supplemental Figure S2 (Supplemental Fig. S3) it grows.");
  assert.equal(to(SCI), "Fig. 7 shows it. In Fig. 8 (Figs. 7 to 9) and fig. S2 (fig. S3) it grows.");
  // (and back: a range with "to" an en dash again)
  const sci = docOf(para("(figs. S2 to S4; Figs. 7 to 9)"));
  assert.equal(convert(EditorState.create({ schema, doc: sci }), contextFor(sci, NATURE)).tr.doc.child(1).textContent, "(Supplementary Figs. 2–4; Figs. 7–9)");
});

test("bold, as the template has references: on in bioRxiv; off again in Nature after bioRxiv", () => {
  const strong = M.strong.create();
  const doc = docOf(para("See (", schema.text("Figure 5", [strong]), ") and Figure 1."), fig("fig-one"));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, NATURE, { boldFrom: true }));
  const p = res.tr.doc.child(1);
  assert.equal(read(p), "See (Fig. 5) and [fig-one label].");
  let bold = false;
  p.forEach((c) => { if (M.strong.isInSet(c.marks)) bold = true; });
  assert.equal(bold, false);
  const back = convert(EditorState.create({ schema, doc: p.type === N.paragraph ? res.tr.doc : doc }), contextFor(res.tr.doc, BIORXIV, { boldFrom: false }));
  const q = back.tr.doc.child(1);
  assert.equal(q.textContent, "See (Figure 5) and .");
  const five = []; q.forEach((c) => { if (c.isText && M.strong.isInSet(c.marks)) five.push(c.text); });
  assert.deepEqual(five, ["Figure 5"]);
});

test("a cross-reference with numbers typed after it: those linked too, the first made plural", () => {
  const doc = docOf(para("See ", N.xref.create({ target: "fig-one" }), " and 2."), fig("fig-one"), fig("fig-two"));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, NATURE));
  assert.equal(read(res.tr.doc.child(1)), "See [fig-one plural] and [fig-two number].");
  // On its own again: the singular
  const lone = docOf(para("See ", N.xref.create({ target: "fig-one", form: "plural" }), " now."), fig("fig-one"));
  assert.equal(read(convert(EditorState.create({ schema, doc: lone }), contextFor(lone, NATURE)).tr.doc.child(1)), "See [fig-one label] now.");
});

test("as you type: the reference the typing finishes (not while its number goes on); a dissertation's 2.1", () => {
  const typed = (journal, text, key) => {
    let doc = docOf(para(text), fig("fig-one"), fig("fig-two"));
    if (journal.thesis) doc = N.doc.create(null, [N.title.create(null, schema.text("T")), N.heading.create({ level: 1 }, schema.text("Intro")), N.heading.create({ level: 1 }, schema.text("Two")), para(text), fig("fig-one")]);
    numberingStyle.byChapter = !!journal.thesis;
    const p = journal.thesis ? 3 : 1;
    let pos = 0; for (let i = 0; i < p; i++) pos += doc.child(i).nodeSize;
    const end = pos + 1 + doc.child(p).content.size;
    const state = EditorState.create({ schema, doc, selection: TextSelection.create(doc, end) });
    const plan = planTyping(state, end, key, contextFor(doc, journal));
    numberingStyle.byChapter = false;
    if (!plan) return null;
    const after = state.apply(state.tr.insertText(key, end));
    return read(applyOps(after.tr, plan.ops).doc.child(p));
  };
  assert.equal(typed(NATURE, "as in Figure 2", " "), "as in [fig-two label] ");
  assert.equal(typed(NATURE, "as in Figure 2", "a"), "as in [fig-two label]a");
  assert.equal(typed(NATURE, "as in Figure 2", "1"), null);
  assert.equal(typed(NATURE, "as in Figs. 7", ")"), null);   // (Nature's form already; the typed plural kept while it may go on)
  assert.equal(typed(BIORXIV, "as in Figs. 7", " "), "as in Figures 7 ");
  assert.equal(typed(NATURE, "as in Figure 7", ")"), "as in Fig. 7)");
  assert.equal(typed(NATURE, "Fig. S3", " "), "Supplementary Fig. 3 ");
  assert.equal(typed(THESIS, "as in Fig. 2.1", "."), null);   // (could be 2.1.x... no: waits for what follows a full stop)
  assert.equal(typed(THESIS, "as in Fig. 2.1", " "), "as in [fig-one label] ");
});

test("forms survive the round trip: Figs. 2 (a Span.xref-plural) and 3 (pandoc's -@)", () => {
  const doc = docOf(para("See ", N.xref.create({ target: "fig-one", form: "plural" }), " and ", N.xref.create({ target: "fig-two", form: "number" }), "."), fig("fig-one"), fig("fig-two"));
  const pd = docToPandoc(doc, {});
  const back = pandocToDoc(pd).doc;
  let p = null; back.forEach((n) => { if (!p && n.type === N.paragraph) p = n; });
  assert.equal(read(p), "See [fig-one plural] and [fig-two number].");
});

test("the template's forms: plural labels; bold and supplementary from the journal", () => {
  assert.deepEqual([formsOf({ label: "Fig." }).figs, formsOf({ label: "Fig" }).figs, formsOf({ label: "Figure" }).figs], ["Figs.", "Figs", "Figures"]);
  assert.equal(formsOf(BIORXIV).bold, true);
  assert.equal(blockText(para("a", N.xref.create({ target: "fig-one" }), "b")), "ab");
  labelStyle.fig = "Fig.";
});

// ---------------------------------------------------------------------------------------------
// Panels, lists and Nature's Extended Data, each journal's way
const P = (style, kase = null) => ({ case: kase, style });
const J = (main, extra = {}) => ({ label: main[0], look: {}, figure_refs: { main, ...extra } });
const NATP = J(["Fig.", "Figs."], { start: ["Figure", "Figures"], list: "and", panels: P({ one: "closed", many: "closed", list: ",", range: "–" }, "lower"),
  supp: { one: ["Supplementary Fig. ", ""], many: ["Supplementary Figs. ", ""], s: false },
  extended: { one: ["Extended Data Fig. ", ""], many: ["Extended Data Figs. ", ""], s: false } });
const SCIP = J(["Fig.", "Figs."], { range: " to ", list: "serial", panels: P({ one: "closed", many: "comma", list: "serial", range: " to " }, "upper"),
  supp: { one: ["fig. ", ""], many: ["figs. ", ""], s: true } });
const PNASP = J(["Fig.", "Figs."], { panels: P({ one: "closed", many: "space", list: "serial", range: "–" }, "upper") });
const CELLP = J(["Figure", "Figures"], { list: "serial", panels: P({ repeat: true, list: "serial", range: "–", plural: "any" }, "upper") });
const MOLP = J(["Figure", "Figures"], { panels: P({ repeat: true, list: "and", range: "–", plural: "list" }, "upper") });
const NPP = J(["Fig.", "Figs"], { panels: P({ one: "closed", many: "closed", list: ",", range: "–", outside: { one: "paren", many: "paren" } }, "lower") });
const GRP = J(["Fig.", "Figs."], { outside: ["Figure", "Figures"], list: "commas", panels: P({ one: "closed", many: "closed", list: ",", range: "–", outside: { many: "comma", list: "and" } }, "upper") });
const GENP = J(["Figure", "Figures"], { panels: P(null, "lower") });
const rewrite = (text, j, extra = {}) => {
  const doc = docOf(para(text));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, j, extra));
  return res ? res.tr.doc.child(1).textContent : text;
};

test("panels in each journal's way: Nature's 2a,b; Science's 2, A and B; PNAS's 2 A and B; Cell's Figures 2A and 2B", () => {
  const text = "In Fig. 2a,b and Fig. 3a–c, also Fig. 4a and Fig. 5a,c,e.";
  assert.equal(rewrite(text, SCIP), "In Fig. 2, A and B and Fig. 3, A to C, also Fig. 4A and Fig. 5, A, C, and E.");
  assert.equal(rewrite(text, PNASP), "In Fig. 2 A and B and Fig. 3 A–C, also Fig. 4A and Fig. 5 A, C, and E.");
  assert.equal(rewrite(text, CELLP), "In Figures 2A and 2B and Figures 3A–3C, also Figure 4A and Figures 5A, 5C, and 5E.");
  assert.equal(rewrite(text, MOLP), "In Figures 2A and 2B and Figure 3A–3C, also Figure 4A and Figures 5A, 5C and 5E.");
  // (and back to Nature from each)
  assert.equal(rewrite("In Fig. 2, A and B and Fig. 3, A to C.", NATP), "In Fig. 2a,b and Fig. 3a–c.");
  assert.equal(rewrite("In Fig. 2 C and D.", NATP), "In Fig. 2c,d.");
  assert.equal(rewrite("In Figures 2A and 2B and Figures 3A–3C.", NATP), "In Fig. 2a,b and Fig. 3a–c.");
});

test("where a reference stands decides its panels too: New Phytologist's Fig. 2(b) but (Fig. 4b,c); Genome Research's Figure 2, A and B but (Fig. 2C,D)", () => {
  assert.equal(rewrite("as shown in Figure 2B and (Figure 4B,C)", NPP), "as shown in Fig. 2(b) and (Fig. 4b,c)");
  assert.equal(rewrite("as shown in Fig. 2a,b and (Fig. 2c,d; Figs. 3 and 4)", GRP), "as shown in Figure 2, A and B and (Fig. 2C,D; Figs. 3, 4)");
  // (a journal with no way of its own: as typed, in its case)
  assert.equal(rewrite("in Fig. 2, A and B", GENP), "in Figure 2, a and b");
});

test("lists of figures as the journal joins them: Cell's serial comma, Nature's and", () => {
  assert.equal(rewrite("see Figs. 2, 3 and 5", CELLP), "see Figures 2, 3, and 5");
  assert.equal(rewrite("see Figures 2, 3, and 5", NATP), "see Figs. 2, 3 and 5");
});

test("Cell's repeated number stays live: Figures 1B–1D linked twice, and Nature's Fig. 1b–d again", () => {
  const doc = docOf(para("as in Fig. 1b–d."), fig("fig-one"));
  const cell = convert(EditorState.create({ schema, doc }), contextFor(doc, CELLP)).tr.doc;
  assert.equal(read(cell.child(1)), "as in [fig-one plural]B–[fig-one number]D.");
  const back = convert(EditorState.create({ schema, doc: cell }), contextFor(cell, NATP)).tr.doc;
  assert.equal(read(back.child(1)), "as in [fig-one label]b–d.");
});

test("Nature's Extended Data: supplementary figures become Extended Data figures on a switch that chose it, and back on leaving Nature", () => {
  assert.equal(rewrite("(Supplementary Figs. 3 and 4; Fig. S5)", NATP, { toExtended: true }), "(Extended Data Figs. 3 and 4; Extended Data Fig. 5)");
  assert.equal(rewrite("(Extended Data Fig. 3)", NATP), "(Extended Data Fig. 3)");
  assert.equal(rewrite("Cells grow (Extended Data Figs. 3 and 4).", SCIP), "Cells grow (figs. S3 and S4).");
  const doc = docOf(para("Supplementary Figs. 3–5 and Fig. S7; Extended Data Fig. 1"));
  assert.deepEqual([...supplementaryFigures(doc)].sort(), ["3", "5", "7"]);
});

test("a supplementary figure among main ones stays as typed, the label plural, the main ones linked: Cell's Figures 7 and S12", () => {
  const doc = docOf(para("as in Figs. 1 and S12."), fig("fig-one"));
  const cell = convert(EditorState.create({ schema, doc }), contextFor(doc, CELLP)).tr.doc;
  assert.equal(read(cell.child(1)), "as in [fig-one plural] and S12.");
  assert.equal(rewrite("see Figs. 7 and S12", CELLP), "see Figures 7 and S12");
});

test("supplementary references with panel letters link too: Supplementary Fig. 1b,c; PLOS's S1B Fig, its letters before its word", () => {
  const doc = docOf(para("As shown (Supplementary Fig. 1b,c; Supplementary Figs. 1a and 2)."), N.supplement.create(null, [fig("sfig-x1"), fig("sfig-x2")]));
  const res = convert(EditorState.create({ schema, doc }), contextFor(doc, NATURE));
  assert.equal(res.linked, 2);
  assert.equal(read(res.tr.doc.child(1)), "As shown ([sfig-x1 label]b,c; [sfig-x1 plural]a and [sfig-x2 number]).");
  // (PLOS writes its words after the numbers, S1 Fig: the letters go inside, S1B Fig: the number
  // alone linked, the letters and the word after it)
  const plos = docOf(para("As shown (S1B Fig)."), N.supplement.create(null, [fig("sfig-x1")]));
  assert.equal(read(convert(EditorState.create({ schema, doc: plos }), contextFor(plos, PLOS)).tr.doc.child(1)), "As shown ([sfig-x1 plural]B Fig).");
});

test("sub-panels in references keep their numerals as the figure prints them: Fig. 2a(ii) → Figure 2A(ii); 3b′; 2a1 and b", () => {
  assert.equal(rewrite("As Fig. 2a(ii) shows, and Fig. 3b′ too.", CELLP), "As Figure 2A(ii) shows, and Figure 3B′ too.");
  assert.equal(rewrite("As Fig. 2a(ii) shows.", SCIP), "As Fig. 2A(ii) shows.");
  assert.equal(rewrite("In Fig. 2a1 and b.", NATP), "In Fig. 2a1,b.");
});
