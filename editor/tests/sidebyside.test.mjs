// Side by Side: a comparison's tracked changes as the differences between two versions: what's
// removed, added, changed (a rewritten paragraph beside its other version) and moved
import { test } from "node:test";
import assert from "node:assert/strict";
import { schema } from "../src/schema.js";
import { compareDocs } from "../src/compare.js";
import { differences, wordRanges, countLabel, stepFrom } from "../src/sidebyside.js";

const N = schema.nodes;
const t = (s) => schema.text(s);
const p = (s) => N.paragraph.create(null, t(s));
const h = (level, s) => N.heading.create({ level }, t(s));
const li = (s) => N.list_item.create(null, [p(s)]);
const fig = (asset, cap) => N.figure.create({ id: "fig-1", asset, width: 80, height: 40 }, N.figcaption.create(null, t(cap)));
const doc = (...blocks) => N.doc.create(null, [N.title.create(null, t("A title")), ...blocks]);
const diff = (a, b) => { const d = compareDocs(a, b, { author: "Ann" }).doc; return { d, ...differences(d) }; };
const textAt = (d, pos) => d.nodeAt(pos).textContent;
const cut = (d, [from, to]) => d.textBetween(from, to);

const LONG = "Trees were sampled in June at two sites along the northern edge of the orchard.";
const OTHER = "Leaf area was measured with a flatbed scanner and the images were processed in batches.";
const THIRD = "Statistical analyses were carried out with mixed models fitted by restricted maximum likelihood.";

test("the same document twice: nothing differs", () => {
  const a = doc(p(LONG), p(OTHER));
  const r = diff(a, a);
  assert.deepEqual([r.blocks.length, r.changed.length, r.pairs.length, r.moves.length, r.stops.length], [0, 0, 0, 0, 0]);
});

test("a word changed: one paragraph changed, one difference that is both a removal and an addition", () => {
  const r = diff(doc(p(LONG), p(OTHER)), doc(p(LONG.replace("June", "July")), p(OTHER)));
  assert.equal(r.changed.length, 1);
  assert.equal(r.blocks.length, 0);
  assert.equal(r.stops.length, 1);
  assert.equal(r.stops[0].kind, "changed");
  assert.equal(cut(r.d, [r.stops[0].from, r.stops[0].to]), "JuneJuly");
});

test("words only removed or only added are their own kinds, and each run of changes is one difference", () => {
  const r = diff(doc(p("Alpha beta gamma delta epsilon zeta eta theta.")), doc(p("Alpha gamma delta epsilon new zeta eta theta.")));
  assert.deepEqual(r.stops.map((s) => s.kind), ["removed", "added"]);
  assert.equal(r.changed.length, 1);
});

test("a paragraph added and one removed, apart: whole blocks, not paired, each a difference", () => {
  const a = doc(p(LONG), p("This short one goes."), p(OTHER), p(THIRD));
  const b = doc(p(LONG), p(OTHER), p("A brand new closing paragraph."), p(THIRD));
  const r = diff(a, b);
  assert.deepEqual(r.blocks.map((x) => [x.kind, textAt(r.d, x.pos)]), [["deletion", "This short one goes."], ["insertion", "A brand new closing paragraph."]]);
  assert.equal(r.pairs.length, 0);
  assert.equal(r.moves.length, 0);
  assert.deepEqual(r.stops.map((s) => s.kind), ["removed", "added"]);
  assert.ok(r.stops[0].new === null && r.stops[1].old === null);
});

test("a paragraph rewritten: the old one and the new one are shown beside each other, as one difference", () => {
  const a = doc(p(LONG), p("Entirely different words here before."), p(OTHER));
  const b = doc(p(LONG), p("Nothing alike follows afterwards now."), p(OTHER));
  const r = diff(a, b);
  assert.equal(r.blocks.length, 2);
  assert.equal(r.pairs.length, 1);
  assert.equal(textAt(r.d, r.pairs[0].old), "Entirely different words here before.");
  assert.equal(textAt(r.d, r.pairs[0].new), "Nothing alike follows afterwards now.");
  assert.ok(r.blocks.every((x) => x.paired));
  assert.deepEqual(r.stops.map((s) => s.kind), ["changed"]);
});

test("several rewritten in a row pair in order, and what's left over keeps its own row", () => {
  const a = doc(p(LONG), p("One old."), p("Two old."), p("Three old."), p(OTHER));
  const b = doc(p(LONG), p("First fresh text."), p("Second fresh text."), p(OTHER));
  const r = diff(a, b);
  const dels = r.blocks.filter((x) => x.kind === "deletion"), inss = r.blocks.filter((x) => x.kind === "insertion");
  assert.equal(dels.length, 3);
  assert.equal(inss.length, 2);
  assert.equal(r.pairs.length, 2);
  // Rows stay level only when the paired ones are next to each other, in the same order on both sides
  const order = (list) => list.filter((x) => x.paired).map((x) => x.pos);
  const paired = r.pairs.map((x) => x.old);
  assert.deepEqual(order(dels), [...paired].sort((x, y) => x - y));
  assert.deepEqual(r.pairs.map((x) => x.new), order(inss));
  assert.equal(r.stops.length, 3);
});

test("a figure is not paired with a paragraph", () => {
  const a = doc(p(LONG), fig("aaa.png", "The layout of the orchard."), p(OTHER));
  const b = doc(p(LONG), p("Something quite unrelated written instead."), p(OTHER));
  const r = diff(a, b);
  assert.equal(r.blocks.length, 2);
  assert.equal(r.pairs.length, 0);
});

