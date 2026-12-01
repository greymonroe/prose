// Find and Replace's options: Word's wildcards (and \1 in the replacement), regular expressions,
// formatting (with nothing typed: all text with it), and replacing with formatting; a bad pattern
// says what's wrong.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { findAll, wildcardSource, replacementFor, searchPlugin, setSearch, replaceAll, replaceCurrent, findNext, findFirst, revealDelta, searchKey, replaceToggle } from "../src/search.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const doc = (...paras) => N.doc.create(null, [N.title.create(null, t("Find")), ...paras.map((p) => N.paragraph.create(null, p))]);
const texts = (d, q, opts) => findAll(d, q, opts).map((m) => m.text);

test("Word's wildcards: ? * @ [ ] [! ] < > { }", () => {
  const d = doc([t("SFL-1 and SFL-12 and SFL2; color colour; tree trees; aaa b; cat cut cot")]);
  const w = (q) => texts(d, q, { mode: "wildcards", caseSensitive: true });
  assert.deepEqual(w("SFL-?"), ["SFL-1", "SFL-1"]);
  assert.deepEqual(w("SFL-[0-9]@"), ["SFL-1", "SFL-12"]);
  assert.deepEqual(w("colo*r"), ["color", "colour"]);
  assert.deepEqual(w("<tree>"), ["tree"]);
  assert.deepEqual(w("c[!a]t"), ["cut", "cot"]);
  assert.deepEqual(w("a{3}"), ["aaa"]);
  assert.equal(wildcardSource("\\?"), "\\?");
  assert.match(findAll(d, "a{", { mode: "wildcards" }).error, /needs a count/);
});

test("regular expressions, and the groups in the replacement", () => {
  const d = doc([t("Smith 2020 and Lee 2019")]);
  assert.deepEqual(texts(d, "\\b\\d{4}\\b", { mode: "regex" }), ["2020", "2019"]);
  assert.match(findAll(d, "(", { mode: "regex" }).error, /Not a regular expression/);
  const m = findAll(d, "(<[A-Z][a-z]@>) (<[0-9]{4}>)", { mode: "wildcards", caseSensitive: true });
  assert.deepEqual(m.map((x) => x.groups), [["Smith", "2020"], ["Lee", "2019"]]);
  assert.equal(replacementFor("\\2 (\\1)", m[0], "wildcards"), "2020 (Smith)");
  assert.equal(replacementFor("[^&]", m[0], "wildcards"), "[Smith 2020]");
  assert.equal(replacementFor("$2-$1", findAll(d, "(\\w+) (\\d+)", { mode: "regex" })[0], "regex"), "2020-Smith");
  assert.equal(replacementFor("\\1", m[0], "plain"), "\\1", "plain text: as typed");
});

