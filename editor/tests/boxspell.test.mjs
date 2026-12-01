// Spelling in plain text boxes (boxspell.js, grammar.js boxIssues): a comment's reply box is checked by
// prose's own checker, as the text is (the Mac's dictionary less the words prose knows: the scientific
// dictionary, species and genes, the Dictionary), the web view's own checker off; the misspelled words
// are underlined on a see-through copy over the box; typing moves the underlines along with the text,
// the word being typed isn't underlined until you move on; a box hidden (an inactive comment card) is
// drawn when shown. (A small stand-in for the page; Python's answers stubbed.)
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location ??= { pathname: "/ui/index.html", search: "", href: "http://127.0.0.1/ui/index.html" };
Object.defineProperty(globalThis, "navigator", { value: { platform: "MacIntel", userAgent: "Mac" }, configurable: true });
const { mapIssues, spellSegments, typingWord, BoxSpelling } = await import("../src/boxspell.js");

class Node0 {
  constructor(tag, doc) {
    this.tagName = tag.toUpperCase();
    this.ownerDocument = doc;
    this.children = [];
    this.parentNode = null;
    this.style = {};
    this.attrs = {};
    this.listeners = {};
    this.className = "";
    this._text = "";
    this.scrollTop = 0;
    this.scrollLeft = 0;
  }
  get isConnected() { let e = this; while (e.parentNode) e = e.parentNode; return e === this.ownerDocument.body; }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  insertBefore(c, ref) { c.parentNode = this; const i = ref ? this.children.indexOf(ref) : -1; if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c; }
  remove() { if (this.parentNode) this.parentNode.children = this.parentNode.children.filter((c) => c !== this); this.parentNode = null; }
  get nextSibling() { const s = this.parentNode && this.parentNode.children; return s ? s[s.indexOf(this) + 1] || null : null; }
  set textContent(t) { this.children = []; this._text = t; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  addEventListener(type, f) { (this.listeners[type] ||= []).push(f); }
  removeEventListener(type, f) { this.listeners[type] = (this.listeners[type] || []).filter((g) => g !== f); }
  fire(type) { for (const f of [...(this.listeners[type] || [])]) f({ type }); }
  getBoundingClientRect() { return { left: 0, top: 0, right: 0, bottom: 0 }; }
}

class TextArea extends Node0 {
  constructor(doc) {
    super("textarea", doc);
    this.value = "";
    this.selectionStart = 0;
    this.selectionEnd = 0;
    Object.assign(this, { offsetLeft: 10, offsetTop: 50, offsetWidth: 230, clientLeft: 1, clientTop: 1, clientWidth: 228, clientHeight: 40 });
  }
  // (its inside where the copy is put: the copy's place needs no correcting)
  getBoundingClientRect() { return { left: -1, top: -1, right: 229, bottom: 41 }; }
  focus() { this.ownerDocument.activeElement = this; this.fire("focus"); }
  blur() { this.ownerDocument.activeElement = null; this.fire("blur"); }
  // (typing at the cursor: an input event after)
  type(text) {
    const a = this.selectionStart;
    this.value = this.value.slice(0, a) + text + this.value.slice(this.selectionEnd);
    this.selectionStart = this.selectionEnd = a + text.length;
    this.fire("input");
  }
}

function page() {
  const doc = { activeElement: null };
  doc.body = new Node0("body", doc);
  doc.createElement = (t) => (t === "textarea" ? new TextArea(doc) : new Node0(t, doc));
  doc.createTextNode = (t) => { const n = new Node0("#text", doc); n._text = t; return n; };
  doc.defaultView = { getComputedStyle: () => ({ fontFamily: "Helvetica", fontSize: "12.5px", whiteSpace: "pre-wrap", paddingLeft: "6px" }) };
  const card = doc.body.appendChild(doc.createElement("div"));
  const ta = card.appendChild(doc.createElement("textarea"));
  return { doc, card, ta };
}
// (setImmediate first: Node delivers later()'s messages before it runs, which a 5 ms timer alone
// doesn't promise on a busy machine, the CI's, where the timer can come due first)
const tick = (ms = 5) => new Promise((r) => setImmediate(() => setTimeout(r, ms)));
// (a checker that knows "teh" and "recieve" are wrong)
const checker = (calls = []) => async (text) => {
  calls.push(text);
  const out = [];
  for (const w of ["teh", "recieve"]) for (let k = text.indexOf(w); k >= 0; k = text.indexOf(w, k + 1)) out.push({ start: k, end: k + w.length });
  return out;
};
const underlined = (b) => (b.el && b.el.style.display !== "none" ? b.el.children.filter((c) => c.className === "gr-spelling").map((c) => c.textContent) : []);

test("the underlines move with the text: before a change they stay, after it they move, on the word changed they go", () => {
  const issues = [{ start: 0, end: 3 }, { start: 8, end: 15 }];
  // (typing in the middle: "teh and recieve" -> "teh, and recieve")
  let m = mapIssues(issues, "teh and recieve", "teh, and recieve");
  assert.deepEqual(m.issues, [{ start: 0, end: 3 }, { start: 9, end: 16 }], "a comma after a word leaves it underlined");
  assert.equal(m.at, 3);
  // (a letter added to the word: it goes, checked again when typing stops)
  m = mapIssues(issues, "teh and recieve", "tehx and recieve");
  assert.deepEqual(m.issues, [{ start: 9, end: 16 }]);
  // (a letter deleted inside the second)
  m = mapIssues(issues, "teh and recieve", "teh and recive");
  assert.deepEqual(m.issues, [{ start: 0, end: 3 }]);
  // (typed at the end: both stay)
  m = mapIssues(issues, "teh and recieve", "teh and recieve now");
  assert.deepEqual(m.issues, issues);
  // (a space deleted, joining a word onto it: it goes)
  m = mapIssues([{ start: 4, end: 7 }], "and teh", "andteh");
  assert.deepEqual(m.issues, []);
});

test("the copy's pieces: the misspelled words apart, underlined", () => {
  assert.deepEqual(spellSegments("We saw teh genome.", [{ start: 7, end: 10 }]),
    [{ text: "We saw ", bad: false }, { text: "teh", bad: true }, { text: " genome.", bad: false }]);
  assert.deepEqual(spellSegments("teh", [{ start: 0, end: 3 }, { start: 1, end: 2 }, { start: 2, end: 9 }]), [{ text: "teh", bad: true }], "overlapping and past the end: left out");
});

test("the word being typed (the cursor at its end, in the focused box) isn't underlined yet", () => {
  const { ta } = page();
  ta.value = "We saw teh";
  ta.focus();
  ta.selectionStart = ta.selectionEnd = 10;
  assert.equal(typingWord(ta, { start: 7, end: 10 }), true);
  ta.selectionStart = ta.selectionEnd = 6;
  assert.equal(typingWord(ta, { start: 7, end: 10 }), false);
  ta.blur();
  ta.selectionStart = ta.selectionEnd = 10;
  assert.equal(typingWord(ta, { start: 7, end: 10 }), false, "the box left: underlined");
});

test("a reply box: the web view's checker off, prose's underlines drawn over it after a pause in typing, the word being typed only once you move on", async () => {
  const { ta, card } = page();
  const calls = [];
  const b = new BoxSpelling(ta, { check: checker(calls), delay: 1 });
  assert.equal(ta.spellcheck, false);
  assert.equal(ta.attrs.spellcheck, "false");
  ta.focus();
  ta.type("We saw teh");
  await tick();
  assert.deepEqual(underlined(b), [], "the word being typed: not yet");
  ta.type(" chromothripsis.");
  await tick();
  assert.deepEqual(underlined(b), ["teh"]);
  assert.equal(b.el.parentNode, card, "the copy is in the card, beside the box");
  assert.equal(b.el.style.color, "transparent");
  assert.equal(b.el.style.pointerEvents, "none");
  assert.equal(b.el.style.left, "11px", "over the box's inside");
  assert.equal(b.el.textContent, ta.value, "the same text as the box, laid out the same");
  assert.ok(calls.length >= 2);
  // (fixed: no underline)
  ta.selectionStart = 8; ta.selectionEnd = 10;
  ta.type("he");
  ta.selectionStart = ta.selectionEnd = ta.value.length;
  await tick();
  assert.deepEqual(underlined(b), []);
  assert.equal(b.el.style.display, "none");
});

test("typing after an underline doesn't draw the copy again; typing before one moves it, just after the keystroke", async () => {
  const { ta } = page();
  const b = new BoxSpelling(ta, { check: checker(), delay: 50 });
  ta.value = "teh one";
  ta.focus();
  ta.selectionStart = ta.selectionEnd = 7;
  await b.run();
  assert.deepEqual(underlined(b), ["teh"]);
  let drawn = 0;
  const draw = b.draw.bind(b);
  b.draw = () => { drawn += 1; draw(); };
  ta.type(" two");
  await tick(5);
  assert.equal(drawn, 0, "typed after it: nothing drawn");
  ta.selectionStart = ta.selectionEnd = 0;
  ta.type("So ");
  await tick(5);
  assert.equal(drawn, 1, "typed before it: drawn once, moved");
  assert.deepEqual(b.issues, [{ start: 3, end: 6 }]);
  assert.deepEqual(underlined(b), ["teh"]);
  b.detach();
});

test("a hidden box (an inactive comment card's) is drawn when shown again", async () => {
  const { ta } = page();
  ta.value = "We recieve them.";
  ta.offsetWidth = 0;
  const b = new BoxSpelling(ta, { check: checker(), delay: 1 });
  await tick();
  assert.equal(b.stale, true);
  assert.deepEqual(underlined(b), []);
  ta.offsetWidth = 230;
  b.refresh();
  assert.deepEqual(underlined(b), ["recieve"]);
});

test("Check Spelling off: nothing underlined", async () => {
  const { ta } = page();
  ta.value = "teh";
  const calls = [];
  const b = new BoxSpelling(ta, { check: checker(calls), on: () => false, delay: 1 });
  await tick();
  assert.deepEqual(underlined(b), []);
  assert.equal(calls.length, 0);
});

test("the checker: the Mac's misspelled words, less the scientific dictionary's, species, your Dictionary and abbreviations; asked once per text", async () => {
  const calls = [];
  globalThis.fetch = async (_url, req) => {
    const { method, args } = JSON.parse(req.body);
    calls.push({ method, args });
    const answers = {
      scidict_status: { installed: true, parts: [], mine: null },
      spelling_check: (texts) => texts.map((t) => ["chromothripsis", "Helianthus", "teh", "UMAP", "seedlots"].map((w) => [t.indexOf(w), t.indexOf(w) + w.length]).filter(([a]) => a >= 0)),
      scidict_known: (items) => items.map(([w]) => w === "chromothripsis"),
    };
    const a = answers[method];
    return { json: async () => ({ result: typeof a === "function" ? a(...args) : a ?? null }) };
  };
  const { Grammar } = await import("../src/grammar.js");
  const { makeLists } = await import("../src/italics.js");
  const app = { prefs: { grammar: { words: ["seedlots"] } }, settings: {}, spellingLanguage: () => "en-GB",
    italicLists: () => makeLists({ genera: ["Helianthus"] }), abbrevDefs: () => new Map([["UMAP", "x"]]) };
  const g = new Grammar(app);
  const text = "chromothripsis in Helianthus seedlots: teh UMAP shows it.";
  const got = await g.boxIssues(text);
  assert.deepEqual(got.map((i) => text.slice(i.start, i.end)), ["teh"]);
  assert.deepEqual(calls.find((c) => c.method === "spelling_check").args, [[text], "en-GB"]);
  await g.boxIssues(text);
  assert.equal(calls.filter((c) => c.method === "spelling_check").length, 1, "the same text: not asked again");
  // (Check Spelling off: nothing asked)
  app.prefs.spelling = false;
  assert.deepEqual(await g.boxIssues("teh again"), []);
  assert.equal(calls.filter((c) => c.method === "spelling_check").length, 1);
});
