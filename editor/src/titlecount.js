// The title's words and characters as it's typed, against the journal's limits, as Word shows a
// counter under a box with a limit: a small grey count under the title's right end while the cursor
// is in the title ("14 words · 96 of 150 characters"), the part over its limit in red with how far
// over ("156 of 150 characters · 6 over"), ≈ before a limit not confirmed from the journal's page.
// It goes when the cursor leaves the title. A heading gets the same count in the status bar
// ("Heading: 9 words · 64 characters", sectioncount.js), and under it only where the journal sets
// a heading limit (none of prose's journals does). Document Info's Short title shows the same words
// (shorttitle.js). All three count with wordcount.js countTitle / countTitleText, as Check does.

import { Plugin, PluginKey } from "prosemirror-state";
import { Decoration, DecorationSet } from "prosemirror-view";
import { countTitle } from "./wordcount.js";

const num = (n) => (n == null ? "…" : Number(n).toLocaleString());

// "143 words", or against a limit "143 of 250 words", "210 of 200 words · 10 over" (≈ before a limit
// not confirmed); unit: "words", "characters", "references", "keywords"
export function against(n, lim, unit = "words") {
  const u = !lim && n === 1 && unit.endsWith("s") ? unit.slice(0, -1) : unit;
  const count = lim ? `${num(n)} of ${lim.from === "unconfirmed" ? "≈" : ""}${num(lim.value)}` : num(n);
  const over = lim && n != null && n > lim.value ? ` · ${num(n - lim.value)} over` : "";
  return `${count}${u ? ` ${u}` : ""}${over}`;
}

// The words and the characters, each against its limit: [{text, over}] for "14 words" and "96 of
// 150 characters". n: {words, chars} (countTitle's); lim: {words, chars}, each limitsFor's {value,
// from} or nothing
export function titleParts(n, lim = {}) {
  const part = (count, l, unit) => ({ text: against(count, l, unit), over: !!l && count > l.value });
  return [part(n.words, lim.words, "words"), part(n.chars, lim.chars, "characters")];
}

export const partsText = (parts) => parts.map((p) => p.text).join(" · ");

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
// (the part over its limit in red: the badge's and Document Info's)
export const partsHTML = (parts) => parts.map((p) => (p.over ? `<span class="tc-over">${esc(p.text)}</span>` : esc(p.text))).join(" · ");

// The limits a title's and a heading's counts are against, from limitsFor's (wordcount.js)
export const titleLimits = (limits = {}) => ({ words: limits.title_words || null, chars: limits.title_chars || null });
export const headingLimits = (limits = {}) => ({ words: limits.heading_words || null, chars: limits.heading_chars || null });

// The title or heading the cursor is in: {kind: "title" | "heading", node, end (the end of its text)}, or null
export function countedAt(state) {
  const sel = state.selection;
  if (sel.node) return null;   // (a footnote's or figure's own editor open, a picture picked)
  const $h = sel.$head;
  const t = $h.parent.type.name;
  if (t !== "title" && t !== "heading") return null;
  if (!sel.empty && sel.$anchor.parent !== $h.parent) return null;   // (a selection reaching past it)
  return { kind: t, node: $h.parent, end: $h.end() };
}

// What the badge says where the cursor is: {parts, over}, or null (not in a title, an empty title,
// a heading with no limit)
export function badgeAt(state, limits = {}) {
  const at = countedAt(state);
  if (!at || !at.node.content.size) return null;
  const lim = at.kind === "title" ? titleLimits(limits) : headingLimits(limits);
  if (at.kind === "heading" && !lim.words && !lim.chars) return null;
  const parts = titleParts(countTitle(at.node), lim);
  return { at, parts, over: parts.some((p) => p.over) };
}

export const titleCountKey = new PluginKey("titleCount");

// The badge, drawn under the title (or a heading with a limit) as a widget at its end: out of the
// text's flow (CSS), never in the document, its copies or its exports. getLimits(): limitsFor's for
// the journal and document as they stand; app.refreshTitleCount() redraws it when they change
export function titleCountPlugin(getLimits) {
  return new Plugin({
    key: titleCountKey,
    state: { init: () => 0, apply: (tr, v) => (tr.getMeta(titleCountKey) ? v + 1 : v) },
    props: {
      decorations(state) {
        const b = badgeAt(state, getLimits() || {});
        if (!b) return null;
        const html = partsHTML(b.parts);
        return DecorationSet.create(state.doc, [Decoration.widget(b.at.end, () => {
          const el = document.createElement("span");
          el.className = `title-count${b.over ? " over" : ""}`;
          el.contentEditable = "false";
          el.setAttribute("aria-live", "polite");
          el.innerHTML = html;
          return el;
        }, { side: 1, key: `title-count:${b.over}:${html}`, ignoreSelection: true, marks: [] })]);
      },
    },
  });
}