test("a paragraph moved: shown as moved, one difference, with its old and new places", () => {
  const a = doc(h(1, "Methods"), p(LONG), p(OTHER), p(THIRD), p("The end of it."));
  const b = doc(h(1, "Methods"), p(OTHER), p(THIRD), p(LONG), p("The end of it."));
  const r = diff(a, b);
  assert.equal(r.moves.length, 1);
  assert.ok(r.moves[0].exact);
  assert.equal(textAt(r.d, r.moves[0].old), LONG);
  assert.equal(textAt(r.d, r.moves[0].new), LONG);
  assert.ok(r.moves[0].new > r.moves[0].old);
  assert.deepEqual(r.stops.map((s) => s.kind), ["moved"]);
  assert.equal(r.pairs.length, 0);
  assert.equal(r.words.old.length + r.words.new.length, 0);
});

test("a paragraph moved and edited: still moved, its changed words lit on each side", () => {
  const a = doc(p(LONG), p(OTHER), p(THIRD), p("The end of it."));
  const b = doc(p(OTHER), p(THIRD), p(LONG.replace("June", "July")), p("The end of it."));
  const r = diff(a, b);
  assert.equal(r.moves.length, 1);
  assert.equal(r.moves[0].exact, false);
  assert.deepEqual(r.words.old.map((x) => cut(r.d, x)), ["June"]);
  assert.deepEqual(r.words.new.map((x) => cut(r.d, x)), ["July"]);
});

test("a short line that turns up elsewhere is not called moved", () => {
  const a = doc(p("See below."), p(LONG), p(OTHER));
  const b = doc(p(LONG), p(OTHER), p("See below."));
  const r = diff(a, b);
  assert.equal(r.moves.length, 0);
});

test("a figure moved is moved; a list item added is a whole block inside its list", () => {
  const a = doc(fig("aaa.png", "The layout."), p(LONG), p(OTHER), N.bullet_list.create(null, [li("First point"), li("Second point")]));
  const b = doc(p(LONG), p(OTHER), fig("aaa.png", "The layout."), N.bullet_list.create(null, [li("First point"), li("A new point"), li("Second point")]));
  const r = diff(a, b);
  assert.equal(r.moves.length, 1);
  assert.equal(r.d.nodeAt(r.moves[0].new).type.name, "figure");
  const item = r.blocks.find((x) => x.node.type.name === "list_item");
  assert.ok(item && item.kind === "insertion" && !item.moved && !item.paired);
  assert.deepEqual(r.stops.map((s) => s.kind).sort(), ["added", "moved"]);
});

test("a figure moved with its legend edited is still moved (the same picture), the legend's changed words lit", () => {
  const a = doc(fig("aaa.png", "Allele frequencies in each tree."), p(LONG), p(OTHER));
  const b = doc(p(LONG), p(OTHER), fig("aaa.png", "Allele frequencies in each tree, by site."));
  const r = diff(a, b);
  assert.equal(r.moves.length, 1);
  assert.equal(r.moves[0].exact, false);
  assert.deepEqual(r.words.old, []);
  assert.deepEqual(r.words.new.map((x) => cut(r.d, x)), [", by site"]);
  // (another picture in its place is not a move)
  const c = doc(p(LONG), p(OTHER), fig("bbb.png", "Allele frequencies in each tree."));
  assert.equal(diff(a, c).moves.length, 0);
});

test("a rewritten paragraph that shares words has just those that differ lit", () => {
  const a = N.paragraph.create(null, t("The quick brown fox jumps."));
  const b = N.paragraph.create(null, t("The slow brown fox sleeps."));
  const d = N.doc.create(null, [a, b]);
  const got = wordRanges(a, 0, b, a.nodeSize);
  assert.deepEqual(got.old.map((x) => cut(d, x)), ["quick", "jumps"]);
  assert.deepEqual(got.new.map((x) => cut(d, x)), ["slow", "sleeps"]);
  assert.equal(wordRanges(N.paragraph.create(null, t("Alpha.")), 0, N.paragraph.create(null, t("Beta?")), 8), null);
});

test("the stops are in reading order, and the count reads as it should", () => {
  const a = doc(p(LONG), p("Goes away entirely."), p(OTHER), p(THIRD));
  const b = doc(p(LONG.replace("June", "July")), p(OTHER), p(THIRD.replace("mixed", "linear")), p("Appears at the end."));
  const r = diff(a, b);
  assert.deepEqual(r.stops.map((s) => s.kind), ["changed", "removed", "changed", "added"]);
  assert.ok(r.stops.every((s, i) => i === 0 || s.at > r.stops[i - 1].at));
  assert.equal(countLabel(null, 4), "4 differences");
  assert.equal(countLabel(0, 4), "1 of 4 differences");
  assert.equal(countLabel(null, 1), "1 difference");
  assert.equal(countLabel(null, 0), "No differences");
});

test("Next and Previous go round, and start from what's showing", () => {
  assert.equal(stepFrom(null, 1, 5, 2), 2);
  assert.equal(stepFrom(null, -1, 5, 2), 1);
  assert.equal(stepFrom(null, -1, 5, 0), 4);
  assert.equal(stepFrom(4, 1, 5), 0);
  assert.equal(stepFrom(0, -1, 5), 4);
  assert.equal(stepFrom(null, 1, 0), null);
});
