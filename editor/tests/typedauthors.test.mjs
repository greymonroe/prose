// The authors typed under the title, where the journal prints them from Document Info too: left out
// of the pages and exports (docToPandoc's typedAuthorsOut), so they don't print twice; kept in the
// document, and printed where the journal prints the typed ones.
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { docToPandoc } from "../src/pandoc.js";

const N = schema.nodes, M = schema.marks;
const t = (s, marks) => schema.text(s, marks);
const doc = () => N.doc.create(null, [
  N.title.create(null, t("Roots in shade")),
  N.paragraph.create(null, [t("Alex Kim"), t("1", [M.superscript.create()]), t(", Sam Rivera"), t("1,2", [M.superscript.create()])]),
  N.paragraph.create(null, [t("1", [M.superscript.create()]), t("Department of Examples, Sample University")]),
  N.paragraph.create(null, [t("2", [M.superscript.create()]), t("Institute of Samples, Example College")]),
  N.heading.create({ level: 1 }, t("Introduction")),
  N.paragraph.create(null, t("Roots grew.")),
]);
const text = (blocks) => JSON.stringify(blocks);

test("typed author lines are left out when the journal prints Document Info's authors", () => {
  const meta = { authors: [{ given: "Alex", family: "Kim" }] };
  const kept = docToPandoc(doc(), meta, {}).blocks;
  assert.match(text(kept), /Rivera/, "kept without the option (saving, a journal that prints the typed lines)");
  // (kept, in a Div.prose-authors: no word in them broken with a hyphen, prose.lua)
  assert.equal(kept[0].t, "Div");
  assert.deepEqual(kept[0].c[0][1], ["prose-authors"]);
  assert.equal(kept[0].c[1].length, 3, "the names and both addresses");
  assert.match(text(kept[0]), /Rivera/);
  assert.doesNotMatch(text(kept.slice(1)), /Rivera|Department|Institute/);
  const out = docToPandoc(doc(), meta, { typedAuthorsOut: true }).blocks;
  assert.doesNotMatch(text(out), /Rivera|Department|Institute/);   // (each word its own Str)
  assert.match(text(out), /Introduction/);
  assert.match(text(out), /grew/, "the rest of the text stays");
});

test("names at the top of a document without a title are kept", () => {
  const untitled = N.doc.create(null, [
    N.paragraph.create(null, [t("Alex Kim"), t("1", [M.superscript.create()]), t(", Sam Rivera"), t("1", [M.superscript.create()])]),
    N.paragraph.create(null, t("Roots grew.")),
  ]);
  const out = docToPandoc(untitled, { authors: [{ given: "Alex", family: "Kim" }] }, { typedAuthorsOut: true }).blocks;
  assert.match(text(out), /Rivera/);
});

test("in the editor, the left-out lines are greyed with a note under them; none while they print", async () => {
  const { EditorState } = await import("prosemirror-state");
  const { typedAuthorsPlugin, typedAuthorsKey, typedAuthorsNote } = await import("../src/typedauthors.js");
  let journal = "Nature";
  const s = EditorState.create({ schema, doc: doc(), plugins: [typedAuthorsPlugin(() => journal)] });
  const decos = typedAuthorsKey.get(s).props.decorations(s).find();
  assert.equal(decos.length, 3, "the names and both addresses");
  assert.ok(decos.every((d) => /prose-unused/.test(d.type.attrs.class)));
  assert.equal(decos[2].type.attrs["data-note"], typedAuthorsNote("Nature"), "the note under the last line");
  assert.match(typedAuthorsNote("Nature"), /^Not printed: Nature prints the authors from Document Info/);
  assert.equal(decos.filter((d) => d.type.attrs["data-note"]).length, 1);
  journal = null;   // (a journal that prints the typed lines, or no authors in Document Info)
  assert.equal(typedAuthorsKey.get(s).props.decorations(s), null);
});
