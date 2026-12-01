// Tables and numbers linked to the files R writes, and table notes: a table made from a file's rows
// follows the file cell by cell (tracked as "R: <file>" with Track Changes on), keeps its notes'
// markers, and is locked against hand edits; numbers from a values file follow theirs; notes are
// lettered (or marked as the journal marks them) by where their markers first come; all of it
// survives the round trip through pandoc's JSON (the .prose file) and reaches the exports.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { tableFromRows, updatedTable, updateValues, rowsOf, cellText, linksOf, dataLinksPlugin, unlinkTable, unlinkValue } from "../src/datalinks.js";
import { noteMark, noteLabels, tableNotes, insertTableNote, tableNoteBackspace, tableNotesPlugin, sortedNotes } from "../src/tablenotes.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const p = (...c) => N.paragraph.create(null, c.map((x) => (typeof x === "string" ? t(x) : x)));
const doc = (...blocks) => N.doc.create(null, [N.title.create(null, t("Leaf area")), ...blocks]);
const SRC = { path: "/project/Results/table_1.csv", rel: "Results/table_1.csv", sheet: null, stamp: "1:10" };
const ROWS = [["Tree", "Height (m)", "Shoots"], ["SFL1", "4.2", "31"], ["SFL2", "3.8", "12"]];

function tracked(d) {
  const out = [];
  d.descendants((n) => {
    for (const m of n.marks) if (m.type.name === "insertion" || m.type.name === "deletion") out.push([m.type.name, m.attrs.author, n.isText ? n.text : n.attrs.text]);
    return true;
  });
  return out;
}
const tableIn = (d) => { let tf = null; d.descendants((n) => { if (n.type === N.table_figure) tf = n; return !tf; }); return tf; };

test("a table from a file's rows: its header row, its source, a caption to write", () => {
  const tf = tableFromRows(ROWS, { source: SRC });
  assert.equal(tf.attrs.source.path, SRC.path);
  assert.deepEqual(rowsOf(tf), ROWS);
  assert.equal(tf.child(1).firstChild.firstChild.type, N.table_header);
  assert.equal(tf.child(1).child(1).firstChild.type, N.table_cell);
  assert.match(tf.firstChild.textContent, /table_1\.csv/);
});

test("R writes the file again: the changed cells follow, tracked as R's; the markers stay", () => {
  let tf = tableFromRows(ROWS, { source: SRC });
  // (a note's marker in SFL1's height)
  const table = tf.child(1);
  const row = table.child(1);
  const cell = row.child(1);
  const marked = cell.type.create(cell.attrs, N.paragraph.create(null, [t("4.2"), N.tnote_ref.create({ note: "tn-a" })]));
  const rows = []; table.forEach((r, _o, i) => { const cs = []; r.forEach((c, _p, k) => cs.push(i === 1 && k === 1 ? marked : c)); rows.push(r.type.create(r.attrs, cs)); });
  tf = tf.type.create(tf.attrs, [tf.firstChild, N.table.create(null, rows), N.table_notes.create(null, N.table_note.create({ id: "tn-a" }, t("Mean of three years.")))]);

  const newRows = [["Tree", "Height (m)", "Shoots"], ["SFL1", "4.4", "31"], ["SFL2", "3.8", "14"]];
  const res = updatedTable(tf, newRows, { track: true, author: "R: table_1.csv", firstId: 7, source: { ...SRC, stamp: "2:10" } });
  assert.equal(res.changed, 2);
  assert.equal(res.node.attrs.source.stamp, "2:10");
  assert.deepEqual(rowsOf(res.node), newRows, "as the file has it (the deleted words left out)");
  const ch = tracked(doc(res.node));
  assert.deepEqual(ch.filter(([k]) => k === "deletion").map(([, , x]) => x), ["4.2", "12"]);
  assert.deepEqual(ch.filter(([k]) => k === "insertion").map(([, , x]) => x), ["4.4", "14"]);
  assert.ok(ch.every(([, a]) => a === "R: table_1.csv"));
  assert.equal(res.next, 11, "two cells, a deletion and an insertion each");
  let refs = 0; res.node.descendants((n) => { if (n.type === N.tnote_ref) refs++; return true; });
  assert.equal(refs, 1, "the marker kept in its cell");
  assert.equal(res.node.lastChild.type, N.table_notes, "the notes kept");

  // Again before anyone accepts: R's earlier insertion replaced, its deletion kept
  const again = updatedTable(res.node, [["Tree", "Height (m)", "Shoots"], ["SFL1", "4.5", "31"], ["SFL2", "3.8", "14"]], { track: true, author: "R: table_1.csv", firstId: res.next });
  const ch2 = tracked(doc(again.node));
  assert.deepEqual(ch2.filter(([k]) => k === "deletion").map(([, , x]) => x), ["4.2", "12"]);
  assert.deepEqual(ch2.filter(([k]) => k === "insertion").map(([, , x]) => x), ["4.5", "14"]);
  assert.equal(cellText(again.node.child(1).child(1).child(1)), "4.5");

  // Nothing changed: null; another shape: made again, its caption, notes and id kept
  assert.equal(updatedTable(again.node, rowsOf(again.node)), null);
  const reshaped = updatedTable(tf, [["Tree", "Height (m)"], ["SFL1", "4.2"]], { track: true });
  assert.ok(reshaped.reshaped);
  assert.deepEqual(rowsOf(reshaped.node), [["Tree", "Height (m)"], ["SFL1", "4.2"]]);
  assert.equal(reshaped.node.attrs.id, tf.attrs.id);
  assert.equal(reshaped.node.lastChild.type, N.table_notes);
});

