// Making a journal of your own (journalcreate.js): what the guidelines' review shows for each value,
// how an edited value is read back, and the form's line about where a draft's values came from.
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location ??= { pathname: "/ui/index.html", search: "", href: "http://127.0.0.1/ui/index.html" };
const { shown, edited, draftNote } = await import("../src/journalcreate.js");

test("a value found in the guidelines is shown in words, and an edit is read back", () => {
  const widths = { field: "figures.types", value: [{ name: "Single column", width_mm: 85 }, { name: "Double column", width_mm: 175 }] };
  assert.equal(shown(widths), "Single column 85 mm; Double column 175 mm");
  assert.deepEqual(edited(widths, "Single column 84 mm; Double column 174 mm"), [{ name: "Single column", width_mm: 84 }, { name: "Double column", width_mm: 174 }]);
  assert.equal(edited(widths, "eighty-four"), null, "not a width: left out");
  const words = { field: "limits.abstract_words", value: 250 };
  assert.equal(shown(words), "250");
  assert.equal(edited(words, "1,200"), 1200);
  assert.equal(edited(words, "none"), null);
  const formats = { field: "figures.export.formats", value: ["tiff", "eps"] };
  assert.equal(shown(formats), "tiff, eps");
  assert.deepEqual(edited(formats, "TIFF, PDF"), ["tiff", "pdf"]);
  const sections = { field: "structure.sections", value: [{ kind: "introduction", name: "Introduction" }, { kind: "methods", name: "Methods" }] };
  assert.equal(shown(sections), "Introduction, Methods");
  assert.deepEqual(edited(sections, "anything"), sections.value, "kept or skipped as found");
});

test("the form says where a draft's values came from", () => {
  const j = { name: "The Plant Cell", issn: { print: "1040-4651", online: "1531-298X" }, references: { csl: "the-plant-cell", citations: "author-date" },
    evidence: { guidelines_read: { fields: [{}, {}, {}] } } };
  assert.equal(draftNote(j), "Started with ISSN 1040-4651, 1531-298X; reference style the-plant-cell (author and year); 3 values from its author guidelines. Add what's missing (figure sizes are needed), then Save.");
  assert.equal(draftNote({ name: "X" }), "");
});
