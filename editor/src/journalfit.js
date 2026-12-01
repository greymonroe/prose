// How much work the manuscript would be for each of several journals, before choosing one
// (Review ▸ Compare Journals): the same checks Check for Submission runs, against each journal's
// limits, sections and figure sizes, summed up so the journals can be put side by side.

import { countParts, limitsFor, overLimits } from "./wordcount.js";
import { planSections, structureLimits } from "./structure.js";
import { schema } from "./schema.js";

const N = schema.nodes;

// The figures' shown widths and depths in mm: [{id, width, height}]
export function figureSizes(doc) {
  const out = [];
  doc.descendants((n) => {
    if (n.type === N.figure) {
      const a = n.attrs;
      out.push({ id: a.id, width: (a.width || 0) - (a.cropLeft || 0) - (a.cropRight || 0), height: (a.height || 0) - (a.cropTop || 0) - (a.cropBottom || 0) });
    }
    return n.type !== N.figure;
  });
  return out;
}

// One journal against the document. j: its public data (info.journals[key]); own: the document's
// own limits (settings.limits), which follow it to any journal; references: the document's.
// {key, name, over: [{label, count, limit, from}], missing: [names], renamed: n, reordered: bool,
//  unused: [names], wide: n, deep: n, citations: "numeric" | "author-date", paper, latex, work: n}
export function fitFor(j, doc, meta, own = {}, how = {}) {
  const data = j.word_limits || null;
  const counts = countParts(doc, meta, (data && data.count) || {}, how);
  const limits = limitsFor(data, own || {}, structureLimits(j.structure));
  const over = overLimits(counts, limits).filter((o) => o.part !== "legend")
    .map((o) => ({ label: o.label, count: o.count, limit: o.limit, from: o.from }));
  const longLegends = limits.legend_words ? counts.legends.filter((l) => l.words > limits.legend_words.value).length : 0;
  const plan = j.thesis ? { renames: [], order: null, missing: [], unused: [], headless: [] } : planSections(doc, j.structure);
  const widths = Object.values(j.figure_widths_mm || {});
  const widest = j.figure_max_width_mm || (widths.length ? Math.max(...widths) : null);   // (bioRxiv: 180 mm, more than its presets)
  const figs = figureSizes(doc);
  const wide = widest ? figs.filter((f) => f.width > widest + 0.5).length : 0;
  const deep = j.figure_depth_mm ? figs.filter((f) => f.height > j.figure_depth_mm + 0.5).length : 0;
  const required = plan.missing.map((m) => m.name);
  // (what there is to do: each limit passed, each required section to write, each figure to make again;
  // renaming and reordering sections is one Apply, so it counts once)
  const work = over.length + (longLegends ? 1 : 0) + required.length + wide + deep + (plan.renames.length || plan.order ? 1 : 0);
  return { key: j.key, name: j.name, over, longLegends, missing: required, renamed: plan.renames.length, reordered: !!plan.order,
    unused: plan.unused, wide, deep, citations: j.citation_format || "numeric", paper: j.paper, latex: !!j.latex, counts, work,
    unconfirmed: over.some((o) => o.from === "unconfirmed") };
}

// Several journals, the least work first (the document's own journal stays first among equals)
// (how: how citations count, as Review ▸ Word Count says: wordcount.js countParts)
export function compareJournals(journals, doc, meta, own, current, how = {}) {
  return journals.map((j) => fitFor(j, doc, meta, own, how))
    .sort((a, b) => a.work - b.work || (b.key === current) - (a.key === current) || a.name.localeCompare(b.name));
}