test("numbers from a values file follow it, tracked as R's; untracked, they change in place", () => {
  const v = (name, text) => N.value.create({ source: "/project/Results/values.csv", name, text });
  const d = doc(p("We sampled ", v("n_trees", "48"), " trees (P = ", v("p_chr1", "3.2e-05"), ")."));
  const state = EditorState.create({ schema, doc: d });
  assert.equal(d.child(1).textContent, "We sampled 48 trees (P = 3.2e-05).", "a number counts as text");
  const byPath = { "/project/Results/values.csv": { values: { n_trees: "52", p_chr1: "3.2e-05" } } };
  const res = updateValues(state, byPath, { track: true, firstId: 3 });
  assert.equal(res.changed, 1);
  const after = state.apply(res.tr).doc;
  assert.deepEqual(tracked(after), [["deletion", "R: values.csv", "48"], ["insertion", "R: values.csv", "52"]]);
  // (R's insertion still waiting takes the next number; the deletion stays)
  const again = updateValues(EditorState.create({ schema, doc: after }), { "/project/Results/values.csv": { values: { n_trees: "53" } } }, { track: true, firstId: 5 });
  assert.deepEqual(tracked(EditorState.create({ schema, doc: after }).apply(again.tr).doc), [["deletion", "R: values.csv", "48"], ["insertion", "R: values.csv", "53"]]);
  const plain = updateValues(state, byPath, { track: false });
  assert.equal(state.apply(plain.tr).doc.child(1).textContent, "We sampled 52 trees (P = 3.2e-05).");
  assert.deepEqual(linksOf(d, { "/project/Results/values.csv": "9:9" }), [{ kind: "values", path: "/project/Results/values.csv", stamp: "9:9" }]);
  // Unlinked: its text, as typed
  let vpos = null; d.descendants((n, pos) => { if (n.type === N.value && vpos === null) vpos = pos; return true; });
  assert.equal(state.apply(unlinkValue(state, vpos)).doc.child(1).textContent, "We sampled 48 trees (P = 3.2e-05).");
});

