// Find a Journal (journalsearch.js): each result's row says where the journal is and how far it's
// been checked (Verified / Community), and its ISSNs; journals taken from an answer replace the
// editor's list in place.
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/t/ui/index.html", search: "" };   // (rpc.js reads them as it loads)
const { badgeHtml, resultRow, tookJournals, BADGES } = await import("../src/journalsearch.js");

test("badges: Verified green, Community grey, none for an unknown level", () => {
  assert.match(badgeHtml("verified"), /journal-badge-verified[^>]*>Verified</);
  assert.match(badgeHtml("verified"), /#2e7d32/);
  assert.match(badgeHtml("community"), /journal-badge-community[^>]*>Community</);
  assert.match(badgeHtml("community"), /title="Shared by someone/);
  assert.equal(badgeHtml("whatever"), "");
  assert.deepEqual(Object.keys(BADGES), ["verified", "community", "unverified"]);
});

test("a result's row: name, badge, publisher, ISSNs, where it is", () => {
  const row = resultRow({ id: "tree_genetics_genomes", name: "Tree Genetics & Genomes", verified: "community", publisher: "Springer",
    issn: ["1614-2942", "1614-2950"], where: "library", needs: [] });
  assert.match(row, /value="tree_genetics_genomes"/);
  assert.match(row, /<b>Tree Genetics &amp; Genomes<\/b>/);
  assert.match(row, /Springer · ISSN 1614-2942, 1614-2950 · from the library/);
  assert.match(row, /Community/);
  const here = resultRow({ id: "nature", name: "Nature", verified: "verified", publisher: "Springer Nature", issn: [], where: "built_in" });
  assert.match(here, /Springer Nature · on this computer/);
  assert.doesNotMatch(here, /ISSN/);
  const needs = resultRow({ id: "x", name: "X", verified: "community", where: "library", needs: ["x.cls"], issn: [] });
  assert.match(needs, /LaTeX needs its publisher’s files/);
});

test("journals from an answer replace the editor's list in place", () => {
  const app = { info: { journals: { nature: { name: "Nature" }, gone: {} } } };
  const same = app.info.journals;
  tookJournals(app, { nature: { name: "Nature" }, tree_genetics_genomes: { name: "Tree", library: true } });
  assert.equal(app.info.journals, same);
  assert.deepEqual(Object.keys(app.info.journals), ["nature", "tree_genetics_genomes"]);
  tookJournals(app, null);
  assert.equal(Object.keys(app.info.journals).length, 2);
});
