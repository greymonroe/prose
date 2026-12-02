// mosaic documents as figures (prose/mosaicdocs.py). A .mff placed (Insert ▸ Picture, a drop, a paste
// from Finder) is drawn by mosaic's command line in the background, then its pages are chosen as for a
// PDF of several pages; each figure follows the .mff as mosaic saves it (app.js checkFigures).

import { call } from "./rpc.js";
import { message, esc } from "./dialogs.js";
import { baseName } from "./paths.js";
import { computeNumbers, xrefLabel } from "./numbering.js";

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

// What add_figure gave, once a mosaic document's drawing is done (in the background, how far it has got
// in the status bar): the figure's info, or null (cancelled, or it failed: said)
export async function drawnFigure(app, info) {
  if (!info || !info.job) return info;
  for (;;) {
    let st;
    try { st = await call("export_status", info.job); } catch (e) { st = { done: true, error: e.message }; }
    if (st.done) {
      app.setStatus("flash", "");
      if (st.error) { await message("Couldn't place the figure", st.error); return null; }
      return st.cancelled ? null : st.result;
    }
    app.setStatus("flash", `Drawing ${info.mosaic || "the mosaic document"} with mosaic… ${Math.round((st.fraction || 0) * 100)}%`);
    await wait(150);
  }
}

// A mosaic document just placed whose AutoSave is off: said once a session, as its R plots' changes
// reach prose only when it's saved in mosaic
export async function autosaveHint(app, info) {
  if (!info || !info.sourceSig || info.autosave !== false) return;
  app.autosaveTold ||= new Set();
  if (app.autosaveTold.has(info.original)) return;
  app.autosaveTold.add(info.original);
  await message("mosaic’s AutoSave is off", `mosaic’s AutoSave is off for this figure: R plot updates reach prose when you save it in mosaic.`
    + ` (${esc(baseName(info.original))}: File ▸ AutoSave in mosaic turns it on.)`);
}

// The flash for figures updated from their mosaic documents (Workspace.check_links' updates with
// "mosaic"): "Fig. 2 updated from main_figures.mff"
export function updatedText(doc, ups) {
  const nums = computeNumbers(doc);
  const names = ups.map((u) => xrefLabel(u.id, nums, "label"));
  const files = [...new Set(ups.map((u) => u.mosaic))];
  const what = names.length <= 3 ? names.join(", ") : plural(names.length, "figure");
  return `${what} updated from ${files.join(", ")} (⌘Z puts ${names.length === 1 ? "it" : "them"} back)`;
}
