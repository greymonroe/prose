// A manuscript's cover letter: its opening's fields (title, article type, journal) that follow the
// manuscript, the journal's points as highlighted paragraphs to rewrite (its questions as they are),
// and the reviewers where the journal takes them in the letter.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EditorState } from "prosemirror-state";
import { schema } from "../src/schema.js";
import { letterDoc, fieldValues, reviewerBlocks, withReviewers, placeholdersLeft, reviewersInLetter, MANUSCRIPT } from "../src/letter.js";
import { updateValues } from "../src/datalinks.js";

const N = schema.nodes;
const nature = { name: "Nature", cover_letter: { type: "Article", reviewers: "letter", points: ["why the work matters", "related manuscripts"] } };
const newphyt = { name: "New Phytologist", cover_letter: { type: "Full Paper", reviewers: null, points: ["How does it advance plant science? (50 words at most)"] } };
const plos = { name: "PLOS Genetics", cover_letter: { type: "Research Article", reviewers: "form", points: [] } };
const REV = { suggested: [{ name: "Ann Smith", institution: "UC Riverside", email: "ann@example.edu", expertise: "shoot elongation" }, { name: "" }], excluded: [{ name: "Bo Lee", reason: "a competing group" }] };

test("the letter to start from: its fields, the journal's points to rewrite, its questions asked", () => {
  const d = letterDoc({ title: "Leaf area", journal: nature, reviewers: REV });
  const texts = [];
  d.forEach((n) => texts.push(n.textContent));
  assert.equal(texts[0], "Dear Editors,");
  assert.equal(texts[1], "Please consider our manuscript, “Leaf area”, for publication as an article in Nature.");
  assert.deepEqual(texts.slice(2, 4), ["[Why the work matters.]", "[Related manuscripts.]"]);
  assert.equal(placeholdersLeft(d), 2);
  assert.ok(texts.includes("Suggested reviewers") && texts.includes("Ann Smith, UC Riverside (ann@example.edu): shoot elongation"));
  assert.ok(texts.includes("Bo Lee: a competing group"));
  const fields = [];
  d.descendants((n) => { if (n.type === N.value) fields.push(`${n.attrs.source}:${n.attrs.name}=${n.attrs.text}`); return true; });
  assert.deepEqual(fields, [`${MANUSCRIPT}:title=Leaf area`, `${MANUSCRIPT}:type=an article`, `${MANUSCRIPT}:journal=Nature`]);
  const q = letterDoc({ title: "Leaf area", journal: newphyt });
  assert.match(q.child(2).textContent, /^How does it advance plant science\? \(50 words at most\) \[Your answer\.\]$/);
  assert.ok(q.child(2).firstChild.marks.some((m) => m.type.name === "strong") && !q.child(2).child(1).marks.length, "the question in bold, the limit not");
});

test("the manuscript moves to another journal: the fields follow; reviewers where the journal takes them", () => {
  const d = letterDoc({ title: "Leaf area", journal: nature });
  const state = EditorState.create({ schema, doc: d });
  const res = updateValues(state, { [MANUSCRIPT]: { values: fieldValues({ title: "Leaf area in sunflower", journal: plos }) } }, { track: false });
  assert.equal(state.apply(res.tr).doc.child(1).textContent, "Please consider our manuscript, “Leaf area in sunflower”, for publication as a research article in PLOS Genetics.");
  assert.deepEqual(reviewersInLetter("form"), { suggested: false, excluded: false });
  assert.deepEqual(reviewersInLetter("excluded"), { suggested: false, excluded: true });
  assert.equal(reviewerBlocks(REV, "form").length, 0, "PLOS takes them in its form");
  assert.equal(reviewerBlocks(REV, "form", true).length, 4, "unless asked");
  assert.deepEqual(reviewerBlocks(REV, "excluded").map((n) => n.textContent), ["Reviewers to exclude", "Bo Lee: a competing group"]);
  // Put in, then put in again in place
  let st = EditorState.create({ schema, doc: d });
  st = st.apply(withReviewers(st, REV, "letter"));
  const n1 = st.doc.childCount;
  assert.equal(st.doc.lastChild.textContent, "Thank you for considering our work.", "before the last paragraph");
  st = st.apply(withReviewers(st, { suggested: [{ name: "Cy Jones" }], excluded: [] }, "letter"));
  assert.equal(st.doc.childCount, n1 - 2, "the section replaced, not added again");
  let names = [];
  st.doc.forEach((n) => names.push(n.textContent));
  assert.ok(names.includes("Cy Jones") && !names.includes("Bo Lee: a competing group"));
});
