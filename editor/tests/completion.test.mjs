// Tab completion (completion.js): the grey rest of a word once three letters are typed and one word
// clearly leads (this document's words first, then your Dictionary's, the scientific dictionary's,
// common English); one Tab takes it, Escape puts it away, a letter of it typed keeps it; with nothing
// showing, Tab still moves to the next table cell.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { keymap } from "prosemirror-keymap";
import { tableEditing, goToNextCell, isInTable } from "prosemirror-tables";
import { schema } from "../src/schema.js";
import { Tier, CompletionIndex, completionPlugin, completionKey, documentWords, typedWord } from "../src/completion.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const p = (s) => N.paragraph.create(null, s ? t(s) : null);
const doc = (...blocks) => N.doc.create(null, [N.title.create(null, t("Leaf area")), ...blocks]);

// A view without a window: what the plugins' key handlers and the plugin view use
function fakeView(state) {
  const v = { state, composing: false, isDestroyed: false, dispatch(tr) { const prev = v.state; v.state = v.state.apply(tr); for (const pv of v.pviews) pv.update(v, prev); } };
  v.pviews = state.plugins.filter((pl) => pl.spec.view).map((pl) => pl.spec.view(v));
  return v;
}
const key = (name) => ({ key: name, keyCode: name === "Tab" ? 9 : name === "Escape" ? 27 : 0, shiftKey: false, metaKey: false, ctrlKey: false, altKey: false, preventDefault() {} });
function press(v, name) {
  for (const pl of v.state.plugins) { const h = pl.props.handleKeyDown; if (h && h(v, key(name))) return true; }
  return false;
}
// (setImmediate first: Node delivers later()'s messages before it runs, which a 5 ms timer alone
// doesn't promise on a busy machine, the CI's, where the timer can come due first)
const tick = () => new Promise((r) => setImmediate(() => setTimeout(r, 5)));
const appTab = keymap({ Tab: (state, dispatch) => (isInTable(state) ? goToNextCell(1)(state, dispatch) : true) });

test("ranking: the first tier with words decides, and only when one clearly leads", () => {
  const idx = new CompletionIndex();
  idx.set("doc", [["chromoanagenesis", 6], ["chromosome", 2], ["kinetochore", 3], ["kinetochores", 3]]);
  idx.set("dictionary", [["Helianthus", 1], ["rootlet", 1]]);
  idx.set("sci", [["chromothripsis", 40], ["heterozygosity", 30]]);
  idx.set("common", [["because", 7], ["become", 7], ["before", 7], ["beautiful", 5], ["rooster", 5]]);
  assert.deepEqual(idx.lookup("chro"), { word: "chromoanagenesis", rest: "moanagenesis", tier: "doc" }, "used three times as much: it leads");
  assert.equal(idx.lookup("kine"), null, "two of the document's words as used as each other: no guess");
  assert.equal(idx.lookup("ch"), null, "fewer than three letters");
  assert.equal(idx.lookup("Hel").word, "Helianthus", "a name: its capitals typed");
  assert.equal(idx.lookup("pis"), null, "a name isn't offered for lowercase letters");
  assert.equal(idx.lookup("roo").word, "rootlet", "your Dictionary before common English");
  assert.equal(idx.lookup("het").word, "heterozygosity", "the scientific dictionary");
  assert.equal(idx.lookup("Het").rest, "erozygosity", "a lowercase word completes after a capital");
  assert.equal(idx.lookup("bec"), null, "common words as common as each other (because, become): none");
  assert.equal(idx.lookup("beau").word, "beautiful");
  assert.equal(idx.lookup("beautifu"), null, "a completion must add two letters or more");
  assert.equal(idx.lookup("CHRO"), null, "capitals throughout: an acronym being typed");
  const tier = new Tier([["Gene", 1], ["gene", 3], ["gene", 1]]);
  assert.equal(tier.size, 2, "each word once, at its highest weight");
});

test("the document's words and the word being typed", () => {
  const d = doc(p("Chromoanagenesis and chromoanagenesis's effects; a trisomy."), p("chromoanagenesis again"));
  const words = new Map(documentWords(d));
  assert.equal(words.get("chromoanagenesis"), 2);
  assert.equal(words.get("Chromoanagenesis"), 1);
  assert.equal(words.get("trisomy"), 1);
  assert.ok(!words.has("and"), "short words left out");
  let s = EditorState.create({ doc: doc(p("We saw chro")) });
  s = s.apply(s.tr.setSelection(TextSelection.atEnd(s.doc)));
  assert.equal(typedWord(s).typed, "chro");
  const mid = s.apply(s.tr.setSelection(TextSelection.create(s.doc, s.doc.content.size - 3)));
  assert.equal(typedWord(mid), null, "in the middle of a word: nothing");
});

