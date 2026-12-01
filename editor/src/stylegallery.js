// The styles gallery (Home ▸ Styles) drawn the way the document's journal or layout prints each style,
// as Word's gallery shows its styles: the font, the size (scaled to fit a chip, in proportion), bold
// and italic, the heading colour, the numbering and the case, as the typeset pages have them
// (templates/screen.typ: every heading bold, Heading 3 italic unless the template says upright,
// Heading 1 in the template's colour, "1.1.1" numbering with Numbered Headings on; a dissertation's
// chapters "Chapter 1"). Updated when the journal, the document's styles or the numbering change.
// (Browser-free, so the tests can import it.)

import { fontStack } from "./fonts.js";

export const GALLERY_STYLES = ["normal", "title", "h1", "h2", "h3", "quote"];
const PX_PER_PT = 13 / 12;   // (Normal's 12 pt shown at 13 px, as the gallery always drew it)
const MIN_PX = 9, MAX_PX = 19;   // (what fits a chip)

// Each style's look in the gallery: id -> {font (CSS list), px, bold, italic, upper, smallCaps,
// color, colorDark, prefix, prefixLine}. styles: id -> {font, size} (the journal's, with the
// document's own over them: app.styleDefault); look: the template's look (docLook); numbered: headings
// numbered; thesis: a dissertation (level 1 is a chapter); dark(hex): a colour lightened for a dark
// ribbon
export function galleryLooks({ styles = {}, look = {}, numbered = false, thesis = false, dark = () => null } = {}) {
  const out = {};
  const normal = styles.normal || { font: "Times New Roman", size: 12 };
  for (const id of GALLERY_STYLES) {
    const st = { ...normal, ...(styles[id] || {}) };
    const px = Math.max(MIN_PX, Math.min(MAX_PX, Math.round((Number(st.size) || 12) * PX_PER_PT * 10) / 10));
    const heading = /^h[1-3]$/.test(id);
    const l = { font: fontStack(st.font || normal.font), px, bold: heading, italic: false, upper: false, smallCaps: false,
      color: null, colorDark: null, prefix: "", prefixLine: false };
    if (id === "title") l.bold = look["title-bold"] !== false;
    if (id === "h3") l.italic = look["h3-italic"] !== false;
    if (id === "quote") l.italic = true;
    if (id === "h1" && look["h1-color"]) { l.color = look["h1-color"]; l.colorDark = dark(look["h1-color"]); }
    // (a template that prints a heading in capitals or small capitals: "h1-case": "upper" | "small-caps")
    const kase = look[`${id}-case`];
    if (kase === "upper") l.upper = true;
    if (kase === "small-caps") l.smallCaps = true;
    if (heading && numbered) {
      const level = Number(id[1]);
      if (thesis && level === 1) { l.prefix = "Chapter 1"; l.prefixLine = true; }
      else l.prefix = ["1", "1.1", "1.1.1"][level - 1];
    }
    out[id] = l;
  }
  return out;
}

// One chip drawn in its look (written only when the look changed: a style change restyles the ribbon)
export function drawChip(el, name, l) {
  const key = JSON.stringify(l);
  if (!l || el._look === key) return false;
  el._look = key;
  const s = el.style;
  s.fontFamily = l.font;
  s.fontSize = `${l.px}px`;
  s.fontWeight = l.bold ? "bold" : "normal";
  s.fontStyle = l.italic ? "italic" : "normal";
  s.textTransform = l.upper ? "uppercase" : "none";
  s.fontVariant = l.smallCaps ? "small-caps" : "normal";
  // (a heading colour: the paper's in light, lightened in dark, app.css .style-chip.inked)
  el.classList.toggle("inked", !!l.color);
  if (l.color) { s.setProperty("--chip-ink", l.color); s.setProperty("--chip-ink-dark", l.colorDark || l.color); }
  el.textContent = "";
  const doc = el.ownerDocument;
  if (l.prefix) {
    const num = doc.createElement("span");
    num.className = `chip-num${l.prefixLine ? " line" : ""}`;
    num.textContent = l.prefix;
    el.appendChild(num);
    if (!l.prefixLine) el.appendChild(doc.createTextNode(" "));
  }
  el.appendChild(doc.createTextNode(name));
  return true;
}
