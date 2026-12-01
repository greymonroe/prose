// Linked supplementary figure references in each journal's way (fix plan 2026-11-16, figrefs2): their
// panel letters follow the journal's case and way on a switch, as the main text's do ("Supplementary
// Fig. 3b" in Nature, "Figure S3B" in Cell); PLOS, whose word follows the number, gets the letters
// before it ("S3B Fig", "S3A–S3C Fig", "S2A and S4A Figs", as its articles write them); and the
// numbers after a supplementary reference are never taken for the main text's figures
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { findRefs, blockText, contextFor, convert, linkPass, planTyping, applyOps } from "../src/figrefs.js";
import { docToPandoc } from "../src/pandoc.js";
import { computeNumbers, rememberNumbers, resetXrefMemory, xrefLabel, labelStyle, DEFAULT_SUPP } from "../src/numbering.js";

const N = schema.nodes;
// (as prose/journals.py FIGURE_REFS and SUPPLEMENT have them: the text's forms, and the cross-references' words)
const P = (style, kase) => ({ case: kase, style });
const J = (main, extra, words) => ({ label: main[0], look: {}, figure_refs: { main, ...extra }, words });
const NATURE = J(["Fig.", "Figs."], { start: ["Figure", "Figures"], list: "and", panels: P({ one: "closed", many: "closed", list: ",", range: "–" }, "lower"),
  supp: { one: ["Supplementary Fig. ", ""], many: ["Supplementary Figs. ", ""], s: false } }, DEFAULT_SUPP.fig);
const CELL = J(["Figure", "Figures"], { list: "serial", panels: P({ repeat: true, list: "serial", range: "–", plural: "any" }, "upper"),
  supp: { one: ["Figure ", ""], many: ["Figures ", ""], s: true } }, { one: ["Figure ", ""], many: ["Figures ", ""], s: true });
const SCIENCE = J(["Fig.", "Figs."], { range: " to ", panels: P({ one: "closed", many: "comma", list: "serial", range: " to " }, "upper"),
  supp: { one: ["fig. ", ""], many: ["figs. ", ""], s: true } }, { one: ["fig. ", ""], many: ["figs. ", ""], s: true });
const PLOS = J(["Fig", "Figs"], { list: "and", panels: P({ repeat: true, list: "and", range: "–" }, "upper"), supp: { one: ["", " Fig"], many: ["", " Figs"], s: true } },
  { one: ["", " Fig"], many: ["", " Figs"], s: true });
const GENETICS = J(["Figure", "Figures"], { panels: P(null, "lower"), supp: { one: ["Figure ", ""], many: ["Figures ", ""], s: true } },
  { one: ["Figure ", ""], many: ["Figures ", ""], s: true });

const fig = (id) => N.figure.create({ id, asset: "a.pdf", width: 89, height: 50 }, N.figcaption.create(null, schema.text("A figure.")));
const para = (...parts) => N.paragraph.create(null, parts.map((p) => (typeof p === "string" ? schema.text(p) : p)));
const ref = (target, form = "label") => N.xref.create({ target, form });
// Four main figures and four supplementary ones
const SUPP = () => N.supplement.create(null, [fig("sfig-s1"), fig("sfig-s2"), fig("sfig-s3"), fig("sfig-s4")]);
const docOf = (...paras) => N.doc.create(null, [N.title.create(null, schema.text("T")), ...paras, fig("fig-m1"), fig("fig-m2"), fig("fig-m3"), fig("fig-m4"), SUPP()]);
const read = (node) => { let s = ""; node.forEach((c) => { s += c.isText ? c.text : c.type === N.xref ? `[${c.attrs.target} ${c.attrs.form}]` : "?"; }); return s; };
// As the journal shows it: each cross-reference as its label (labelStyle set as the app sets it)
const shown = (doc, j, k = 1) => {
  labelStyle.fig = j.label; labelStyle.ref = j.figure_refs.main[0]; labelStyle.refs = j.figure_refs.main[1]; labelStyle.supp = { fig: j.words };
  const nums = computeNumbers(doc);
  let s = "";
  doc.child(k).forEach((c) => { s += c.isText ? c.text : xrefLabel(c.attrs.target, nums, c.attrs.form); });
  return s;
};
const switchTo = (doc, j) => { const res = convert(EditorState.create({ schema, doc }), contextFor(doc, j)); return res ? res.tr.doc : doc; };
const targets = (doc) => { const out = []; doc.descendants((n) => { if (n.type === N.xref) out.push(n.attrs.target); return true; }); return out; };

