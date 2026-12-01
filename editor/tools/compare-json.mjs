// For tests: {original, revised, wordSide} (pandoc JSON) on stdin -> the comparison: how many
// changes, and each change's kind and text
import { pandocToDoc } from "../src/pandoc.js";
import { compareDocs } from "../src/compare.js";
import { computeNumbers, xrefLabel, citeLabel } from "../src/numbering.js";

let input = "";
for await (const chunk of process.stdin) input += chunk;
const job = JSON.parse(input);
const A = pandocToDoc(job.original).doc, B = pandocToDoc(job.revised).doc;
const nums = computeNumbers(job.wordSide === "revised" ? A : B);
const spell = (n) => (n.type.name === "xref" ? xrefLabel(n.attrs.target, nums) : n.type.name === "citation" ? citeLabel(n.attrs.keys, nums) : null);
const r = compareDocs(A, B, { author: "Co-author", wordSide: job.wordSide || null, spell, refTitles: (job.references || []).map((x) => ({ title: x.title, family: ((x.author || [])[0] || {}).family })) });
const changes = [];
r.doc.descendants((n) => {
  const m = n.marks.find((x) => x.type.name === "insertion" || x.type.name === "deletion");
  if (m) { changes.push({ kind: m.type.name, node: n.type.name, text: n.textContent }); return false; }
  return true;
});
process.stdout.write(JSON.stringify({ changes: r.changes, list: changes }));
