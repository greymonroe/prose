// The Mac's own writing help (machelp.js): off unless Settings turns it on; the page's
// writingsuggestions attribute and every text box follow the setting, a box focused later too
// (completion.js noWritingSuggestions).
import { test } from "node:test";
import assert from "node:assert/strict";
import { PREF, macHelpOn, suggestionsValue, applyToPage, settingsHTML, fromSettings } from "../src/machelp.js";
import { noWritingSuggestions } from "../src/completion.js";

// A page without a browser: elements with attributes, a focusin listener
function el(tag) {
  const attrs = {};
  return { tag, attrs, getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = String(v); }, hasAttribute: (k) => k in attrs,
    matches: (sel) => sel.split(",").some((x) => x.trim() === tag || (x.trim() === "[contenteditable]" && "contenteditable" in attrs)) };
}
function fakeDoc(boxes) {
  const listeners = [];
  return { documentElement: el("html"), boxes, querySelectorAll: () => boxes, addEventListener: (type, fn) => listeners.push([type, fn]),
    focus(box) { for (const [type, fn] of listeners) if (type === "focusin") fn({ target: box }); } };
}

test("Off unless switched on: missing, false or anything but true is off", () => {
  assert.equal(macHelpOn(null), false);
  assert.equal(macHelpOn({}), false);
  assert.equal(macHelpOn({ [PREF]: false }), false);
  assert.equal(macHelpOn({ [PREF]: "yes" }), false);
  assert.equal(macHelpOn({ [PREF]: true }), true);
  assert.equal(suggestionsValue({}), "false");
  assert.equal(suggestionsValue({ [PREF]: true }), "true");
});

test("The page, its text boxes and a box focused later follow the setting", () => {
  const field = el("input"), box = el("textarea"), later = el("textarea");
  const doc = fakeDoc([field, box]);
  noWritingSuggestions(doc);
  assert.equal(doc.documentElement.getAttribute("writingsuggestions"), "false");
  doc.focus(later);
  assert.equal(later.getAttribute("writingsuggestions"), "false");
  applyToPage({ [PREF]: true }, doc);
  assert.equal(doc.documentElement.getAttribute("writingsuggestions"), "true");
  assert.equal(field.getAttribute("writingsuggestions"), "true");
  assert.equal(box.getAttribute("writingsuggestions"), "true");
  const another = el("input");
  doc.focus(another);
  assert.equal(another.getAttribute("writingsuggestions"), "true");
  applyToPage({ [PREF]: false }, doc);
  assert.equal(field.getAttribute("writingsuggestions"), "false");
  doc.focus(another);
  assert.equal(another.getAttribute("writingsuggestions"), "false");
});

test("Switched on before the editor starts: the page starts with the Mac's predictions", () => {
  const doc = fakeDoc([]);
  applyToPage({ [PREF]: true }, doc);
  noWritingSuggestions(doc);
  assert.equal(doc.documentElement.getAttribute("writingsuggestions"), "true");
});

test("Settings shows the switch on a Mac only, and saves what it says", () => {
  assert.equal(settingsHTML({}, false), "");
  const html = settingsHTML({ [PREF]: true }, true);
  assert.match(html, /class="mac-help" checked/);
  assert.match(html, /Writing Tools/);
  assert.doesNotMatch(settingsHTML({}, true), /checked/);
  assert.deepEqual(fromSettings({ querySelector: () => ({ checked: true }) }), { [PREF]: true });
  assert.deepEqual(fromSettings({ querySelector: () => null }), {});
});
