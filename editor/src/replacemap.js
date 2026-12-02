// Replace Figure File (mosaicfigs.js has the dialog): several figures put onto the pages of a new file at
// once, a multi-page PDF or a mosaic document, as when a figure file of every main figure is made again.
// Which figures (the scope): those from the same file as the one clicked, each keeping its page (a page
// of a mosaic document followed by its id); or every figure in the document in order, Figure 1 ← page 1,
// Figure 2 ← page 2…, for figures placed from files of their own (the main figures; the supplement's
// when the one clicked is in it). Each replaced figure takes its new page's own size and crop, as if just
// placed; its id, legend, place and alt text written by hand stay. Pages no figure takes can be placed as
// new figures after the last one replaced. One transaction: one ⌘Z puts it all back. Link to the mosaic
// document (an exported PDF with its .mff beside it) is the same, its file and pages preset.
// (Browser-free: the tests import it.)

import { schema, newId } from "./schema.js";
import { inSupplement } from "./supplement.js";
import { FIGURE_PLACEHOLDER } from "./commands.js";

const N = schema.nodes;

// The figures in the document, in order: {pos, attrs, supp (in the Supplementary Information)}
export function figureList(doc) {
  const out = [];
  doc.descendants((n, pos) => {
    if (n.type === N.figure) { out.push({ pos, attrs: n.attrs, supp: inSupplement(doc, pos) }); return false; }
    return !n.isTextblock;
  });
  return out;
}

// The file a figure is from, for "the same file": its own file, else (a pasted picture) its picture
export const fileKey = (a) => a.original || `asset:${a.asset}`;

// The figures a replacement acts on. scope "same": every figure from the same file as the one at pos;
// "order": every main figure in order, or every supplementary one when the one at pos is in the supplement
// (no figure chosen: the main figures)
export function replaceTargets(doc, pos, scope) {
  const all = figureList(doc);
  const chosen = pos == null ? null : all.find((f) => f.pos === pos) || null;
  if (scope === "same" && chosen) return all.filter((f) => fileKey(f.attrs) === fileKey(chosen.attrs));
  const supp = !!(chosen && chosen.supp);
  return all.filter((f) => f.supp === supp);
}

// Each figure's page of the new file (newFile: {count, pageIds}): rows [{id, pos, page (null: left as
// it is)}], and extra: the pages no figure takes. "same": the page with its page's id (a mosaic document),
// else its own page number; "order": the figure's place in the list
export function replaceMapping(targets, newFile, scope) {
  const count = Number(newFile.count) || 0, ids = newFile.pageIds || [];
  const rows = targets.map((f, i) => {
    let page;
    if (scope === "order") page = i + 1;
    else if (f.attrs.pageId && ids.includes(f.attrs.pageId)) page = ids.indexOf(f.attrs.pageId) + 1;
    else page = Number(f.attrs.page) || 1;
    return { id: f.attrs.id, pos: f.pos, page: page >= 1 && page <= count ? page : null };
  });
  return { rows, extra: extraPages(rows, count) };
}

// The pages of the new file no row takes
export function extraPages(rows, count) {
  const used = new Set(rows.map((r) => r.page).filter(Boolean));
  return Array.from({ length: Number(count) || 0 }, (_, i) => i + 1).filter((p) => !used.has(p));
}

// Everything lines up: each figure has a page, and no page is left over (one click does it)
export const linedUp = (mapping) => mapping.rows.length > 0 && mapping.rows.every((r) => r.page) && !mapping.extra.length;

function figurePos(doc, id) {
  let at = null;
  doc.descendants((n, pos) => {
    if (at !== null) return false;
    if (n.type === N.figure && n.attrs.id === id) { at = pos; return false; }
    return !n.isTextblock;
  });
  return at;
}

// A figure's attributes as if its page of the new file were just placed (info: add_figure's result for
// the file; size: the page's {width, height, crop_top, crop_bottom}): its id, legend, pin and alt text
// written by hand kept; its journal copy and the panels read from the old picture cleared (read again)
export function replacedAttrs(a, info, page, size) {
  const auto = !!a.alt && a.alt === a.altAuto;
  return { ...a, asset: info.asset, page, width: size.width, height: size.height, original: info.original || "", journalCopy: "",
    cropTop: size.crop_top || 0, cropBottom: size.crop_bottom || 0, cropLeft: 0, cropRight: 0, autocrop: true,
    pageId: (info.pageIds || [])[page - 1] || "", sourceSig: info.sourceSig || "", panels: "", ...(auto ? { alt: "", altAuto: "" } : {}) };
}

// The one transaction: each row with a page replaced; extra pages (in page order) placed as new figures
// after the last figure replaced. sizes: Map(page -> size); tr: one to add to (several files' figures
// linked at once). Returns {tr, replaced, placed: [ids]}
export function replaceTr(state, rows, info, sizes, extra = [], tr = state.tr) {
  let replaced = 0, last = null;
  for (const r of rows) {
    if (!r.page || !sizes.get(r.page)) continue;
    const pos = figurePos(tr.doc, r.id);
    if (pos === null) continue;
    tr.setNodeMarkup(pos, null, replacedAttrs(tr.doc.nodeAt(pos).attrs, info, r.page, sizes.get(r.page)));
    replaced++;
    if (last === null || pos > last) last = pos;
  }
  const placed = [];
  if (last !== null) {
    let at = last + tr.doc.nodeAt(last).nodeSize;
    for (const p of extra) {
      const size = sizes.get(p);
      if (!size) continue;
      const id = newId("fig");
      const node = N.figure.create(replacedAttrs({ id }, info, p, size), N.figcaption.create(null, schema.text(FIGURE_PLACEHOLDER)));
      tr.insert(at, node);
      at += node.nodeSize;
      placed.push(id);
    }
  }
  return { tr, replaced, placed };
}

// Figures placed the older way, an exported PDF with its mosaic document beside it (beside: Map(file ->
// its .mff), app.js asks figure_sources), not yet linked: [{pos, attrs, mosaic}]
export function linkableFigures(doc, beside) {
  if (!beside || !beside.size) return [];
  return figureList(doc).filter((f) => /\.pdf$/i.test(f.attrs.original || "") && beside.get(f.attrs.original))
    .map((f) => ({ ...f, mosaic: beside.get(f.attrs.original) }));
}

// For the question before an export: the figures from mosaic (labels: app.js labelStates) whose panel
// labels aren't the journal's (they need its copy and don't show it), as Check for Submission counts them
export function lackingLabels(doc, labels) {
  if (!labels || !labels.figures || !labels.figures.length) return [];
  const byId = new Map(labels.figures.map((f) => [f.id, f]));
  const out = [];
  doc.descendants((n) => {
    if (n.type !== N.figure) return !n.isTextblock;
    const f = byId.get(n.attrs.id);
    if (f && f.needs === true && (n.attrs.journalCopy || "") !== f.copy) out.push(n.attrs.id);
    return false;
  });
  return out;
}
