// Symbols as you type, wherever prose takes typing (the document, comments, dialogs' text boxes):
//
// 1. Hold a key for a menu of symbols, as the Mac's own accent menu: hold m for µ, d for °, a for
//    α and Å, x for ×, - for – and —, < for ≤. Letters with accents keep the Mac's accents, in the
//    Mac's order, first. A number key picks (0 the tenth), as do ← → and Return, or a click;
//    Escape or any other key closes it. prose turns the Mac's own menu off while this one is on
//    (window.py), so the two never both open.
// 2. Typed codes in text boxes: \mu then a space or punctuation becomes µ, as AutoCorrect does in
//    the document (symbols.js); Backspace straight after puts back what was typed.
//
// Both lists are editable (Settings ▸ Symbol Shortcuts…), kept in prose's settings.

import { NAMES } from "./symbols.js";
import { openDialog, esc } from "./dialogs.js";

// The Mac's press-and-hold accents (US English), in its order
const MAC_ACCENTS = {
  a: "àáâäæãåā", c: "çćč", e: "èéêëēėę", i: "îïíīįì", l: "ł", n: "ñń", o: "ôöòóœøōõ", s: "ßśš", u: "ûüùúū", y: "ÿ", z: "žźż",
  A: "ÀÁÂÄÆÃÅĀ", C: "ÇĆČ", E: "ÈÉÊËĒĖĘ", I: "ÎÏÍĪĮÌ", L: "Ł", N: "ÑŃ", O: "ÔÖÒÓŒØŌÕ", S: "ŚŠ", U: "ÛÜÙÚŪ", Y: "Ÿ", Z: "ŽŹŻ",
};
// prose's own, after the accents
const SCIENCE = {
  m: "µ", d: "°δ∂", a: "αÅ", b: "β", g: "γ", e: "ε", l: "λ", n: "ν", p: "π", r: "ρ", s: "σ", t: "θτ", f: "φ", c: "χ", h: "η",
  k: "κ", o: "ω", w: "ω", x: "×", q: "ψ", z: "ζ",
  D: "Δ", G: "Γ", L: "Λ", P: "Π", S: "Σ", F: "Φ", O: "Ω", T: "Θ", Q: "Ψ", X: "Ξ",
  "-": "–—−", "<": "≤≪←", ">": "≥≫→", "=": "≠≈≡", "~": "≈∼", "+": "±∓", "*": "×·•", "/": "÷", ".": "·…•", "'": "′″", "!": "≠",
};
export const HOLD_DEFAULTS = (() => {
  const out = {};
  for (const k of new Set([...Object.keys(MAC_ACCENTS), ...Object.keys(SCIENCE)])) {
    out[k] = [...new Set([...(MAC_ACCENTS[k] || ""), ...(SCIENCE[k] || "")])].join("");
  }
  return out;
})();

export const HOLD_MS = 450;   // (how long a key is held before its menu opens)

// The menus and codes in use: yours where you've edited them (prefs), else prose's
export function holdMap(prefs) {
  const own = prefs && prefs.symbolHold;
  return own && typeof own === "object" ? own : HOLD_DEFAULTS;
}
export function codeMap(prefs) {
  const own = prefs && prefs.symbolCodes;
  return own && typeof own === "object" ? own : NAMES;
}
// A key's choices ([] for none); a menu holds at most ten (1–9, 0)
export function holdChoices(map, key) {
  if (!key || key.length !== 1 || !map[key]) return [];
  return [...map[key]].slice(0, 10);
}
// The choice a number key picks: 1 the first … 9, 0 the tenth; -1 for any other key
export function numberPick(key) {
  return /^[0-9]$/.test(key) ? (key === "0" ? 9 : Number(key) - 1) : -1;
}
// A typed code just finished in a text box's text ("… \alpha "), or null
const CODE_AT = /\\([A-Za-z]+)([\s.,;:)\]])$/;
export function codeBefore(text, names) {
  const m = CODE_AT.exec(text);
  if (!m || !Object.prototype.hasOwnProperty.call(names, m[1])) return null;
  return { start: m.index, typed: m[0], out: names[m[1]] + m[2] };
}
// The lists as the Settings box shows them (a line each: "m µ", "\mu µ"), and back
export function holdText(map) { return Object.entries(map).map(([k, v]) => `${k} ${v}`).join("\n"); }
export function codesText(map) { return Object.entries(map).map(([k, v]) => `\\${k} ${v}`).join("\n"); }
export function parseHold(text) {
  const out = {};
  for (const line of String(text).split(/\n/)) {
    const m = /^\s*(\S)\s+(\S+)\s*$/u.exec(line);
    if (m) out[m[1]] = [...new Set([...m[2]])].join("");
  }
  return out;
}
export function parseCodes(text) {
  const out = {};
  for (const line of String(text).split(/\n/)) {
    const m = /^\s*\\?([A-Za-z]+)\s+(\S+)\s*$/u.exec(line);
    if (m) out[m[1]] = m[2];
  }
  return out;
}