test("by formatting: only italic matches; with nothing typed, every italic run; replaced with formatting", () => {
  const em = [M.em.create()], strong = [M.strong.create()];
  const d = doc([t("In vitro and "), t("in vitro", em), t(" here; "), t("Bold words", strong), t(" and "), t("Helianthus", em), t(".")]);
  assert.deepEqual(texts(d, "in vitro", { format: { italic: true } }), ["in vitro"]);
  assert.deepEqual(texts(d, "in vitro", { format: { italic: false } }), ["In vitro"]);
  assert.deepEqual(texts(d, "", { format: { italic: true } }), ["in vitro", "Helianthus"]);
  assert.deepEqual(texts(d, "", { format: { bold: true } }), ["Bold words"]);
  let state = EditorState.create({ schema, doc: d, plugins: [searchPlugin()] });
  const view = { get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  setSearch(view, "in vitro", { format: { italic: false } });
  assert.equal(replaceAll(view, "in vitro", { format: { italic: true } }), 1);
  assert.deepEqual(texts(state.doc, "", { format: { italic: true } }), ["in vitro", "in vitro", "Helianthus"]);
  assert.equal(findAll(state.doc, "in vitro", { format: { italic: false } }).length, 0, "now italic, both");
  // One at a time, with a group
  setSearch(view, "(Bold) words", { mode: "regex" });
  findNext(view);
  replaceCurrent(view, "$1 text", { mode: "regex", format: { bold: false } });
  assert.match(state.doc.textContent, /Bold text/);
  assert.deepEqual(texts(state.doc, "", { format: { bold: true } }), [], "no longer bold");
});

// Find hops to the match: what's typed selects the first match after the cursor; Next, Previous,
// Replace and Replace All say where theirs is, to be scrolled to clear of the Find bar
test("typing selects the first match at or after the cursor, and each step says where its match is", () => {
  const d = doc([t("leaf one")], [t("leaf two")], [t("leaf three")]);
  let state = EditorState.create({ schema, doc: d, plugins: [searchPlugin()] });
  const view = { get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  const at = findAll(d, "leaf").map((m) => m.from);
  // (the cursor in the second paragraph, after its "leaf")
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, at[1] + 2)));
  const shown = [];
  const reveal = (from, to) => shown.push([from, to]);
  setSearch(view, "leaf", {});
  const first = findFirst(view, reveal);
  assert.equal(first.index, 2, "the first at or after the cursor");
  assert.deepEqual([state.selection.from, state.selection.to], [at[2], at[2] + 4]);
  assert.deepEqual(shown.at(-1), [at[2], at[2] + 4], "shown");
  assert.equal(searchKey.getState(state).current, 2);
  // Next wraps to the first; Previous goes back
  assert.equal(findNext(view, false, reveal).index, 0);
  assert.deepEqual(shown.at(-1), [at[0], at[0] + 4]);
  assert.equal(findNext(view, true, reveal).index, 2);
  // (a cursor before every match: the first)
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, 1)));
  assert.equal(findFirst(view, reveal).index, 0);
  // Replace: the next one shown; the last replaced, the replacement shown
  replaceCurrent(view, "blade", { reveal });
  assert.equal(state.selection.from, findAll(state.doc, "leaf")[0].from, "on to the next");
  // Replace All: where the last replacement is
  setSearch(view, "leaf", {});
  assert.equal(replaceAll(view, "petiole", { reveal }), 2);
  const [from, to] = shown.at(-1);
  assert.equal(state.doc.textBetween(from, to), "petiole");
  assert.ok(from > state.doc.content.size - state.doc.lastChild.nodeSize, "the last one, in the third paragraph");
  // Nothing found: nothing selected
  setSearch(view, "bark", {});
  assert.equal(findFirst(view, reveal), null);
});

test("revealDelta: no scroll when the match shows clear of the Find bar; otherwise to the middle below it", () => {
  const view = { top: 100, bottom: 700, left: 0, right: 1000 };
  const bar = { top: 108, bottom: 160, left: 600, right: 980 };
  // In view and clear of the bar
  assert.deepEqual(revealDelta({ top: 400, bottom: 418, left: 100, right: 140 }, view, bar), { dx: 0, dy: 0 });
  // Far down the document: brought to the middle of the part under the bar ((160 + 700) / 2 = 430)
  assert.deepEqual(revealDelta({ top: 5000, bottom: 5018, left: 100, right: 140 }, view, bar), { dx: 0, dy: 4579 });
  // Above the window
  assert.ok(revealDelta({ top: -900, bottom: -882, left: 100, right: 140 }, view, bar).dy < 0);
  // Under the Find bar: moved down out from under it
  const d = revealDelta({ top: 130, bottom: 148, left: 700, right: 760 }, view, bar);
  assert.ok(d.dy < 0 && 130 - d.dy > 160, JSON.stringify(d));
  // Without the bar, the same match at the top is in view
  assert.deepEqual(revealDelta({ top: 130, bottom: 148, left: 700, right: 760 }, view, null), { dx: 0, dy: 0 });
  // Off to the side (a narrow window): brought in sideways
  assert.ok(revealDelta({ top: 400, bottom: 418, left: 1200, right: 1260 }, view, null).dx > 0);
});

test("the Find bar's Find & Replace button says whether it shows or hides the Replace fields", () => {
  assert.deepEqual(replaceToggle(false), { label: "Find & Replace ▾", title: "Show the Replace fields (⌃H)" });
  assert.deepEqual(replaceToggle(true), { label: "Find & Replace ▴", title: "Hide the Replace fields" });
});
