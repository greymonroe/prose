// Accepting a deletion (and rejecting an insertion) made of three or more pieces of differently
// formatted text removes all of it (track.js: the library 0.1.8 removed only the first two pieces)
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { suggestChanges, withSuggestChanges, enableSuggestChanges } from "@handlewithcare/prosemirror-suggest-changes";
import { schema } from "../src/schema.js";
import { acceptAll, rejectAll, acceptAt, rejectAt, acceptAllBy } from "../src/track.js";
import { TextSelection } from "prosemirror-state";

const N = schema.nodes, M = schema.marks, t = (s, m) => schema.text(s, m);
const start = () => N.doc.create(null, [N.paragraph.create(null, [t("Rates are "), t("very", [M.em.create()]), t(" variable here.")])]);

// A person's edit with Track Changes on
function tracked(d, edit) {
  let st = EditorState.create({ schema, doc: d, plugins: [suggestChanges()] });
  enableSuggestChanges(st, (tr) => { st = st.apply(tr); });
  const view = { get state() { return st; } };
  withSuggestChanges((tr) => { st = st.apply(tr); }).call(view, edit(st));
  return st;
}
const run = (st, cmd) => { cmd(st, (tr) => { st = st.apply(tr); }); return st.doc.textContent; };
const deleted = () => tracked(start(), (st) => st.tr.delete(1 + "Rates ".length, 1 + "Rates are very variable".length));

test("a deletion across an italic word, accepted: all of it goes", () => {
  assert.equal(run(deleted(), acceptAll), "Rates here.");
  assert.equal(run(deleted(), rejectAll), "Rates are very variable here.");
  assert.equal(run(deleted(), acceptAllBy("Unknown author")), "Rates here.");
});

test("Accept and Reject at the cursor", () => {
  const st = deleted();
  const at = st.apply(st.tr.setSelection(TextSelection.create(st.doc, 9)));
  assert.equal(run(at, acceptAt), "Rates here.");
  assert.equal(run(at, rejectAt), "Rates are very variable here.");
});

test("an insertion of three differently formatted pieces, rejected: all of it goes", () => {
  const ins = M.insertion.create({ id: 7, author: "Ann", date: null });
  const d = N.doc.create(null, [N.paragraph.create(null, [t("Rates "), t("are ", [ins]), t("very", [ins, M.em.create()]), t(" variable", [ins]), t(" here.")])]);
  const st = EditorState.create({ schema, doc: d, plugins: [suggestChanges()] });
  assert.equal(run(st, rejectAll), "Rates here.");
  assert.equal(run(st, acceptAll), "Rates are very variable here.");
});
