// Documents' endings (paths.js splitExt, with the lists prose's app info gives): prose's .pwf and the
// older .prose, mosaic's .mff and the older .mosaic and .figasm. A name is split at the one it ends
// with, in any case; any other ending isn't a document's.
import { test } from "node:test";
import assert from "node:assert/strict";
import { splitExt } from "../src/paths.js";

const DOC = [".pwf", ".prose"], MOSAIC = [".mff", ".mosaic", ".figasm"];

test("prose documents: .pwf and the older .prose, in any case", () => {
  assert.deepEqual(splitExt("/Users/a/Paper.pwf", DOC), ["/Users/a/Paper", ".pwf"]);
  assert.deepEqual(splitExt("C:\\Users\\a\\Old paper.PROSE", DOC), ["C:\\Users\\a\\Old paper", ".PROSE"]);
  assert.deepEqual(splitExt("Paper.docx", DOC), ["Paper.docx", ""]);
  assert.deepEqual(splitExt(null, DOC), ["", ""]);
});

test("mosaic documents: .mff, .mosaic and .figasm, for a figure's journal copy named like its document", () => {
  assert.deepEqual(splitExt("main_figures_v1.mff", MOSAIC), ["main_figures_v1", ".mff"]);
  assert.deepEqual(splitExt("main_figures_v1.mosaic", MOSAIC), ["main_figures_v1", ".mosaic"]);
  assert.deepEqual(splitExt("fig.figasm", MOSAIC), ["fig", ".figasm"]);
  assert.deepEqual(splitExt("fig.pdf", MOSAIC), ["fig.pdf", ""]);
});
