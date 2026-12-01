// Alt text from mosaic: a figure placed from a mosaic export takes the description its page has in
// mosaic (the Page panel's Description, which mosaic writes into the PDF and the SVG) as its alt
// text, for the accessible PDF and Word's picture description. The text taken is kept beside it
// (altAuto), so a re-export with a new description updates it, and alt text you wrote yourself is
// never written over. (Browser-free: the tests import it.)

import { schema } from "./schema.js";

const N = schema.nodes;

// What to ask about: the figures from a file, each once per version of its picture (key)
export function altRequests(doc, asked = new Set()) {
  const out = [];
  doc.descendants((n) => {
    if (n.type !== N.figure || !n.attrs.original) return true;
    const a = n.attrs, file = a.journalCopy || a.original;
    const key = `${file}#${a.page || 1}#${a.asset}`;
    if (!asked.has(key)) out.push({ id: a.id, original: file, page: a.page || 1, key });
    return false;
  });
  return out;
}

// The transaction giving each figure its file's description (found: [{id, alt}]): only where the
// alt text is empty or still the one taken before; null when nothing changes
export function withAlts(state, found) {
  const byId = new Map(found.filter((f) => f && f.alt).map((f) => [f.id, f.alt.trim()]));
  if (!byId.size) return null;
  const tr = state.tr;
  state.doc.descendants((n, pos) => {
    if (n.type !== N.figure) return true;
    const text = byId.get(n.attrs.id);
    const a = n.attrs;
    if (text && text !== a.alt && (!a.alt || a.alt === a.altAuto)) tr.setNodeMarkup(pos, null, { ...a, alt: text, altAuto: text });
    return false;
  });
  return tr.docChanged ? tr : null;
}
