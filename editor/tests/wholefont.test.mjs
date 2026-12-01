// The document's font for all its text (Format ▸ Font for Whole Document…, settings.font) over the
// journal's, the font a journal's author guidelines ask for, and whose font is in use: docstyles.js,
// as prose/journals.py's with_font and document_styles
import { test } from "node:test";
import assert from "node:assert/strict";
import { withFont, documentFont, documentStyles, statedFont, fontInUse, fontWords, styleDefault } from "../src/docstyles.js";

const TNR = "Times New Roman";
const nature = {
  name: "Nature",
  styles: { normal: { font: TNR, size: 12 }, title: { font: TNR, size: 17 }, h1: { font: TNR, size: 14 }, h2: { font: TNR, size: 12 },
    h3: { font: TNR, size: 12 }, quote: { font: TNR, size: 12 }, caption: { font: TNR, size: 9.5 } },
  manuscript_font: { status: "stated", font: TNR, size: 12, quote: "a ‘standard’ font, preferably 12-point Times New Roman" },
};
const cell = { ...nature, name: "Cell", manuscript_font: { status: "to confirm", font: null, size: null } };

test("one font and size for all the text, the other sizes in proportion to the main text's", () => {
  const all = withFont(nature.styles, "Arial", 11);
  assert.deepEqual(all.normal, { font: "Arial", size: 11 });
  assert.deepEqual(all.title, { font: "Arial", size: 15.5 });   // (17 × 11/12 = 15.58)
  assert.deepEqual(all.h1, { font: "Arial", size: 13 });
  assert.deepEqual(all.caption, { font: "Arial", size: 8.5 });   // (9.5 × 11/12 = 8.71)
  assert.equal(documentFont({}), null);
  assert.deepEqual(documentFont({ font: { font: "Arial", size: "11" } }), { font: "Arial", size: 11 });
});

test("a style's own font wins over the whole document's, which wins over the journal's", () => {
  const settings = { font: { font: "Arial", size: 11 }, styles: { h1: { font: "Georgia" } } };
  const own = documentStyles(nature, settings);
  assert.deepEqual(styleDefault(nature, own, "normal"), { font: "Arial", size: 11 });
  assert.deepEqual(styleDefault(nature, own, "h1"), { font: "Georgia", size: 13 });
  assert.deepEqual(styleDefault(nature, documentStyles(nature, {}), "normal"), { font: TNR, size: 12 });
  // (a font with no size, or a size with no font: only that part changes)
  assert.deepEqual(styleDefault(nature, documentStyles(nature, { font: { font: "Arial" } }), "title"), { font: "Arial", size: 17 });
  assert.deepEqual(styleDefault(nature, documentStyles(nature, { font: { size: 10 } }), "normal"), { font: TNR, size: 10 });
});

test("whose font is in use: the journal's stated one, his own, or the template's", () => {
  assert.deepEqual(statedFont(nature), { font: TNR, size: 12 });
  assert.equal(statedFont(cell), null);
  assert.equal(fontInUse(nature, {}).who, "journal");
  assert.equal(fontInUse(cell, {}).who, "template");
  const mine = fontInUse(nature, { font: { font: "Arial", size: 11 } });
  assert.equal(mine.who, "document");
  assert.equal(fontWords(mine), "Arial 11 pt");
  assert.equal(fontInUse(nature, { styles: { h1: { font: "Georgia" } } }).who, "document");
  // (a switch keeps his font: the settings don't name the journal)
  assert.equal(fontWords(fontInUse(cell, { font: { font: "Arial", size: 11 } })), "Arial 11 pt");
});
