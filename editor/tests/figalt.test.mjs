// Alt text from mosaic: an empty alt text takes the description; a re-export's new one follows it;
// alt text written by hand stays; each figure asked about once per version of its picture.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { altRequests, withAlts } from "../src/figalt.js";
import { docToPandoc, pandocToDoc } from "../src/pandoc.js";

const N = schema.nodes;
const fig = (id, attrs = {}) => N.figure.create({ id, asset: `${id}.pdf`, original: "/figs/main_figures_v1.pdf", page: 1, ...attrs }, N.figcaption.create(null, schema.text("Caption.")));
const doc = (...figs) => N.doc.create(null, [N.title.create(null, schema.text("Alt")), ...figs]);
const alts = (d) => { const out = {}; d.descendants((n) => { if (n.type === N.figure) out[n.attrs.id] = n.attrs.alt; return true; }); return out; };

test("an empty alt text takes mosaic's description; a new description follows; one written by hand stays", () => {
  let state = EditorState.create({ schema, doc: doc(fig("fig-a"), fig("fig-b", { page: 2, alt: "My own words." }), N.figure.create({ id: "fig-c", asset: "c.png" }, N.figcaption.create())) });
  const asks = altRequests(state.doc);
  assert.deepEqual(asks.map((a) => [a.id, a.page]), [["fig-a", 1], ["fig-b", 2]], "only figures from a file");
  state = state.apply(withAlts(state, [{ id: "fig-a", alt: "Panel a: roots." }, { id: "fig-b", alt: "Panel b." }]));
  assert.deepEqual(alts(state.doc), { "fig-a": "Panel a: roots.", "fig-b": "My own words.", "fig-c": "" });
  state = state.apply(withAlts(state, [{ id: "fig-a", alt: "Panel a: roots, longer." }]));
  assert.equal(alts(state.doc)["fig-a"], "Panel a: roots, longer.", "a re-export's new description");
  assert.equal(withAlts(state, [{ id: "fig-a", alt: "Panel a: roots, longer." }]), null, "nothing new: no change");
  const asked = new Set(asks.map((a) => a.key));
  assert.equal(altRequests(state.doc, asked).length, 0, "asked once per version of the picture");
  // (edited by hand afterwards: kept)
  const pos = (() => { let p = null; state.doc.descendants((n, at) => { if (n.attrs && n.attrs.id === "fig-a") p = at; return p === null; }); return p; })();
  state = state.apply(state.tr.setNodeMarkup(pos, null, { ...state.doc.nodeAt(pos).attrs, alt: "Edited." }));
  assert.equal(withAlts(state, [{ id: "fig-a", alt: "Another." }]), null);
  // (kept through saving: pandoc's JSON)
  const back = pandocToDoc(docToPandoc(state.doc, {})).doc;
  let a = null;
  back.descendants((n) => { if (n.attrs && n.attrs.id === "fig-a") a = n.attrs; return !a; });
  assert.equal(a.alt, "Edited.");
  assert.equal(a.altAuto, "Panel a: roots, longer.");
});
