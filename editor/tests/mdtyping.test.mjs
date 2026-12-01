// Markdown-style typing (fix plan 22 Nov, W5): `code` and $x^2$ as you type (mdtyping.js), and
// inline code kept out of the checkers.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState, TextSelection } from "prosemirror-state";
import { inputRules, undoInputRule, smartQuotes } from "prosemirror-inputrules";
import { history } from "prosemirror-history";
import { schema } from "../src/schema.js";
import { markdownTypingPlugins, texOfTyped, MATH_RE, mathText } from "../src/mdtyping.js";
import { autocorrectRules } from "../src/symbols.js";
import { blockText } from "../src/grammarcore.js";
import { docToPandoc } from "../src/pandoc.js";

const N = schema.nodes, M = schema.marks;
const docOf = (...blocks) => N.doc.create(null, [N.title.create(null, schema.text("T")), ...blocks]);

// An editor with the typing rules in prose's order (mdtyping's first), typed into key by key
function editor({ on = () => true, codes } = {}) {
  const told = [];
  const plugins = [...markdownTypingPlugins({ on, told: (k) => told.push(k) }),
    inputRules({ rules: [...autocorrectRules(() => true, codes), ...smartQuotes] }), history()];
  let state = EditorState.create({ schema, doc: docOf(N.paragraph.create()), plugins });
  state = state.apply(state.tr.setSelection(TextSelection.create(state.doc, state.doc.content.size - 1)));
  const view = { composing: false, get state() { return state; }, dispatch(tr) { state = state.apply(tr); } };
  const type = (text) => {
    for (const ch of text) {
      const at = state.selection.from;
      if (!view.state.plugins.some((p) => p.props.handleTextInput && p.props.handleTextInput(view, at, at, ch))) view.dispatch(state.tr.insertText(ch, at, at));
    }
  };
  const backspace = () => undoInputRule(view.state, view.dispatch);
  const select = (at) => view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, at)));
  const para = () => state.doc.lastChild;
  const read = () => { let s = ""; para().forEach((c) => { s += c.isText ? (c.marks.some((m) => m.type === M.code) ? `<${c.text}>` : c.text) : c.type === N.math_inline ? `[${c.attrs.tex}]` : "?"; }); return s; };
  return { type, backspace, select, read, para, told, get state() { return state; } };
}

test("`text` in backticks becomes inline code as the closing ` is typed; what's typed next isn't code; Backspace puts the backticks back", () => {
  const e = editor();
  e.type("Run `samtools sort` now");
  assert.equal(e.read(), "Run <samtools sort> now");
  assert.deepEqual(e.told, ["code"]);
  const e2 = editor();
  e2.type("Run `ls -l`");
  assert.equal(e2.read(), "Run <ls -l>");
  assert.ok(e2.backspace());
  assert.equal(e2.read(), "Run `ls -l`");
});

test("Backticks that aren't code: inside a word, nothing but spaces, ``` for a code box; switched off", () => {
  for (const typed of ["don`t", "a ` ` b", "``", "x\\`y`"]) {
    const e = editor();
    e.type(typed);
    assert.equal(e.read(), typed);
  }
  const off = editor({ on: () => false });
  off.type("a `b` c");
  assert.equal(off.read(), "a `b` c");
});

test("Inside inline code, smart quotes and AutoCorrect leave the text as typed", () => {
  const e = editor();
  e.type("`ab`");
  e.select(e.state.selection.from - 1);   // (between a and b)
  e.type("\"x\" \\alpha ");
  assert.equal(e.read(), "<a\"x\" \\alpha b>");
});

test("$x^2$ becomes an inline equation as the closing $ is typed; Backspace straight after puts the text back", () => {
  const e = editor();
  e.type("Area $x^2$ grows");
  assert.equal(e.read(), "Area [x^2] grows");
  assert.deepEqual(e.told, ["math"]);
  const e2 = editor();
  e2.type("so $\\frac{a}{b}$");
  assert.equal(e2.read(), "so [\\frac{a}{b}]");
  assert.ok(e2.backspace());
  assert.equal(e2.read(), "so $\\frac{a}{b}$");
});

test("Prices stay as typed (pandoc's rule): $5 and $10, $5–$10, a space inside either $, \\$", () => {
  const e = editor();
  e.type("It costs $5 and $10 today");
  assert.equal(e.read(), "It costs $5 and $10 today");
  const e2 = editor();
  e2.type("From $5–$10.");
  assert.equal(e2.read(), "From $5–$10.", "the second $ is followed by a digit: text again");
  const e3 = editor();
  e3.type("a $ b$ and $c $ and \\$d$");
  assert.equal(e3.read(), "a $ b$ and $c $ and \\$d$");
  assert.equal(mathText(" x"), null);
  assert.equal(mathText("x "), null);
  assert.ok(!MATH_RE.test("$$x$"));
});

test("AutoCorrect's symbols typed before the $ closes go back to LaTeX in the equation", () => {
  const e = editor();
  e.type("with $\\alpha + \\beta \\leq 1$");
  assert.equal(e.read(), "with [\\alpha + \\beta \\leq 1]");
  assert.equal(texOfTyped("37°C ± 2 µm × f’"), "37^\\circ C \\pm 2 \\mu m \\times f'");
  assert.equal(texOfTyped("αx"), "\\alpha x");
});

test("Equations and code go to pandoc as Math and Code (Typst, LaTeX and Word read them)", () => {
  const e = editor();
  e.type("Run `ls` with $x^2$.");
  const pd = docToPandoc(e.state.doc, {});
  const inl = pd.blocks[pd.blocks.length - 1].c;
  assert.ok(inl.some((x) => x.t === "Code" && x.c[1] === "ls"));
  assert.ok(inl.some((x) => x.t === "Math" && x.c[0].t === "InlineMath" && x.c[1] === "x^2"));
});

test("The checkers read inline code as one stand-in, so spelling and grammar skip it", () => {
  const p = N.paragraph.create(null, [schema.text("Run "), schema.text("smtools srt", [M.code.create()]), schema.text(" now")]);
  const b = blockText(p, 1);
  assert.equal(b.text, "Run x now");
  assert.ok(b.stand[4]);
  assert.equal(b.starts[4], 5);
  assert.equal(b.ends[4], 16);
  assert.equal(b.starts[5], 16);
  // (and the code mark is spelling-free in the page)
  assert.deepEqual(M.code.spec.toDOM(M.code.create()), ["code", { spellcheck: "false" }, 0]);
});