test("Nature → PLOS → Cell → Nature: lettered main and supplementary references, one, ranges, lists, several figures", () => {
  const typed = docOf(para("Trees (Fig. 2a,b; Supplementary Fig. 3b), leaves (Supplementary Fig. 3b–d), bark (Supplementary Fig. 3b,c) and roots (Supplementary Figs. 2a and 4b,c; Supplementary Figs. 1 and 2)."));
  const nature = switchTo(typed, NATURE);
  assert.equal(read(nature.child(1)), "Trees ([fig-m2 label]a,b; [sfig-s3 label]b), leaves ([sfig-s3 label]b–d), bark ([sfig-s3 label]b,c) and roots ([sfig-s2 plural]a and [sfig-s4 number]b,c; [sfig-s1 plural] and [sfig-s2 number]).");
  assert.equal(shown(nature, NATURE), "Trees (Fig. 2a,b; Supplementary Fig. 3b), leaves (Supplementary Fig. 3b–d), bark (Supplementary Fig. 3b,c) and roots (Supplementary Figs. 2a and 4b,c; Supplementary Figs. 1 and 2).");
  // PLOS: the letters on the number, the word after them all; the number repeated, as PLOS's articles have it
  const plos = switchTo(nature, PLOS);
  assert.equal(shown(plos, PLOS), "Trees (Fig 2A and 2B; S3B Fig), leaves (S3B–S3D Fig), bark (S3B and S3C Fig) and roots (S2A, S4B and S4C Figs; S1 and S2 Figs).");
  assert.equal(read(plos.child(1)), "Trees ([fig-m2 label]A and [fig-m2 number]B; [sfig-s3 plural]B Fig), leaves ([sfig-s3 plural]B–[sfig-s3 number]D Fig), bark ([sfig-s3 plural]B and [sfig-s3 number]C Fig) and roots ([sfig-s2 plural]A, [sfig-s4 number]B and [sfig-s4 number]C Figs; [sfig-s1 plural] and [sfig-s2 number] Figs).");
  // Cell: the word before again, the number repeated
  const cell = switchTo(plos, CELL);
  assert.equal(shown(cell, CELL), "Trees (Figures 2A and 2B; Figure S3B), leaves (Figures S3B–S3D), bark (Figures S3B and S3C) and roots (Figures S2A, S4B, and S4C; Figures S1 and S2).");
  // Back to Nature exactly, from each
  for (const doc of [switchTo(cell, NATURE), switchTo(plos, NATURE)]) assert.equal(read(doc.child(1)), read(nature.child(1)));
  // Science's way of attaching several letters, and back from it
  const science = switchTo(nature, SCIENCE);
  assert.equal(shown(science, SCIENCE), "Trees (Fig. 2, A and B; fig. S3B), leaves (fig. S3, B to D), bark (fig. S3, B and C) and roots (figs. S2A and S4, B and C; figs. S1 and S2).");
  assert.equal(read(switchTo(science, NATURE).child(1)), read(nature.child(1)));
  assert.equal(shown(switchTo(plos, GENETICS), GENETICS).includes("Figure S3b–S3d"), true);
  // Already in the journal's way: nothing to do; the cross-references point where they did
  for (const [doc, j] of [[nature, NATURE], [plos, PLOS], [cell, CELL]]) assert.equal(convert(EditorState.create({ schema, doc }), contextFor(doc, j)), null);
  assert.deepEqual([...new Set(targets(cell))], [...new Set(targets(nature))]);
  // In what the pages, PDF, LaTeX and Word are made from: PLOS's cross-reference, then "B Fig"
  const inlines = docToPandoc(plos, {}).blocks[0].c;
  const at = inlines.findIndex((x) => x.t === "Span" && JSON.stringify(x).includes("sfig-s3"));
  assert.deepEqual(inlines.slice(at + 1, at + 4), [{ t: "Str", c: "B" }, { t: "Space" }, { t: "Str", c: "Fig)," }]);
});