// ---------------------------------------------------------------------------------------------
// In the page

const FIELD = "textarea, input:not([type]), input[type=text], input[type=search]";
// (not the Equation dialog's LaTeX, nor a box that asks for none: data-no-symbols)
const fieldOf = (el) => (el && el.matches && el.matches(FIELD) && !el.readOnly && !el.disabled
  && !el.closest("[data-no-symbols], .math-editor") ? el : null);

// Where a text box's cursor is on the screen (a copy of the box, its text up to the cursor)
function fieldCaret(el) {
  const at = el.selectionStart ?? el.value.length;
  const cs = getComputedStyle(el);
  const copy = document.createElement("div");
  for (const p of ["boxSizing", "width", "borderTopWidth", "borderRightWidth", "borderBottomWidth", "borderLeftWidth", "paddingTop", "paddingRight",
    "paddingBottom", "paddingLeft", "fontStyle", "fontVariant", "fontWeight", "fontSize", "lineHeight", "fontFamily", "textAlign", "textIndent",
    "letterSpacing", "wordSpacing", "tabSize"]) copy.style[p] = cs[p];
  Object.assign(copy.style, { position: "fixed", visibility: "hidden", left: "-9999px", top: "0", overflow: "hidden",
    whiteSpace: el.tagName === "TEXTAREA" ? "pre-wrap" : "pre", overflowWrap: "break-word" });
  copy.textContent = el.value.slice(0, at);
  const mark = document.createElement("span");
  mark.textContent = el.value.slice(at, at + 1) || ".";
  copy.appendChild(mark);
  document.body.appendChild(copy);
  const r = el.getBoundingClientRect();
  const left = r.left + mark.offsetLeft - el.scrollLeft, top = r.top + mark.offsetTop - el.scrollTop;
  const h = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.25 || 16;
  copy.remove();
  return { left, top, bottom: top + h };
}

const CSS = `
.hold-menu { position: fixed; z-index: 3000; display: flex; gap: 2px; padding: 4px; background: var(--surface, #fff); color: var(--ink, #222);
  border: 1px solid var(--line-color, #ccc); border-radius: 8px; box-shadow: 0 4px 16px rgba(0,0,0,.18); font-family: var(--ui, system-ui); }
.hold-menu button { all: unset; display: flex; flex-direction: column; align-items: center; min-width: 26px; padding: 3px 4px 2px; border-radius: 5px; cursor: default; }
.hold-menu button .sym { font-size: 18px; line-height: 22px; }
.hold-menu button .num { font-size: 10px; color: var(--ink-3, #888); }
.hold-menu button:hover, .hold-menu button.on { background: var(--accent, #2f6fd6); color: #fff; }
.hold-menu button:hover .num, .hold-menu button.on .num { color: rgba(255,255,255,.85); }
`;

