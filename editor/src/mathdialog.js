// The Equation dialog: MathLive's field, with Word's equation gallery beside it (the ribbon can't be
// clicked while the dialog is open), a Text switch for words, and the on-screen keyboard usable.
// Resolves with the equation's LaTeX (standard LaTeX, as pandoc reads it), or null for Cancel.

import { openDialog, esc } from "./dialogs.js";
import { EQUATION_SHORTCUTS, MATH_PALETTE, searchPalette, portableTex } from "./mathtex.js";

let lastTab = "operators";

// A palette button: its glyph, Word's name on hover
function paletteButton(it) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "eq-sym";
  b.dataset.tex = it.tex;
  b.title = it.tab ? `${it.name} (${it.tab})` : it.name;
  b.setAttribute("aria-label", it.name);
  b.innerHTML = `<span class="eq-glyph">${esc(it.glyph)}</span>`;
  return b;
}

export function equationDialog({ title, tex, add = null }) {
  const body = document.createElement("div");
  body.className = "math-editor";
  body.innerHTML = `
    <div class="eq-bar">
      <input type="search" class="eq-search" placeholder="Find a symbol: multiply, arrow, alpha…" aria-label="Find a symbol">
      <button type="button" class="eq-text" aria-pressed="false" title="Type words, with their spaces, in the equation. Click again for maths">Text</button>
    </div>
    <div class="eq-tabs" role="tablist">${MATH_PALETTE.map((t) => `<button type="button" role="tab" data-tab="${t.id}">${esc(t.name)}</button>`).join("")}</div>
    <div class="eq-palette" role="tabpanel"></div>
    <math-field class="eq-field"></math-field>
    <p class="hint eq-hint">Type maths: / makes a fraction, ^ a superscript, _ a subscript; sin, log and Greek letters by name. <b>Text</b> types words with ordinary spaces. Backspace straight after a word becomes a function puts the letters back.</p>
    <label class="field">LaTeX<input type="text" class="tex"></label>`;
  const mf = body.querySelector("math-field");
  const texInput = body.querySelector(".tex");
  const palette = body.querySelector(".eq-palette");
  const search = body.querySelector(".eq-search");
  const textBtn = body.querySelector(".eq-text");

  mf.value = tex;
  texInput.value = tex;

  // Which side was edited last: its LaTeX is what's kept (untouched: the equation as it was)
  let edited = null, opened = null;
  const fromField = () => portableTex(mf.getValue("latex-expanded"));
  mf.addEventListener("input", () => { edited = "field"; texInput.value = fromField(); });
  texInput.addEventListener("input", () => { edited = "tex"; mf.value = texInput.value; });

  const insert = (latex) => {
    mf.focus();
    if (latex === "^" || latex === "_") mf.executeCommand(latex === "^" ? "moveToSuperscript" : "moveToSubscript");
    else mf.insert(latex, { selectionMode: "placeholder", focus: true });
    edited = "field";
    texInput.value = fromField();
  };

  // The palette: a tab's symbols, or what the search box finds
  const show = (items, empty = "") => {
    palette.replaceChildren(...items.map(paletteButton));
    if (!items.length && empty) palette.innerHTML = `<p class="eq-none">${esc(empty)}</p>`;
  };
  const selectTab = (id) => {
    lastTab = id;
    for (const b of body.querySelectorAll(".eq-tabs button")) b.setAttribute("aria-selected", String(b.dataset.tab === id));
    show(MATH_PALETTE.find((t) => t.id === id).items);
  };
  body.querySelector(".eq-tabs").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-tab]");
    if (!b) return;
    search.value = "";
    selectTab(b.dataset.tab);
  });
  search.addEventListener("input", () => {
    const q = search.value.trim();
    if (!q) { selectTab(lastTab); return; }
    for (const b of body.querySelectorAll(".eq-tabs button")) b.setAttribute("aria-selected", "false");
    show(searchPalette(q), `Nothing called “${q}”. Try another word (multiply, arrow, root, alpha).`);
  });
  // (pressing a symbol mustn't take the field's selection away: an accent goes over what's selected)
  palette.addEventListener("mousedown", (e) => { if (e.target.closest(".eq-sym")) e.preventDefault(); });
  palette.addEventListener("click", (e) => {
    const b = e.target.closest(".eq-sym");
    if (b) insert(b.dataset.tex);
  });
  selectTab(lastTab);

  // Text: words with spaces inside the equation, like Word's Normal Text
  const showMode = () => textBtn.setAttribute("aria-pressed", String(mf.mode === "text"));
  textBtn.addEventListener("mousedown", (e) => e.preventDefault());
  textBtn.addEventListener("click", () => {
    mf.focus();
    mf.executeCommand(["switchMode", mf.mode === "text" ? "math" : "text"]);
    showMode();
  });
  mf.addEventListener("mode-change", showMode);
  mf.addEventListener("selection-change", showMode);

  // The on-screen keyboard (the keyboard button in the field): in a frame of the dialog's own, along
  // the window's bottom; in the page's body (MathLive's place for it) the modal dialog covers it and
  // it can't be clicked. The dialog moves up out of its way.
  const keyboard = window.mathVirtualKeyboard;
  const frame = document.createElement("div");
  frame.className = "eq-keyboard";
  body.appendChild(frame);
  let ownKeyboard = false, dialog = null;
  const makeRoom = () => {
    const h = keyboard.visible ? Math.round(keyboard.boundingRect?.height || 0) : 0;
    dialog?.style.setProperty("--eq-keyboard-height", `${h}px`);
    dialog?.classList.toggle("eq-keyboard-open", h > 0);
  };

  const result = openDialog({
    title, body, width: 640,
    buttons: [{ label: "Cancel", value: null }, {
      label: "OK", primary: true,
      // (the field unchanged since it opened: the equation exactly as it was, not MathLive's rewrite of it)
      value: () => edited === "tex" ? portableTex(texInput.value) : mf.value === opened ? portableTex(tex) : fromField(),
    }],
    onOpen: (dlg) => {
      // Letters stay letters (no "ch" function); a space in maths is a real space (MathLive takes
      // its shortcuts only once the field is in the page)
      const options = () => { mf.inlineShortcuts = EQUATION_SHORTCUTS; mf.mathModeSpace = "\\:"; };
      let set = false;
      try { options(); set = true; } catch { /* (not yet in the page: a moment later) */ }
      dialog = dlg;
      if (keyboard) {
        keyboard.container = frame;
        keyboard.addEventListener("geometrychange", makeRoom);
        keyboard.addEventListener("virtual-keyboard-toggle", makeRoom);
        ownKeyboard = true;
      }
      setTimeout(() => {
        if (!set) options();
        opened = mf.value;
        mf.focus();
        // (the Equation tab's structure or symbol, at the end: its first box selected to fill in)
        if (!add) return;
        mf.executeCommand("moveToMathfieldEnd");
        insert(add);
      }, 50);
    },
  });
  return result.finally(() => {
    if (!ownKeyboard) return;
    try { keyboard.hide({ animate: false }); } catch { /* (already gone) */ }
    keyboard.removeEventListener("geometrychange", makeRoom);
    keyboard.removeEventListener("virtual-keyboard-toggle", makeRoom);
    keyboard.container = document.body;
  });
}