test("PLOS's typed forms link, as typed, on open and as you type: S3B Fig, S3A and S3B Fig, S3A–S3C Fig, S2A and S4A Figs", () => {
  const typed = docOf(para("Trees (S3B Fig), leaves (S3A and S3B Fig), bark (S3A–S3C Fig), roots (S2A and S4A Figs) and buds (S1 and S2 Figs)."));
  // On open (the link pass), and on a switch to PLOS: linked
  const opened = linkPass(EditorState.create({ schema, doc: typed }), contextFor(typed, PLOS));
  assert.equal(opened.linked, 5);
  assert.equal(read(opened.tr.doc.child(1)), "Trees ([sfig-s3 plural]B Fig), leaves ([sfig-s3 plural]A and [sfig-s3 number]B Fig), bark ([sfig-s3 plural]A–[sfig-s3 number]C Fig), roots ([sfig-s2 plural]A and [sfig-s4 number]A Figs) and buds ([sfig-s1 plural] and [sfig-s2 number] Figs).");
  assert.equal(shown(opened.tr.doc, PLOS), "Trees (S3B Fig), leaves (S3A and S3B Fig), bark (S3A–S3C Fig), roots (S2A and S4A Figs) and buds (S1 and S2 Figs).");
  assert.equal(read(switchTo(typed, PLOS).child(1)), read(opened.tr.doc.child(1)));
  // Then to Nature
  assert.equal(shown(switchTo(opened.tr.doc, NATURE), NATURE), "Trees (Supplementary Fig. 3b), leaves (Supplementary Fig. 3a,b), bark (Supplementary Fig. 3a–c), roots (Supplementary Figs. 2a and 4a) and buds (Supplementary Figs. 1 and 2).");
  // As you type: "S3B Fig" then a space
  const doc = docOf(para("Trees (S3B Fig"));
  const end = doc.child(0).nodeSize + 1 + doc.child(1).content.size;
  const state = EditorState.create({ schema, doc });
  const p = planTyping(state, end, " ", contextFor(doc, PLOS));
  assert.ok(p && p.linked);
  assert.equal(read(applyOps(state.tr, p.ops).doc.child(1)), "Trees ([sfig-s3 plural]B Fig");
  // Typing a letter after a linked one in Nature puts it in Nature's case
  const nat = docOf(para("Trees (", ref("sfig-s3"), "B"));
  const nend = nat.child(0).nodeSize + 1 + nat.child(1).content.size;
  const ns = EditorState.create({ schema, doc: nat });
  assert.equal(read(applyOps(ns.tr, planTyping(ns, nend, " ", contextFor(nat, NATURE)).ops).doc.child(1)), "Trees ([sfig-s3 label]b");
});

test("“Fig. S3b and Fig. 4c”: S3 stays the supplementary figure, 4 the main one; numbers after a supplementary reference are never linked to main figures", () => {
  const typed = docOf(para("Trees (Figure S3B and Figure 4C) and leaves (Figures S3B and 4)."), para("Bark (Supplementary Fig. 3b and 4) and roots (Supplementary Fig. 3b, 2 and 1)."));
  const cell = switchTo(typed, CELL);
  assert.equal(read(cell.child(1)), "Trees ([sfig-s3 label]B and [fig-m4 label]C) and leaves ([sfig-s3 label]B and 4).");
  assert.equal(read(cell.child(2)), "Bark ([sfig-s3 label]B and 4) and roots ([sfig-s3 label]B, 2 and 1).");
  // Switched about, the targets are the same and nothing more is linked
  for (const doc of [switchTo(cell, NATURE), switchTo(switchTo(cell, PLOS), CELL), switchTo(cell, SCIENCE), switchTo(cell, PLOS)]) {
    assert.deepEqual(targets(doc), ["sfig-s3", "fig-m4", "sfig-s3", "sfig-s3", "sfig-s3"]);
  }
  assert.equal(read(switchTo(cell, PLOS).child(2)), "Bark ([sfig-s3 plural]B Fig and 4) and roots ([sfig-s3 plural]B Fig, 2 and 1).");
  // The link pass (on open, when figures come or go) doesn't touch them either
  assert.equal(linkPass(EditorState.create({ schema, doc: cell }), contextFor(cell, NATURE)), null);
  // What's read after a supplementary cross-reference: its letters (and the words after), never the numbers that follow
  const plos = switchTo(cell, PLOS), block = plos.child(2);
  const refs = findRefs(blockText(block), { live: (i) => block.nodeAt(i) });
  assert.deepEqual(refs.map((r) => [r.kind, blockText(block).slice(r.start + 1, r.end)]), [["slive", "B Fig"], ["slive", "B Fig"]]);
});