// One for the window. views(): the editors (EditorViews) typing can go into; on(): Settings'
// switch; map(): the menus
// Whether a scroll moves what the hold menu sits by: the page, or a box the typing is in. Another
// pane scrolling by itself (Pages Beside following the cursor's page as you type) leaves it open;
// it used to shut the menu as it opened
export function scrollMovesAnchor(scrolled, anchor) {
  if (!scrolled || !anchor || scrolled.nodeType === 9) return true;   // (9: the document itself)
  return typeof scrolled.contains === "function" ? scrolled.contains(anchor) : true;
}

export function installHoldMenu({ views, on = () => true, map = () => HOLD_DEFAULTS, codesOn = () => true, codes = () => NAMES }) {
  if (typeof document === "undefined" || document.__proseHoldMenu) return document.__proseHoldMenu;
  const style = document.createElement("style");
  style.textContent = CSS;
  document.head.appendChild(style);

  let held = null;   // { code, key, target, timer }
  let menu = null;   // { el, items, index, code, at: what typing goes into }
  let undo = null;   // a text box's typed code just made: { el, at, typed, out }

  // What the key went into: an editor (its view) or a text box
  const targetOf = (el) => {
    const field = fieldOf(el);
    if (field) return { field };
    for (const view of views()) if (view && view.dom.contains(el) && view.editable) return { view };
    return null;
  };
  // The character before the cursor, and replacing it
  const charBefore = (t) => {
    if (t.field) { const i = t.field.selectionStart; return i && i === t.field.selectionEnd ? t.field.value.slice(i - 1, i) : ""; }
    const { selection, doc } = t.view.state;
    if (!selection.empty || !selection.$from.parent.inlineContent) return "";
    return doc.textBetween(Math.max(selection.from - 1, selection.$from.start()), selection.from, "", "￼");
  };
  const replaceBefore = (t, text) => {
    if (t.field) {
      const i = t.field.selectionStart;
      t.field.setRangeText(text, i - 1, i, "end");
      t.field.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertReplacementText", data: text }));
      return;
    }
    const at = t.view.state.selection.from;
    t.view.dispatch(t.view.state.tr.insertText(text, at - 1, at).scrollIntoView());
  };
  const caretOf = (t) => {
    if (t.field) return fieldCaret(t.field);
    const c = t.view.coordsAtPos(t.view.state.selection.from);
    return { left: c.left, top: c.top, bottom: c.bottom };
  };

  const close = () => {
    if (!menu) return;
    menu.el.remove();
    menu = null;
  };
  const clearHeld = () => { if (held) clearTimeout(held.timer); held = null; };
  const choose = (i) => {
    if (!menu || i < 0 || i >= menu.items.length) return false;
    const { at, items, key } = menu;
    close();
    if (charBefore(at) === key) replaceBefore(at, items[i]);
    return true;
  };
  const highlight = (i) => {
    menu.index = i;
    menu.el.querySelectorAll("button").forEach((b, j) => b.classList.toggle("on", j === i));
  };
  const open = () => {
    const h = held;
    if (!h || !on()) return;
    const items = holdChoices(map(), h.key);
    const active = document.activeElement;
    if (!items.length || !(h.target.field ? active === h.target.field : h.target.view.hasFocus())) return;
    if (charBefore(h.target) !== h.key) return;
    const el = document.createElement("div");
    el.className = "hold-menu";
    el.setAttribute("role", "listbox");
    el.innerHTML = items.map((s, i) => `<button type="button" role="option" tabindex="-1"><span class="sym"></span><span class="num">${(i + 1) % 10}</span></button>`).join("");
    el.querySelectorAll(".sym").forEach((s, i) => { s.textContent = items[i]; });
    el.addEventListener("mousedown", (e) => {
      e.preventDefault();   // (the typing keeps its place)
      const b = e.target.closest("button");
      if (b) choose([...el.children].indexOf(b));
    });
    // (in a dialog's top layer when typing is in one: outside it, it would be under the dialog)
    (h.target.field?.closest("dialog[open]") || document.body).appendChild(el);
    const c = caretOf(h.target);
    const w = el.offsetWidth, ht = el.offsetHeight;
    const left = Math.max(4, Math.min(c.left - 14, window.innerWidth - w - 4));
    const top = c.top - ht - 6 >= 4 ? c.top - ht - 6 : c.bottom + 6;
    el.style.left = `${left}px`;
    el.style.top = `${top}px`;
    // (a dialog that moves its content as a frame would: put right where it was meant)
    const r = el.getBoundingClientRect();
    if (Math.abs(r.left - left) > 1 || Math.abs(r.top - top) > 1) { el.style.left = `${2 * left - r.left}px`; el.style.top = `${2 * top - r.top}px`; }
    menu = { el, items, index: -1, code: h.code, key: h.key, at: h.target };
  };

  const stop = (e) => { e.preventDefault(); e.stopPropagation(); };
  // A key while the menu is open: true when it was the menu's
  const menuKey = (e) => {
    if (e.code === menu.code && e.repeat) { stop(e); return true; }
    if (["Shift", "CapsLock"].includes(e.key)) return true;
    const n = !e.metaKey && !e.ctrlKey && !e.altKey ? numberPick(e.key) : -1;
    if (n >= 0 && n < menu.items.length) { stop(e); choose(n); return true; }
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      stop(e);
      const d = e.key === "ArrowRight" ? 1 : -1;
      highlight(menu.index < 0 ? (d > 0 ? 0 : menu.items.length - 1) : (menu.index + d + menu.items.length) % menu.items.length);
      return true;
    }
    if (e.key === "Enter" && menu.index >= 0) { stop(e); choose(menu.index); return true; }
    if (e.key === "Escape") { stop(e); close(); return true; }
    close();
    return false;
  };

  document.addEventListener("keydown", (e) => {
    // (Backspace straight after a typed code in a text box: what was typed)
    if (undo && e.key === "Backspace" && e.target === undo.el && !e.metaKey && !e.altKey && !e.ctrlKey
        && undo.el.selectionStart === undo.at && undo.el.selectionEnd === undo.at) {
      const u = undo;
      undo = null;
      stop(e);
      u.el.setRangeText(u.typed, u.at - u.out.length, u.at, "end");
      u.el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertReplacementText", data: u.typed }));
      return;
    }
    if (!["Shift", "Meta", "Control", "Alt"].includes(e.key)) undo = null;
    if (menu && menuKey(e)) return;
    if (e.isComposing || e.metaKey || e.ctrlKey || e.altKey || !e.key || e.key.length !== 1) { if (!["Shift"].includes(e.key)) clearHeld(); return; }
    if (e.repeat) {
      if (held && held.code === e.code) stop(e);   // (held: no more of it typed, as on a Mac)
      return;
    }
    clearHeld();
    if (!on() || !holdChoices(map(), e.key).length) return;
    const target = targetOf(e.target);
    if (!target) return;
    held = { code: e.code, key: e.key, target, timer: setTimeout(open, HOLD_MS) };
  }, true);
  document.addEventListener("keyup", (e) => { if (held && e.code === held.code) clearHeld(); }, true);
  const away = () => { clearHeld(); close(); };
  window.addEventListener("blur", away);
  document.addEventListener("mousedown", (e) => { if (menu && !menu.el.contains(e.target)) close(); }, true);
  document.addEventListener("scroll", (e) => { if (menu && scrollMovesAnchor(e.target, menu.at.field || menu.at.view?.dom)) close(); }, true);

  // Typed codes in text boxes (the document's are AutoCorrect's input rules)
  document.addEventListener("input", (e) => {
    const el = fieldOf(e.target);
    if (!el || e.inputType !== "insertText" || !e.data || !codesOn()) return;
    const i = el.selectionStart;
    if (i == null || i !== el.selectionEnd) return;
    const got = codeBefore(el.value.slice(0, i), codes());
    if (!got) return;
    el.setRangeText(got.out, got.start, i, "end");
    undo = { el, at: got.start + got.out.length, typed: got.typed, out: got.out };
  }, true);

  const api = {
    get open() { return !!menu; },
    get items() { return menu ? menu.items.slice() : []; },
    close: away,
  };
  document.__proseHoldMenu = api;
  return api;
}

