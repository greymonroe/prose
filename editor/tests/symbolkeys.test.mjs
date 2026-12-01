// Symbols as you type (fix plan 22 Nov, W5): the hold menus and typed codes (symbolkeys.js), and
// your own lists used by AutoCorrect in the text too.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { inputRules } from "prosemirror-inputrules";
import { schema } from "../src/schema.js";
import { autocorrectRules } from "../src/symbols.js";
import { HOLD_DEFAULTS, holdChoices, numberPick, codeBefore, holdMap, codeMap, parseHold, parseCodes, holdText, codesText, scrollMovesAnchor } from "../src/symbolkeys.js";

const N = schema.nodes;

// AutoCorrect's rules in an editor, typed into key by key
function editor(codes) {
  const plugin = inputRules({ rules: autocorrectRules(() => true, codes) });
  let state = EditorState.create({ schema, doc: N.doc.create(null, [N.title.create(null, schema.text("T")), N.paragraph.create()]), plugins: [plugin] });
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, state.doc.content.size - 1)));
  const view = { composing: false, get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  const type = (text) => { for (const ch of text) { const at = state.selection.from; if (!plugin.props.handleTextInput(view, at, at, ch)) view.dispatch(state.tr.insertText(ch, at, at)); } };
  return { type, read: () => state.doc.lastChild.textContent };
}

test("Hold menus: m µ, d °, the Mac's accents first for a vowel, then prose's; number keys pick (0 the tenth)", () => {
  assert.deepEqual(holdChoices(HOLD_DEFAULTS, "m"), ["µ"]);
  assert.equal(holdChoices(HOLD_DEFAULTS, "d")[0], "°");
  const a = holdChoices(HOLD_DEFAULTS, "a");
  assert.deepEqual(a.slice(0, 8), [..."àáâäæãåā"]);
  assert.ok(a.includes("α") && a.includes("Å"));
  assert.ok(a.length <= 10);
  assert.deepEqual(holdChoices(HOLD_DEFAULTS, "e").slice(0, 2), ["è", "é"]);
  assert.deepEqual(holdChoices(HOLD_DEFAULTS, "-"), ["–", "—", "−"]);
  assert.equal(holdChoices(HOLD_DEFAULTS, "<")[0], "≤");
  assert.equal(holdChoices(HOLD_DEFAULTS, "x")[0], "×");
  assert.deepEqual(holdChoices(HOLD_DEFAULTS, "j"), []);
  assert.equal(numberPick("1"), 0);
  assert.equal(numberPick("9"), 8);
  assert.equal(numberPick("0"), 9);
  assert.equal(numberPick("a"), -1);
});

test("Typed codes in a text box: \\mu then a space or punctuation; unknown names stay", () => {
  assert.deepEqual(codeBefore("10 \\mu ", codeMap({})), { start: 3, typed: "\\mu ", out: "µ " });
  assert.deepEqual(codeBefore("(\\pm)", codeMap({})), { start: 1, typed: "\\pm)", out: "±)" });
  assert.equal(codeBefore("C:\\temp ", codeMap({})), null);
  assert.equal(codeBefore("\\toString ", codeMap({})), null);
  assert.equal(codeBefore("\\mu", codeMap({})), null, "not until the space");
});

test("Your own lists (Settings ▸ Symbol Shortcuts) replace prose's, in the menus, the boxes and AutoCorrect in the text", () => {
  const prefs = { symbolHold: { m: "µΜ", q: "ℚ" }, symbolCodes: { um: "µm" } };
  assert.deepEqual(holdChoices(holdMap(prefs), "q"), ["ℚ"]);
  assert.deepEqual(holdChoices(holdMap(prefs), "d"), []);
  assert.deepEqual(codeBefore("5 \\um.", codeMap(prefs)), { start: 2, typed: "\\um.", out: "µm." });
  const e = editor(() => codeMap(prefs));
  e.type("5 \\um and \\mu ");
  assert.equal(e.read(), "5 µm and \\mu ");
  assert.deepEqual(parseHold(holdText({ m: "µ", "-": "–—" })), { m: "µ", "-": "–—" });
  assert.deepEqual(parseCodes(codesText({ deg: "°" })), { deg: "°" });
});

test("The hold menu shuts when the page or the box it's typed in scrolls, not when another pane scrolls by itself", () => {
  const editor = { nodeType: 1, contains: (x) => x === editor };
  const scroller = { nodeType: 1, contains: (x) => x === scroller || x === editor };
  const pagesPane = { nodeType: 1, contains: (x) => x === pagesPane };
  const doc = { nodeType: 9 };
  assert.equal(scrollMovesAnchor(scroller, editor), true);     // (the page with the text in it)
  assert.equal(scrollMovesAnchor(editor, editor), true);       // (the box itself)
  assert.equal(scrollMovesAnchor(doc, editor), true);          // (the whole window)
  assert.equal(scrollMovesAnchor(pagesPane, editor), false);   // (Pages Beside following the cursor)
  assert.equal(scrollMovesAnchor(null, editor), true);
});
