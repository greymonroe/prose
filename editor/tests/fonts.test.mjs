// Fonts on the page: the one named, then free look-alikes for a computer without it, then its kind.
import { test } from "node:test";
import assert from "node:assert/strict";
import { fontStack, setFallbacks } from "../src/fonts.js";
import { schema } from "../src/schema.js";

test("a font's look-alikes follow it, then its kind (serif, sans-serif, monospace)", () => {
  setFallbacks({ Arial: ["Helvetica", "Liberation Sans"], "Times New Roman": ["Liberation Serif"] });
  assert.equal(fontStack("Arial"), '"Arial", "Helvetica", "Liberation Sans", sans-serif');
  assert.equal(fontStack("Times New Roman", false), '"Times New Roman", "Liberation Serif"');
  assert.equal(fontStack("Courier New"), '"Courier New", monospace');
  assert.equal(fontStack('Odd "Font'), '"Odd Font", serif', "no quote breaks out");
  assert.equal(fontStack(""), "");
  const spec = schema.marks.font.spec.toDOM(schema.marks.font.create({ family: "Arial" }));
  assert.match(spec[1].style, /"Liberation Sans"/);
  setFallbacks({});
});
