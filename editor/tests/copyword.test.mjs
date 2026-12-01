// Copying to Word (copyword.js; the real copy, the clipboard and Word's HTML are checked in the
// self-test, "Copied to Word…", and tests/test_maccopy.py): every highlight prose has goes to Word
// as Word's own highlight name.
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location ||= { pathname: "/ui/index.html", search: "" };
const { MSO_HIGHLIGHT, copiedForWord } = await import("../src/copyword.js");
const { HIGHLIGHTS } = await import("../src/colors.js");

test("each of prose's 15 highlights has Word's name for it", () => {
  assert.deepEqual(Object.keys(MSO_HIGHLIGHT).sort(), HIGHLIGHTS.map(([k]) => k).sort());
  assert.equal(new Set(Object.values(MSO_HIGHLIGHT)).size, 15);
});

test("the copy itself is ProseMirror's: the hook never takes it over, and does nothing off the Mac or with nothing selected", () => {
  const view = { state: { selection: { empty: true } } };
  assert.equal(copiedForWord(view, { clipboardData: {} }, true), false);
  assert.equal(copiedForWord({ state: { selection: { empty: false } } }, { clipboardData: {} }, false), false);
});
