// Typed figure references finished by Enter or by leaving them (fix plan W5): "Fig. 2" then Enter,
// or a click elsewhere, links it as a space typed after it would; moving the cursor through older
// text, or back into the reference to change its number, doesn't
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { history } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { resetXrefMemory } from "../src/numbering.js";
import { contextFor, figrefsPlugin, figrefsKey } from "../src/figrefs.js";

const N = schema.nodes;
const NATURE = { label: "Fig.", look: {}, figure_refs: { main: ["Fig.", "Figs."], panels: { case: "lower", style: null } } };
const t = (x) => schema.text(x);
const p = (...parts) => N.paragraph.create(null, parts.map((x) => (typeof x === "string" ? t(x) : x)));
const fig = (id, legend) => N.figure.create({ id, asset: "a.pdf", width: 89, height: 50 }, N.figcaption.create(null, t(legend)));
const docOf = (...blocks) => N.doc.create(null, [N.title.create(null, t("Leaf area")), ...blocks]);
const read = (node) => { let s = ""; node.forEach((c) => { s += c.isText ? c.text : c.type === N.xref ? `[${c.attrs.target} ${c.attrs.form}]` : "?"; }); return s; };

test("Enter straight after a typed Fig. 2 links it; so does clicking away; moving through older text doesn't", async () => {
  resetXrefMemory({});
  const plugin = figrefsPlugin({ on: () => true, context: (doc) => contextFor(doc, NATURE) });
  let state = EditorState.create({ schema, doc: docOf(fig("fig-a", "A."), fig("fig-b", "B."), N.paragraph.create()), plugins: [plugin, history()] });
  const view = { composing: false, get state() { return state; }, dispatch(tr) { const prev = state; state = state.apply(tr); views.forEach((v) => v.update(view, prev)); } };
  const views = [plugin.spec.view(view)];
  const end = () => state.doc.content.size - 1;
  const type = (text) => {
    for (const ch of text) {
      const at = state.selection.from;
      plugin.props.handleTextInput(view, at, at, ch);
      view.dispatch(state.tr.insertText(ch, at, at));
    }
  };
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, end())));
  type("As Fig. 2");
  assert.equal(read(state.doc.lastChild), "As Fig. 2");
  // Enter: the paragraph splits, then the reference is made
  plugin.props.handleKeyDown(view, { key: "Enter" });
  view.dispatch(state.tr.split(state.selection.from));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(read(state.doc.child(state.doc.childCount - 2)), "As [fig-b label]");
  assert.equal(read(state.doc.lastChild), "");
  // Typed, then a click elsewhere
  type("Then Figure 1");
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, 2)));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(read(state.doc.lastChild), "Then [fig-a label]");
  // Back into the reference to change its number: not linked until the cursor leaves it
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, end())));
  type("; Figure 2");
  const typedAt = state.selection.from;
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, typedAt - 1)));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(read(state.doc.lastChild), "Then [fig-a label]; Figure 2");
  // Older text the cursor passes through: left as it is
  state = EditorState.create({ schema, doc: docOf(fig("fig-a", "A."), p("Old Figure 1"), p("x")), plugins: [plugin, history()] });
  const oldEnd = state.doc.content.size - 4;
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, oldEnd)));
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, 2)));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(read(state.doc.child(2)), "Old Figure 1");
  assert.equal(figrefsKey.getState(state).typed, null);
});
