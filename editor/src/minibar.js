// The mini toolbar (Word's Mini Toolbar): a small bar of formatting above text selected with the
// mouse (dragged over, double- or triple-clicked; not with Shift and the arrow keys). It shows faint
// and comes up as the mouse nears it; it goes when the mouse moves well away, on typing, scrolling,
// or a click elsewhere. View ▸ Mini Toolbar turns it off (prefs.miniToolbar).
// Bold, Italic, Underline, superscript and subscript, the highlighter and font colour (each a click
// for the last colour used, the arrow for the others), the style (Normal, Heading 1–3), Link, New
// Comment and Remove Formatting.
import { TextSelection } from "prosemirror-state";
import { schema } from "./schema.js";
import * as cmd from "./commands.js";
import { STYLE_NAMES } from "./docstyles.js";
import { ICONS } from "./ribbon.js";
import { openPalette, closePalette, HIGHLIGHT_HEX } from "./colors.js";

const NEAR = 24, AWAY = 140;   // px from the bar: fully shown within NEAR, gone beyond AWAY

export class MiniBar {
  constructor(app) {
    this.app = app;
    this.mouse = false;
    this.shown = false;
    const el = document.createElement("div");
    el.className = "minibar";
    el.setAttribute("role", "toolbar");
    el.setAttribute("aria-label", "Mini toolbar");
    const btn = (action, icon, title) => `<button class="mb-btn" data-action="${action}" title="${title}" aria-label="${title.replace(/ \(.*\)$/, "")}"><span class="mb-icon">${icon}</span></button>`;
    el.innerHTML = [
      btn("bold", ICONS.bold, "Bold (⌘B)"), btn("italic", ICONS.italic, "Italic (⌘I)"), btn("underline", ICONS.underline, "Underline (⌘U)"),
      btn("superscript", ICONS.superscript, "Superscript (⇧⌘+)"), btn("subscript", ICONS.subscript, "Subscript (⌘=)"),
      '<span class="mb-sep"></span>',
      `<span class="mb-split"><button class="mb-btn" data-action="highlight" title="Highlight" aria-label="Highlight"><span class="mb-icon">${ICONS.highlight}</span><span class="mb-bar hl-bar"></span></button><button class="mb-arrow" data-palette="highlight" title="Highlight colours" aria-label="Highlight colours">▾</button></span>`,
      `<span class="mb-split"><button class="mb-btn" data-action="fontColor" title="Font Color" aria-label="Font colour"><span class="mb-icon">${ICONS.fontColor}</span><span class="mb-bar fc-bar"></span></button><button class="mb-arrow" data-palette="color" title="Font colours" aria-label="Font colours">▾</button></span>`,
      '<span class="mb-sep"></span>',
      '<button class="mb-style" data-styles="1" title="Style" aria-label="Style">Normal ▾</button>',
      '<span class="mb-sep"></span>',
      btn("link", ICONS.link, "Link (⌘K)"), btn("newComment", ICONS.comment, "New Comment (⌥⌘A)"), btn("clearFormatting", ICONS.clear, "Remove Formatting (⌃Space)"),
    ].join("");
    document.body.appendChild(el);
    this.el = el;
    el.addEventListener("mousedown", (e) => e.preventDefault());   // (the editor keeps its selection)
    el.addEventListener("click", (e) => this.click(e));
    const dom = app.view.dom;
    dom.addEventListener("mousedown", (e) => { if (e.button === 0) { this.mouse = true; this.hide("click"); } });
    document.addEventListener("mouseup", (e) => {
      if (!this.mouse) return;
      this.mouse = false;
      const x = e.clientX;
      setTimeout(() => this.maybeShow(x), 0);
    });
    document.addEventListener("mousemove", (e) => this.move(e));
    dom.addEventListener("keydown", () => this.hide("typing"));
    window.addEventListener("blur", () => this.hide("blur"));
    // (scrolled by you: gone; the pages moving under it as they're laid out again: it follows)
    if (app.scroller) {
      app.scroller.addEventListener("wheel", () => this.hide("scrolled"), { passive: true });
      app.scroller.addEventListener("scroll", () => this.follow(), { passive: true });
    }
  }

  follow() {
    if (!this.shown) return;
    const view = this.app.view, sel = view.state.selection;
    if (sel.empty) { this.hide("empty"); return; }
    const area = (this.app.scroller || document.body).getBoundingClientRect();
    const a = view.coordsAtPos(sel.from), b = view.coordsAtPos(sel.to);
    if (Math.max(a.bottom, b.bottom) < area.top || Math.min(a.top, b.top) > area.bottom) { this.hide("out of view"); return; }
    const h = this.el.offsetHeight;
    let y = Math.min(a.top, b.top) - h - 8;
    if (y < area.top + 4) y = Math.max(a.bottom, b.bottom) + 8;
    this.el.style.top = `${Math.round(Math.max(4, y))}px`;
  }

