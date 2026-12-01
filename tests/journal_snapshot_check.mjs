// For tests/journal_snapshot.py: Check for Submission (editor/src/check.js) on the sample paper for
// every journal. stdin: journals.public(); stdout: {key: [[severity, text, fix key]...]}.
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { pandocToDoc } from "../editor/src/pandoc.js";
import { checkDocument } from "../editor/src/check.js";
import { sectionUse, structureLimits } from "../editor/src/structure.js";
import { countParts, limitsFor, overLimits } from "../editor/src/wordcount.js";

let input = "";
for await (const chunk of process.stdin) input += chunk;
const journals = JSON.parse(input);
const sample = fs.readFileSync(path.join("editor", "tests", "fixtures", "sample.md"), "utf8");
const python = path.join(path.dirname(process.execPath), "python");
const pd = JSON.parse(execFileSync(python, ["-c", "import sys, json; from prose import pandoc_io; print(json.dumps(pandoc_io.md_to_json(sys.stdin.read())))"],
  { input: sample, env: { ...process.env, PYTHONPATH: process.cwd() } }).toString());
const out = {};
for (const [key, journal] of Object.entries(journals)) {
  const { doc, meta } = pandocToDoc(JSON.parse(JSON.stringify(pd)));
  const data = journal.word_limits;
  const extra = structureLimits(journal.structure);
  const counts = countParts(doc, meta, (data && data.count) || {}, {});
  const limits = limitsFor(data, {}, extra);
  sectionUse.spec = journal.thesis ? null : journal.structure;
  const issues = checkDocument({ doc, journal, meta, references: [], placeholders: new Set(["Figure caption."]),
    limits: { counts, limits, over: overLimits(counts, limits) } });
  sectionUse.spec = null;
  out[key] = issues.map((i) => [i.severity, i.text, i.fix ? i.fix.key : null]);
}
process.stdout.write(JSON.stringify(out));
