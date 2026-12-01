// Sections moved, promoted and deleted as the Navigation pane does it (a heading with everything
// under it, to the next heading of its level or above)
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import * as cmd from "../src/commands.js";

const N = schema.nodes;
const h = (level, text) => N.heading.create({ level }, schema.text(text));
const p = (text) => N.paragraph.create(null, schema.text(text));
const start = () => EditorState.create({ schema, doc: N.doc.create(null, [
  N.title.create(null, schema.text("T")), h(1, "Intro"), p("a"), h(2, "Sub"), p("b"), h(2, "Sub2"), p("b2"),
  h(1, "Methods"), p("c"), h(1, "Results"), p("d")]) });
const apply = (state, c) => { let s = state; const ok = c(s, (tr) => { s = s.apply(tr); }); return [s, ok]; };
const outline = (state) => { const out = []; state.doc.forEach((n) => out.push(n.type === N.heading ? `${n.attrs.level}:${n.textContent}` : n.textContent)); return out; };
const at = (state, text) => { let f = null; state.doc.forEach((n, pos) => { if (f === null && n.type === N.heading && n.textContent === text) f = pos; }); return f; };

test("a heading's section runs to the next heading of its level or above", () => {
  const s = start();
  const r = cmd.sectionRange(s.doc, at(s, "Intro"));
  assert.equal(s.doc.textBetween(r.from, r.to, "|"), "Intro|a|Sub|b|Sub2|b2");
  const sub = cmd.sectionRange(s.doc, at(s, "Sub"));
  assert.equal(s.doc.textBetween(sub.from, sub.to, "|"), "Sub|b");
  const last = cmd.sectionRange(s.doc, at(s, "Results"));
  assert.equal(last.to, s.doc.content.size);
});

test("dragging a section before another heading moves all of it, in one change", () => {
  const s0 = start();
  const r = cmd.sectionRange(s0.doc, at(s0, "Methods"));
  const [s] = apply(s0, cmd.moveBlocks(r.from, r.to, at(s0, "Intro")));
  assert.deepEqual(outline(s), ["T", "1:Methods", "c", "1:Intro", "a", "2:Sub", "b", "2:Sub2", "b2", "1:Results", "d"]);
  // dropped onto itself (or where it already is): nothing
  const [, ok] = apply(s0, cmd.moveBlocks(r.from, r.to, r.to));
  assert.equal(ok, false);
  // to the end
  const intro = cmd.sectionRange(s0.doc, at(s0, "Intro"));
  const [s2] = apply(s0, cmd.moveBlocks(intro.from, intro.to, s0.doc.content.size));
  assert.deepEqual(outline(s2), ["T", "1:Methods", "c", "1:Results", "d", "1:Intro", "a", "2:Sub", "b", "2:Sub2", "b2"]);
});

test("Move Up and Move Down swap a section with its neighbour at its level, within its parent", () => {
  const s0 = start();
  let [s] = apply(s0, cmd.moveSection(at(s0, "Results"), -1));
  assert.deepEqual(outline(s).filter((x) => x.includes(":")), ["1:Intro", "2:Sub", "2:Sub2", "1:Results", "1:Methods"]);
  [s] = apply(s0, cmd.moveSection(at(s0, "Sub2"), -1));
  assert.deepEqual(outline(s), ["T", "1:Intro", "a", "2:Sub2", "b2", "2:Sub", "b", "1:Methods", "c", "1:Results", "d"]);
  // the first subsection can't go above its parent's heading, nor the last below the next section
  assert.equal(apply(s0, cmd.moveSection(at(s0, "Sub"), -1))[1], false);
  assert.equal(apply(s0, cmd.moveSection(at(s0, "Sub2"), 1))[1], false);
  [s] = apply(s0, cmd.moveSection(at(s0, "Intro"), 1));
  assert.deepEqual(outline(s).filter((x) => x.includes(":")), ["1:Methods", "1:Intro", "2:Sub", "2:Sub2", "1:Results"]);
});

test("Promote and Demote take the headings under it along; not past Heading 1 or 3", () => {
  const s0 = start();
  let [s, ok] = apply(s0, cmd.shiftSection(at(s0, "Intro"), 1));
  assert.ok(ok);
  assert.deepEqual(outline(s).filter((x) => x.includes(":")), ["2:Intro", "3:Sub", "3:Sub2", "1:Methods", "1:Results"]);
  [s, ok] = apply(s, cmd.shiftSection(at(s, "Intro"), 1));
  assert.equal(ok, false);
  assert.equal(apply(s0, cmd.shiftSection(at(s0, "Intro"), -1))[1], false);
});

test("Delete Heading and Content removes the section; the document keeps a paragraph", () => {
  const s0 = start();
  const [s] = apply(s0, cmd.deleteSection(at(s0, "Intro")));
  assert.deepEqual(outline(s), ["T", "1:Methods", "c", "1:Results", "d"]);
  const only = EditorState.create({ schema, doc: N.doc.create(null, [h(1, "Only"), p("x")]) });
  const [s2] = apply(only, cmd.deleteSection(0));
  assert.deepEqual(outline(s2), [""]);
});
