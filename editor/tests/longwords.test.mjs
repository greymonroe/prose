// Long words in the typing view (longwords.js): a word of 22 characters or more marked, so it may
// break anywhere; shorter words not; the marks follow edits
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { longWordsIn, longWordsPlugin, longWordsKey } from "../src/longwords.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const SEQ = "ACGTTGCAAGCTTGCATGCCTGCAGG";

test("a word of 22 characters or more is long; an ordinary word, or one split by a citation, isn't", () => {
  const p = N.paragraph.create(null, [t(`See ${SEQ} and immunohistochemistry (20) and https://example.org/a/very/long/path.`)]);
  const words = longWordsIn(p, 0).map((w) => p.textBetween(w.from - 1, w.to - 1));
  assert.deepEqual(words, [SEQ, "https://example.org/a/very/long/path."]);
});

test("the marks follow typing: a word made long is marked, one cut short isn't", () => {
  const doc = N.doc.create(null, [N.heading.create({ level: 1 }, t("Introduction")), N.paragraph.create(null, t("Short words only here."))]);
  let state = EditorState.create({ doc, plugins: [longWordsPlugin()] });
  const marked = () => longWordsKey.getState(state).find().map((d) => state.doc.textBetween(d.from, d.to));
  assert.deepEqual(marked(), []);
  const at = doc.content.size - 1;
  state = state.apply(state.tr.insertText(` ${SEQ}`, at));
  assert.deepEqual(marked(), [SEQ]);
  const end = state.doc.content.size - 1;
  state = state.apply(state.tr.delete(end - 10, end));
  assert.deepEqual(marked(), []);
});