test("a linked table is locked: its cells' words refused; caption, notes, formatting and markers fine", () => {
  let refused = 0;
  const tf = tableFromRows(ROWS, { source: SRC });
  const d = doc(p("Before."), tf.type.create(tf.attrs, [...tf.content.content, N.table_notes.create(null, N.table_note.create({ id: "tn-x" }, t("Note.")))]));
  let state = EditorState.create({ schema, doc: d, plugins: [dataLinksPlugin(() => refused++)] });
  const tablePos = d.child(0).nodeSize + d.child(1).nodeSize;
  let cellText0 = null;
  state.doc.descendants((n, pos) => { if (cellText0 === null && n.isText && n.text === "4.2") cellText0 = pos; return true; });
  // Typing in a cell: refused
  const typed = state.apply(state.tr.insertText("9", cellText0));
  assert.equal(typed.doc.eq(state.doc), true);
  assert.equal(refused, 1);
  // Bold on its words, a marker in it: fine
  const bold = state.apply(state.tr.addMark(cellText0, cellText0 + 3, M.strong.create()));
  assert.notEqual(bold.doc.eq(state.doc), true);
  const marker = state.apply(state.tr.insert(cellText0 + 3, N.tnote_ref.create({ note: "tn-x" })));
  assert.notEqual(marker.doc.eq(state.doc), true, "a marker goes in");
  // A tracked deletion (Track Changes' way of deleting): refused; the caption: fine
  const del = state.apply(state.tr.addMark(cellText0, cellText0 + 3, M.deletion.create({ id: 1, author: "Me" })));
  assert.equal(del.doc.eq(state.doc), true);
  const cap = state.apply(state.tr.insertText("Heights. ", tablePos + 2));
  assert.match(cap.doc.textBetween(tablePos, tablePos + 40), /Heights\./);
  // R's tracked change accepted (the deleted words removed): fine
  const res = updatedTable(tableIn(state.doc), [ROWS[0], ["SFL1", "4.4", "31"], ROWS[2]], { track: true, author: "R: table_1.csv" });
  state = state.apply(state.tr.replaceWith(tablePos, tablePos + tableIn(state.doc).nodeSize, res.node).setMeta("linkedUpdate", true));
  let delAt = null;
  state.doc.descendants((n, pos) => { if (n.isText && n.marks.some((m) => m.type === M.deletion)) delAt = [pos, pos + n.nodeSize]; return true; });
  const accepted = state.apply(state.tr.delete(delAt[0], delAt[1]));
  assert.equal(accepted.doc.eq(state.doc), false, "the deletion accepted");
  // The whole table deleted: fine; unlinked: its cells editable
  assert.equal(state.apply(state.tr.delete(tablePos, tablePos + tableIn(state.doc).nodeSize)).doc.childCount, 2);
  const unlinked = state.apply(unlinkTable(state, tablePos));
  let at = null;
  unlinked.doc.descendants((n, pos) => { if (at === null && n.isText && n.text === "31") at = pos; return true; });
  assert.match(unlinked.apply(unlinked.tr.insertText("9", at)).doc.textContent, /4\.4931SFL2/, "typed in, unlinked");
});

test("table notes: lettered by first marker (caption, then row by row); a general note first, unmarked", () => {
  assert.deepEqual([1, 2, 26, 27, 28].map((n) => noteMark(n)), ["a", "b", "z", "aa", "ab"]);
  const science = { marks: ["*", "†", "‡", "§", "¶", "#"] };
  assert.deepEqual([1, 2, 6, 7, 8].map((n) => noteMark(n, science)), ["*", "†", "#", "**", "††"]);
  const ref = (id) => N.tnote_ref.create({ note: id });
  const tf = N.table_figure.create({ id: "tbl-1" }, [
    N.table_caption.create(null, t("Heights.")),
    N.table.create(null, [
      N.table_row.create(null, [N.table_header.create(null, p("Tree")), N.table_header.create(null, p("Height", ref("tn-h")))]),
      N.table_row.create(null, [N.table_cell.create(null, p("SFL1", ref("tn-u"))), N.table_cell.create(null, p("4.2", ref("tn-h")))]),
    ]),
    N.table_notes.create(null, [N.table_note.create({ id: "tn-u" }, t("The seed lot.")), N.table_note.create({ id: "tn-g" }, t("Values are means.")),
      N.table_note.create({ id: "tn-h" }, t("Metres."))]),
  ]);
  const d = doc(tf);
  const labels = noteLabels(d);
  assert.equal(labels.label("tn-h"), "a", "the header's marker comes first");
  assert.equal(labels.label("tn-u"), "b");
  assert.equal(labels.label("tn-g"), "", "no marker: a general note");
  assert.deepEqual(sortedNotes(tf.lastChild, labels).map((n) => n.attrs.id), ["tn-g", "tn-h", "tn-u"]);
  assert.equal(noteLabels(d, science).label("tn-u"), "†");
  assert.deepEqual(tableNotes(tf).missing, []);

  // Exported: each note its letter first, general notes first; markers superscript; Genetics' italic
  const pd = docToPandoc(d, {}, { tableNotes: { marks: "letters", italic: true } });
  const div = pd.blocks.find((b) => b.t === "Div" && b.c[0][0] === "tbl-1");
  const notes = div.c[1][1];
  assert.deepEqual(notes.c[0][1], ["table-notes"]);
  assert.deepEqual(notes.c[1].map((n) => n.c[0][0]), ["tn-g", "tn-h", "tn-u"]);
  assert.equal(JSON.stringify(notes.c[1][1].c[1][0].c[0]), JSON.stringify({ t: "Span", c: [["", ["tnote-label"], []], [{ t: "Superscript", c: [{ t: "Emph", c: [{ t: "Str", c: "a" }] }] }]] }));
  assert.ok(JSON.stringify(div).includes('"tnote-ref"'));

  // Back: the notes, markers and ids as they were (the letters worked out again)
  const back = pandocToDoc(pd).doc;
  const tf2 = tableIn(back);
  assert.equal(tf2.lastChild.type, N.table_notes);
  assert.deepEqual(tf2.lastChild.content.content.map((n) => [n.attrs.id, n.textContent]), [["tn-g", "Values are means."], ["tn-h", "Metres."], ["tn-u", "The seed lot."]]);
  assert.equal(noteLabels(back).label("tn-u"), "b");
});