test("typed letters show the grey rest a moment later; one Tab takes it; Escape puts it away", async () => {
  const idx = new CompletionIndex();
  idx.set("doc", [["chromoanagenesis", 4]]);
  let changes = 0;
  const plugin = completionPlugin({ lookup: (typed) => idx.lookup(typed), docChanged: () => changes++ });
  let s = EditorState.create({ doc: doc(p("Evidence of ")), plugins: [plugin, appTab] });
  s = s.apply(s.tr.setSelection(TextSelection.atEnd(s.doc)));
  const v = fakeView(s);
  v.dispatch(v.state.tr.insertText("ch"));
  await tick();
  assert.equal(completionKey.getState(v.state), null, "two letters: nothing yet");
  v.dispatch(v.state.tr.insertText("r"));
  assert.equal(completionKey.getState(v.state), null, "not in the keystroke's own transaction");
  await tick();
  assert.equal(completionKey.getState(v.state).rest, "omoanagenesis");
  assert.equal(completionKey.getState(v.state).pos, v.state.selection.head);
  assert.ok(changes >= 2, "the document's words are told of each change");
  // (the next letter is the completion's own: it stays, a letter shorter)
  v.dispatch(v.state.tr.insertText("o"));
  assert.equal(completionKey.getState(v.state).rest, "moanagenesis");
  assert.equal(v.state.doc.textContent.endsWith("Evidence of chro"), true, "grey text isn't the document's");
  assert.equal(press(v, "Tab"), true);
  assert.ok(v.state.doc.textContent.endsWith("Evidence of chromoanagenesis"), v.state.doc.textContent);
  assert.equal(completionKey.getState(v.state), null);
  // Escape: put away; another letter typed: gone
  v.dispatch(v.state.tr.insertText(" and chr"));
  await tick();
  assert.ok(completionKey.getState(v.state));
  assert.equal(press(v, "Escape"), true);
  assert.equal(completionKey.getState(v.state), null);
  assert.equal(press(v, "Escape"), false, "nothing showing: Escape is the app's");
  v.dispatch(v.state.tr.insertText("x"));
  await tick();
  assert.equal(completionKey.getState(v.state), null, "no word starts so");
});

test("off: nothing shows; with nothing showing, Tab moves to the next table cell", async () => {
  const idx = new CompletionIndex();
  idx.set("doc", [["rootlet", 4]]);
  const off = completionPlugin({ on: () => false, lookup: (typed) => idx.lookup(typed) });
  let s = EditorState.create({ doc: doc(p("")), plugins: [off] });
  s = s.apply(s.tr.setSelection(TextSelection.atEnd(s.doc)));
  const v = fakeView(s);
  v.dispatch(v.state.tr.insertText("root"));
  await tick();
  assert.equal(completionKey.getState(v.state), null, "switched off");
  // A table: Tab without a completion goes to the next cell
  const tf = N.table_figure.create({ id: "tbl-1" }, [N.table_caption.create(null, t("Heights.")),
    N.table.create(null, [N.table_row.create(null, [N.table_cell.create(null, p("SFL1")), N.table_cell.create(null, p("4.2"))])])]);
  const on = completionPlugin({ lookup: (typed) => idx.lookup(typed) });
  let ts = EditorState.create({ doc: doc(tf), plugins: [on, appTab, tableEditing()] });
  let first = 0;
  ts.doc.descendants((n, pos) => { if (n.type === N.table_cell && !first) first = pos; });
  ts = ts.apply(ts.tr.setSelection(TextSelection.create(ts.doc, first + 2 + 4)));   // (after "SFL1")
  const tv = fakeView(ts);
  const cellOf = (st) => { for (let d = st.selection.$head.depth; d > 0; d--) if (st.selection.$head.node(d).type === N.table_cell) return st.selection.$head.node(d).textContent; return null; };
  assert.equal(cellOf(tv.state), "SFL1");
  assert.equal(press(tv, "Tab"), true);
  assert.equal(cellOf(tv.state), "4.2", "Tab went to the next cell");
});
