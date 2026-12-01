// Fonts on the page: the one named, then free look-alikes for a computer without it (Liberation,
// Tinos, Carlito… take the same room: prose/fonts.py's FALLBACKS, which Python gives at start), then
// the kind of font. The document keeps the name, which a co-author's Word has. (Browser-free: the
// tests import it.)

let FALLBACKS = {};
export const setFallbacks = (table) => { FALLBACKS = table || {}; };

const SANS = new Set(["Arial", "Helvetica", "Helvetica Neue", "Calibri", "Verdana", "Tahoma", "Trebuchet MS", "Gill Sans", "Segoe UI"]);
const MONO = new Set(["Courier New", "Courier", "Consolas", "Menlo"]);

// A CSS font-family list for a font: `"Arial", "Helvetica", "Liberation Sans", …, sans-serif`
export function fontStack(name, withKind = true) {
  if (!name) return "";
  const names = [...new Set([name, ...(FALLBACKS[name] || [])])].map((f) => `"${String(f).replace(/["\\]/g, "")}"`);
  if (withKind) names.push(MONO.has(name) ? "monospace" : SANS.has(name) ? "sans-serif" : "serif");
  return names.join(", ");
}