// ---------------------------------------------------------------------------------------------
// Settings ▸ Symbol Shortcuts…: both lists as tables to edit (a row each: the key and its symbols;
// the code and its symbol), rows added and taken out, Restore Defaults. Resolves with the prefs
// to save ({ symbolHold, symbolCodes }: null where it's prose's own list), or null for Cancel.
const sameMap = (a, b) => JSON.stringify(Object.entries(a)) === JSON.stringify(Object.entries(b));
export async function symbolShortcutsDialog(prefs) {
  const body = document.createElement("div");
  body.className = "symbol-shortcuts";
  const row = (k, v, kind) => `<tr><td><input class="sk-key" data-no-symbols maxlength="${kind === "hold" ? 1 : 30}" value="${esc(k)}" aria-label="${kind === "hold" ? "Key" : "Code"}"></td>
    <td><input class="sk-val" value="${esc(v)}" aria-label="${kind === "hold" ? "Symbols" : "Symbol"}"></td><td><button type="button" class="sk-del" title="Take this one out">×</button></td></tr>`;
  const table = (kind, map) => `<table class="sk-table" data-kind="${kind}"><thead><tr><th>${kind === "hold" ? "Hold" : "Type \\"}</th><th>${kind === "hold" ? "Symbols, in order (1, 2, 3 …)" : "Becomes"}</th><th></th></tr></thead>
    <tbody>${Object.entries(map).map(([k, v]) => row(k, v, kind)).join("")}</tbody></table>`;
  const fill = (hold, codes) => {
    body.innerHTML = `<p class="note">Hold a key for a menu of its symbols; type a number (or click) to pick one. Letters with accents keep the Mac's accents first.</p>
      <div class="sk-scroll" style="max-height:190px;overflow:auto">${table("hold", hold)}</div><button type="button" class="sk-add" data-kind="hold">Add a Key</button>
      <p class="note" style="margin-top:12px">Type a code, such as \\mu, then a space or punctuation, for its symbol (in the text, comments and boxes; in an equation's $…$ it stays maths). Backspace straight after puts back what you typed.</p>
      <div class="sk-scroll" style="max-height:190px;overflow:auto">${table("codes", codes)}</div><button type="button" class="sk-add" data-kind="codes">Add a Code</button>
      <p style="margin-top:12px"><button type="button" class="sk-reset">Restore Defaults</button></p>`;
  };
  fill(holdMap(prefs), codeMap(prefs));
  body.addEventListener("click", (e) => {
    if (e.target.closest(".sk-del")) { e.target.closest("tr").remove(); return; }
    const add = e.target.closest(".sk-add");
    if (add) {
      const tb = body.querySelector(`.sk-table[data-kind="${add.dataset.kind}"] tbody`);
      tb.insertAdjacentHTML("beforeend", row("", "", add.dataset.kind));
      tb.lastElementChild.querySelector("input").focus();
      return;
    }
    if (e.target.closest(".sk-reset")) fill(HOLD_DEFAULTS, NAMES);
  });
  const read = (kind) => {
    const out = {};
    for (const tr of body.querySelectorAll(`.sk-table[data-kind="${kind}"] tbody tr`)) {
      const k = tr.querySelector(".sk-key").value.trim().replace(/^\\/, ""), v = tr.querySelector(".sk-val").value.replace(/\s+/g, "");
      if (!k || !v || (kind === "hold" ? [...k].length !== 1 : !/^[A-Za-z]+$/.test(k))) continue;
      out[k] = kind === "hold" ? [...new Set([...v])].join("") : v;
    }
    return out;
  };
  const ok = await openDialog({ title: "Symbol Shortcuts", body, width: 520, buttons: [{ label: "Cancel", value: false }, { label: "OK", value: true, primary: true }] });
  if (!ok) return null;
  const hold = read("hold"), codes = read("codes");
  return { symbolHold: sameMap(hold, HOLD_DEFAULTS) ? null : hold, symbolCodes: sameMap(codes, NAMES) ? null : codes };
}