test("PLOS: a deleted supplementary figure's references show ?? until one is put in its place, which takes them", () => {
  resetXrefMemory({});
  const withAll = switchTo(docOf(para("Leaves (S3B and S3C Fig) and roots (S4A Fig).")), PLOS);
  rememberNumbers(computeNumbers(withAll));
  // S3 deleted: S4 becomes S3, but the references to the old S3 show ??
  const without = N.doc.create(null, withAll.content.content.map((n) => (n.type === N.supplement ? N.supplement.create(null, [fig("sfig-s1"), fig("sfig-s2"), fig("sfig-s4")]) : n)));
  rememberNumbers(computeNumbers(without));
  assert.equal(shown(without, PLOS), "Leaves (??B and ??C Fig) and roots (S3A Fig).");
  // A figure put in where S3 was takes them
  const replaced = N.doc.create(null, without.content.content.map((n) => (n.type === N.supplement ? N.supplement.create(null, [fig("sfig-s1"), fig("sfig-s2"), fig("sfig-new"), fig("sfig-s4")]) : n)));
  rememberNumbers(computeNumbers(replaced));
  assert.equal(shown(replaced, PLOS), "Leaves (S3B and S3C Fig) and roots (S4A Fig).");
  resetXrefMemory({});
});

test("lists of panels across figures: one list in the journal's way (PLOS's S2A, S4B and S4C Figs; Cell's serial comma), not “and … and”; 2, 3 and 4 items", () => {
  // [typed in Nature, Cell, PLOS]
  const CASES = [
    ["Figs. 2a and 3b", "Figures 2A and 3B", "Figs 2A and 3B"],
    ["Figs. 2a and 3b,c", "Figures 2A, 3B, and 3C", "Figs 2A, 3B and 3C"],
    ["Figs. 1a, 2b and 3c,d", "Figures 1A, 2B, 3C, and 3D", "Figs 1A, 2B, 3C and 3D"],
    ["Figs. 1, 2 and 3", "Figures 1, 2, and 3", "Figs 1, 2 and 3"],
    ["Supplementary Figs. 2a and 4b", "Figures S2A and S4B", "S2A and S4B Figs"],
    ["Supplementary Figs. 2a and 4b,c", "Figures S2A, S4B, and S4C", "S2A, S4B and S4C Figs"],
    ["Supplementary Figs. 1a, 2b and 4b,c", "Figures S1A, S2B, S4B, and S4C", "S1A, S2B, S4B and S4C Figs"],
    ["Supplementary Figs. 1b–d and 2a", "Figures S1B–S1D and S2A", "S1B–S1D and S2A Figs"],
    ["Supplementary Fig. 3a–c", "Figures S3A–S3C", "S3A–S3C Fig"],
    ["Supplementary Fig. 3a,b,d", "Figures S3A, S3B, and S3D", "S3A, S3B and S3D Fig"],
  ];
  for (const [typed, cell, plos] of CASES) {
    const nature = switchTo(docOf(para(`Trees (${typed}).`)), NATURE);
    assert.equal(shown(nature, NATURE), `Trees (${typed}).`, typed);
    const c = switchTo(nature, CELL), p = switchTo(nature, PLOS);
    assert.equal(shown(c, CELL), `Trees (${cell}).`, typed);
    assert.equal(shown(p, PLOS), `Trees (${plos}).`, typed);
    // (and back, from each and through both)
    for (const doc of [switchTo(c, NATURE), switchTo(p, NATURE), switchTo(switchTo(p, CELL), NATURE)]) assert.equal(read(doc.child(1)), read(nature.child(1)), typed);
    assert.equal(shown(switchTo(p, CELL), CELL), `Trees (${cell}).`, typed);
    assert.equal(shown(switchTo(c, PLOS), PLOS), `Trees (${plos}).`, typed);
  }
  // Typed in PLOS's way, as its articles have it: linked in one list
  const typed = docOf(para("Trees (S1A–S1B and S2B Figs) and leaves (S4C, S4E and S4G Fig)."));
  const linked = switchTo(typed, PLOS);
  assert.equal(read(linked.child(1)), "Trees ([sfig-s1 plural]A–[sfig-s1 number]B and [sfig-s2 number]B Figs) and leaves ([sfig-s4 plural]C, [sfig-s4 number]E and [sfig-s4 number]G Fig).");
  assert.equal(shown(switchTo(linked, NATURE), NATURE), "Trees (Supplementary Figs. 1a–b and 2b) and leaves (Supplementary Fig. 4c,e,g).");
});
