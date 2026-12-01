// A capital at a sentence's start as you type (capitals.js): only where a sentence really starts, not
// after ")", a symbol, "Fig.", "e.g." or "et al."; Backspace straight after puts back what was typed,
// and that word stays as typed; the Mac's capital elsewhere turned away.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { history } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { capitalsPlugin, capitalAt, onlyCapital, undoCapital } from "../src/capitals.js";

const N = schema.nodes;

// A stand-in view: typing goes through the plugin's handleTextInput, then into the text
function viewWith(text = "", on = true) {
  const plugin = capitalsPlugin({ on: () => on });
  const doc = N.doc.create(null, [N.paragraph.create(null, text ? schema.text(text) : null)]);
  let state = EditorState.create({ doc, plugins: [history(), plugin] });
  state = state.apply(state.tr.setSelection(TextSelection.atEnd(state.doc)));
  const view = { get state() { return state; }, dispatch(tr) { state = state.apply(tr); }, plugin };
  view.type = async (s) => {
    for (const ch of s) {
      const { from, to } = state.selection;
      if (!plugin.props.handleTextInput(view, from, to, ch)) view.dispatch(state.tr.insertText(ch, from, to));
      await Promise.resolve();
      await Promise.resolve();
    }
  };
  view.text = () => state.doc.textContent;
  return view;
}

test("where a word gets its capital", () => {
  const at = (s) => capitalAt(s, s.length - 1);
  assert.equal(at("the "), 0);
  assert.equal(at("Trees grew. the "), 12);
  assert.equal(at("Trees grew (Fig. 1A). the "), 22);
  assert.equal(at("Grown in SFL-1. the "), 16);
  assert.equal(at("Kept at 37 °C. then "), 15);
  assert.equal(at("Trees grew (Fig. 1A) the "), -1);
  assert.equal(at("Trees (see above) grew "), -1);
  assert.equal(at("See Fig. the "), -1);
  assert.equal(at("Smith et al. showed "), -1);
  assert.equal(at("In the U.S. the "), -1);
  assert.equal(at("e.g. the "), -1);
  assert.equal(at("Done. mRNA "), -1);
  assert.equal(at("Done. p53 "), -1);
  assert.equal(at("Done. n "), -1);
  assert.equal(at("Done. a "), 6);
});

test("typed: a capital where a sentence starts, none after a closing bracket; Backspace keeps what was typed", async () => {
  const v = viewWith();
  await v.type("the trees grew (Fig. 1A) and then died. so ");
  assert.equal(v.text(), "The trees grew (Fig. 1A) and then died. So ");
  // Backspace straight after: as typed, and not given a capital again when typing goes on
  assert.equal(undoCapital(v.state, (tr) => v.dispatch(tr)), true);
  assert.equal(v.text(), "The trees grew (Fig. 1A) and then died. so ");
  await v.type("it went.");
  assert.equal(v.text(), "The trees grew (Fig. 1A) and then died. so it went.");
  // (switched off: as typed)
  const off = viewWith("", false);
  await off.type("the end. so ");
  assert.equal(off.text(), "the end. so ");
});

test("the Mac's capital: only at a sentence's start", () => {
  assert.equal(onlyCapital("then", "Then"), true);
  assert.equal(onlyCapital("then", "than"), false);
  assert.equal(onlyCapital("Then", "Then"), false);
  const v = viewWith("Trees grew (Fig. 1A) then died. so it went.");
  const before = v.plugin.props.handleDOMEvents.beforeinput;
  const ev = (from, to, data) => {
    const e = { inputType: "insertReplacementText", data, prevented: false, preventDefault() { this.prevented = true; },
      getTargetRanges: () => [{ collapsed: false, startContainer: from, startOffset: 0, endContainer: to, endOffset: 0 }] };
    return e;
  };
  const text = v.text();
  const view = { state: v.state, posAtDOM: (n) => n };
  const at = (w) => text.indexOf(w) + 1;
  const e1 = ev(at("then"), at("then") + 4, "Then");
  assert.equal(before(view, e1), true);
  assert.equal(e1.prevented, true);
  const e2 = ev(at("so"), at("so") + 2, "So");
  assert.equal(before(view, e2), false);
  assert.equal(e2.prevented, false);
});
