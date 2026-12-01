// ⌃= (Word's key for an equation in the line; Alt+= off the Mac): a small equation box right at
// the cursor, typed into as the Equation dialog is (MathLive, the same shortcuts: / a fraction, ^ a
// superscript, alpha α). Return puts the equation in the text and typing goes on after it; Escape
// leaves the text as it was; More… opens the whole Equation dialog with what's typed so far. Text
// selected first becomes the equation's start, as in Word.

import { TextSelection } from "prosemirror-state";
import { EQUATION_SHORTCUTS, portableTex } from "./mathtex.js";

const CSS = `
.eq-inline-box { position: fixed; z-index: 2500; display: flex; flex-direction: column; gap: 3px; padding: 4px; min-width: 150px; max-width: 70vw;
  background: var(--surface, #fff); border: 1px solid var(--accent, #2f6fd6); border-radius: 7px; box-shadow: 0 4px 16px rgba(0,0,0,.16); }
.eq-inline-box math-field { display: block; min-width: 140px; font-size: 18px; padding: 2px 4px; border: none; outline: none; background: transparent; }
.eq-inline-box math-field::part(virtual-keyboard-toggle), .eq-inline-box math-field::part(menu-toggle) { display: none; }
.eq-inline-box .eq-inline-row { display: flex; align-items: center; gap: 8px; font: 11px var(--ui, system-ui); color: var(--ink-3, #888); }
.eq-inline-box .eq-inline-row span { flex: 1; }
.eq-inline-box .eq-inline-row button { font: 11px var(--ui, system-ui); padding: 1px 8px; }
`;
let styled = false;

// What's typed in the box, as the dialog saves it (standard LaTeX)
const texOf = (mf) => portableTex(mf.getValue("latex-expanded")).trim();

// Opens the box; resolves once it's closed: "placed", "cancelled" or "dialog"
export function openInlineEquationBox(app) {
  const view = app.view;
  const { state } = view;
  const sel = state.selection;
  const N = state.schema.nodes;
  // (somewhere an equation can't go in a line, or a figure selected: the dialog's way)
  if (!sel.$from.parent.inlineContent || !sel.$from.sameParent(sel.$to)
      || !sel.$from.parent.canReplaceWith(sel.$from.index(), sel.$to.indexAfter(), N.math_inline)) return null;
  if (!styled) {
    const s = document.createElement("style");
    s.textContent = CSS;
    document.head.appendChild(s);
    styled = true;
  }
  document.querySelector(".eq-inline-box")?.__close?.("cancelled");
  const startDoc = state.doc, from = sel.from, to = sel.to;
  // (an equation selected: changed in the box)
  const selected = sel.node && sel.node.type === N.math_inline ? sel.node.attrs.tex
    : from < to ? state.doc.textBetween(from, to, " ", " ").trim() : "";

  const box = document.createElement("div");
  box.className = "eq-inline-box";
  box.innerHTML = `<math-field class="eq-inline-field" aria-label="Equation"></math-field>
    <div class="eq-inline-row"><span>Return puts it in · Esc cancels</span><button type="button" class="eq-inline-more" title="The Equation dialog: symbols, structures, the LaTeX">More…</button></div>`;
  const mf = box.querySelector("math-field");
  if (selected) mf.value = selected;   // (before it's in the page: drawn straight away)
  document.body.appendChild(box);
  const c = view.coordsAtPos(from);
  box.style.left = `${Math.max(4, Math.min(c.left, window.innerWidth - box.offsetWidth - 4))}px`;
  box.style.top = `${Math.max(4, c.top - 7)}px`;

  return new Promise((resolve) => {
    let done = false;
    const finish = (how) => {
      if (done) return;
      done = true;
      document.removeEventListener("mousedown", outside, true);
      const tex = texOf(mf);
      box.remove();
      // (the document changed under the box: the equation goes where the cursor is now)
      const same = view.state.doc === startDoc;
      const a = same ? from : view.state.selection.from, b = same ? to : view.state.selection.to;
      if (how === "cancelled" || (how === "placed" && !tex)) { view.focus(); resolve("cancelled"); return; }
      const node = N.math_inline.create({ tex: tex || "x" });
      const tr = view.state.tr.replaceWith(a, b, node);
      if (how === "dialog") {
        view.dispatch(tr.scrollIntoView());
        Promise.resolve(app.editMath(a)).then(() => resolve("dialog"));
        return;
      }
      tr.setSelection(TextSelection.create(tr.doc, a + node.nodeSize));
      view.dispatch(tr.scrollIntoView());
      view.focus();
      resolve("placed");
    };
    box.__close = finish;
    const outside = (e) => { if (!box.contains(e.target)) finish(texOf(mf) ? "placed" : "cancelled"); };
    document.addEventListener("mousedown", outside, true);
    mf.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.stopPropagation(); finish("placed"); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish("cancelled"); }
    }, true);
    const more = box.querySelector(".eq-inline-more");
    more.addEventListener("mousedown", (e) => e.preventDefault());
    more.addEventListener("click", () => finish("dialog"));
    // (MathLive takes its options once the field is in the page)
    const ready = () => {
      try { mf.inlineShortcuts = EQUATION_SHORTCUTS; mf.mathModeSpace = "\\:"; } catch { /* (a moment later) */ }
      mf.focus();
      if (selected) mf.executeCommand("moveToMathfieldEnd");
    };
    ready();
    setTimeout(() => { try { mf.inlineShortcuts = EQUATION_SHORTCUTS; mf.mathModeSpace = "\\:"; } catch { /* (no MathLive) */ } if (!done) mf.focus(); }, 30);
  });
}
