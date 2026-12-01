// Keep Here (a figure's or table's pin): saved with the document and read back; the pages are told
// each figure's place, to ask where it landed
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";

const N = schema.nodes;
const p = (text) => N.paragraph.create(null, schema.text(text));
const fig = (id, pin) => N.figure.create({ id, asset: "x.pdf", width: 80, height: 60, pin }, [N.figcaption.create(null, schema.text("Legend."))]);
const cell = (t) => N.table_cell.create(null, [p(t)]);
const table = (id, pin) => N.table_figure.create({ id, pin }, [N.table_caption.create(null, schema.text("Caption.")),
  N.table.create(null, [N.table_row.create(null, [cell("a"), cell("b")])])]);
const DOC = () => N.doc.create(null, [N.title.create(null, schema.text("T")), p("one"), fig("fig-kept", true), fig("fig-free", false), table("tbl-kept", true), table("tbl-free", false)]);
const find = (blocks, t, id) => blocks.find((b) => b.t === t && b.c[0][0] === id);
const kv = (attr) => Object.fromEntries(attr[2]);

test("Keep Here is saved and read back, for figures and tables", () => {
  const pd = docToPandoc(DOC(), {});
  const image = (id) => find(pd.blocks, "Figure", id).c[2][0].c[0];
  assert.equal(kv(image("fig-kept").c[0]).pin, "true");
  assert.equal(kv(image("fig-free").c[0]).pin, undefined);
  assert.equal(kv(find(pd.blocks, "Div", "tbl-kept").c[0]).pin, "true");
  assert.equal(kv(find(pd.blocks, "Div", "tbl-free").c[0]).pin, undefined);
  assert.equal(kv(image("fig-free").c[0])["float-pos"], undefined);   // (only for the pages)
  const back = pandocToDoc(pd).doc || pandocToDoc(pd);
  const pins = {};
  back.descendants((n) => { if (n.type === N.figure || n.type === N.table_figure) pins[n.attrs.id] = n.attrs.pin; return true; });
  assert.deepEqual(pins, { "fig-kept": true, "fig-free": false, "tbl-kept": true, "tbl-free": false });
});

test("for the pages, each figure carries its place in the document", () => {
  const doc = DOC();
  const out = docToPandoc(doc, {}, { markers: true });
  const pd = out.pandoc || out;   // (with markers it comes with the blocks' text beside it)
  const figs = pd.blocks.filter((b) => b.t === "Figure");
  const places = figs.map((f) => Number(kv(f.c[2][0].c[0].c[0])["float-pos"]));
  assert.deepEqual(places.map((pos) => doc.nodeAt(pos).attrs.id), ["fig-kept", "fig-free"]);
});