  // After a mouse selection: shown above it, near where the mouse let go
  maybeShow(x) {
    this.asked = (this.asked || 0) + 1;   // (each mouse selection looked at: the self-test waits on it)
    const app = this.app, view = app.view, sel = view.state.selection;
    this.skip = app.prefs.miniToolbar === false ? "turned off" : !(sel instanceof TextSelection) || sel.empty ? "no text selected"
      : !view.editable ? "not editable" : document.querySelector("dialog[open]") ? "a dialog is open" : "";
    if (this.skip) return;
    this.refresh(view.state);
    this.el.classList.add("shown");
    this.shown = true;
    const a = view.coordsAtPos(sel.from), b = view.coordsAtPos(sel.to);
    const w = this.el.offsetWidth, h = this.el.offsetHeight;
    const top = Math.min(a.top, b.top), bottom = Math.max(a.bottom, b.bottom);
    const area = (app.scroller || document.body).getBoundingClientRect();
    let y = top - h - 8;
    if (y < area.top + 4) y = bottom + 8;
    const left = Math.max(area.left + 4, Math.min((x ?? b.left) - w / 2, area.right - w - 4));
    this.el.style.left = `${Math.round(left)}px`;
    this.el.style.top = `${Math.round(Math.max(4, y))}px`;
    this.el.style.opacity = "0.5";
  }

  hide(why = "") {
    if (!this.shown) return;
    this.lastHide = why;
    this.shown = false;
    this.el.classList.remove("shown");
    closePalette();
  }

  move(e) {
    if (!this.shown || this.mouse || document.querySelector(".color-palette, .mb-styles")) return;
    const r = this.el.getBoundingClientRect();
    const d = Math.hypot(Math.max(r.left - e.clientX, 0, e.clientX - r.right), Math.max(r.top - e.clientY, 0, e.clientY - r.bottom));
    if (d > AWAY) { this.hide("mouse away"); return; }
    this.el.style.opacity = d <= NEAR ? "1" : String(Math.max(0.15, 1 - (d - NEAR) / (AWAY - NEAR)));
  }

  // The buttons' state: what the selection has, and the colours each colour button gives
  refresh(state) {
    if (!this.el) return;
    const on = (action, type) => this.el.querySelector(`[data-action="${action}"]`).classList.toggle("on", cmd.markActive(state, schema.marks[type]));
    on("bold", "strong"); on("italic", "em"); on("underline", "underline"); on("superscript", "superscript"); on("subscript", "subscript");
    this.el.querySelector(".hl-bar").style.background = `#${HIGHLIGHT_HEX[this.app.lastHighlight || "yellow"]}`;
    this.el.querySelector(".fc-bar").style.background = `#${this.app.lastFontColor || "C00000"}`;
    // (in a legend or a table's caption: the Legend style, which the Font and Size menus change)
    const id = cmd.currentStyle(state), style = cmd.styles.find((s) => s.id === id);
    this.el.querySelector(".mb-style").textContent = `${style ? style.name : id === "caption" ? STYLE_NAMES.caption : "Style"} ▾`;
  }

  click(e) {
    const app = this.app;
    const pal = e.target.closest("[data-palette]");
    if (pal) {
      openPalette(pal, pal.dataset.palette, (v) => (pal.dataset.palette === "highlight" ? app.applyHighlight(v) : app.applyFontColor(v)));
      return;
    }
    if (e.target.closest("[data-styles]")) { this.styleMenu(e.target.closest("[data-styles]")); return; }
    const b = e.target.closest("[data-action]");
    if (!b) return;
    const action = b.dataset.action;
    if (action === "highlight") app.applyHighlight(app.lastHighlight || "yellow");
    else if (action === "fontColor") app.applyFontColor(app.lastFontColor || "C00000");
    else if (action === "link" || action === "newComment") { this.hide(); app.run(action); return; }
    else app.run(action);
    this.refresh(app.view.state);
  }

  // The style menu: Normal, Heading 1–3 (and Title, Quote), as the ribbon's gallery has them
  styleMenu(anchor) {
    document.querySelector(".mb-styles")?.remove();
    const menu = document.createElement("div");
    menu.className = "mb-styles";
    menu.setAttribute("role", "menu");
    const keys = { normal: "⇧⌘N", h1: "⌥⌘1", h2: "⌥⌘2", h3: "⌥⌘3" };
    menu.innerHTML = cmd.styles.map((s) => `<button class="mb-style-item style-${s.id}" data-id="${s.id}" role="menuitem"><span>${s.name}</span>${keys[s.id] ? `<kbd>${keys[s.id]}</kbd>` : ""}</button>`).join("");
    document.body.appendChild(menu);
    const r = anchor.getBoundingClientRect();
    menu.style.left = `${r.left}px`;
    menu.style.top = `${r.bottom + 4 + menu.offsetHeight > window.innerHeight ? r.top - menu.offsetHeight - 4 : r.bottom + 4}px`;
    const close = () => { menu.remove(); document.removeEventListener("mousedown", away, true); };
    const away = (ev) => { if (!menu.contains(ev.target)) close(); };
    setTimeout(() => document.addEventListener("mousedown", away, true), 0);
    menu.addEventListener("mousedown", (ev) => ev.preventDefault());
    menu.addEventListener("click", (ev) => {
      const item = ev.target.closest("[data-id]");
      if (!item) return;
      const s = cmd.styles.find((x) => x.id === item.dataset.id);
      close();
      const v = this.app.view;
      s.run(v.state, v.dispatch);
      v.focus();
      this.refresh(v.state);
    });
  }
}