test("linked tables and numbers through pandoc's JSON (the .prose file) and back", () => {
  const tf = tableFromRows(ROWS, { source: SRC });
  const d = doc(tf, p("We sampled ", N.value.create({ source: "/p/values.csv", name: "n_trees", text: "48" }), " trees."));
  const pd = docToPandoc(d, {});
  const div = pd.blocks.find((b) => b.t === "Div" && b.c[0][0] === tf.attrs.id);
  assert.deepEqual(JSON.parse(div.c[0][2].find(([k]) => k === "source")[1]), SRC);
  const para = pd.blocks.find((b) => b.t === "Para");
  const span = para.c.find((x) => x.t === "Span");
  assert.deepEqual(span.c[0], ["", ["linked-value"], [["source", "/p/values.csv"], ["name", "n_trees"]]]);
  const back = pandocToDoc(pd).doc;
  assert.deepEqual(tableIn(back).attrs.source, SRC);
  let v = null; back.descendants((n) => { if (n.type === N.value) v = n; return true; });
  assert.deepEqual({ ...v.attrs }, { source: "/p/values.csv", name: "n_trees", text: "48" });
  assert.deepEqual(linksOf(back).map((l) => l.kind), ["table", "values"]);
});

test("Table ▸ Note: in a cell, a marker there and its note, the cursor in it; Backspace in an empty note takes it away", () => {
  const tf = tableFromRows([["Tree", "Height"], ["SFL1", "4.2"]], { source: null });
  const d = doc(tf, p("After."));
  let state = EditorState.create({ schema, doc: d, plugins: [tableNotesPlugin()] });
  let at = null;
  state.doc.descendants((n, pos) => { if (at === null && n.isText && n.text === "4.2") at = pos + 3; return true; });
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, at)));
  insertTableNote(state, (tr) => { state = state.apply(tr); });
  const tf2 = tableIn(state.doc);
  assert.equal(tf2.lastChild.type, N.table_notes);
  assert.equal(state.selection.$from.parent.type, N.table_note, "the cursor in the new note");
  const { order, ids } = tableNotes(tf2);
  assert.equal(order.get(ids[0]), 1);
  state = state.apply(state.tr.insertText("Metres."));
  // A second note from the notes themselves: a general one (no marker)
  insertTableNote(state, (tr) => { state = state.apply(tr); });
  assert.equal(tableIn(state.doc).lastChild.childCount, 2);
  assert.equal(tableNotes(tableIn(state.doc)).order.size, 1);
  // Backspace in the empty one: gone; in the first, with words: nothing pulled into the table
  assert.ok(tableNoteBackspace(state, (tr) => { state = state.apply(tr); }));
  assert.equal(tableIn(state.doc).lastChild.childCount, 1);
  let first = null;
  state.doc.descendants((n, pos) => { if (n.type === N.table_note && first === null) first = pos + 1; return true; });
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, first)));
  assert.equal(tableNoteBackspace(state, () => assert.fail("nothing to do")), true);
  // Enter splits a note: the new half gets an id of its own
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, first + 3)).split(first + 3));
  const notes = tableIn(state.doc).lastChild;
  assert.equal(notes.childCount, 2);
  assert.notEqual(notes.child(0).attrs.id, notes.child(1).attrs.id);
});
