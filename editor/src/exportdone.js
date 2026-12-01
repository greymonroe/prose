// The export panel when an export finishes (app.js exportPanel): what it says, and whether it closes
// by itself. A plain success shows "Saved <file> · Show in Finder" and closes after a few seconds
// (never while the pointer is over it or the keyboard is inside it); a failure, a success with
// something to read (a warning, a fallback, a provisional template) or a summary of several files
// (the Submission Package) stays until it's closed by hand.
import { baseName } from "./paths.js";

export const CLOSE_AFTER_MS = 4000;
export const FADE_MS = 250;

// The notes under the finished line: [{text, level}], level "info" (a plain success can still close
// by itself), "summary" (what a job of several files made) or "warning" (something to check); a
// summary or a warning keeps the panel open. j: the document's journal ({name, thesis, latex_provisional})
export function exportNotes(kind, result, j = {}) {
  const notes = [];
  const info = (text) => notes.push({ text, level: "info" });
  const warn = (text) => notes.push({ text, level: "warning" });
  const r = result || {};
  if (kind === "package") {
    // (a summary of several files: always read)
    notes.push({ text: `In the folder: ${(r.files || []).join(", ")}.`, level: "summary" });
    for (const n of r.notes || []) warn(n);
    return notes;
  }
  if (kind === "latex") {
    if (r.pdf) info("It compiles: the zip includes manuscript.pdf as a check.");
    else warn("It didn't compile; the zip has the files to look at.");
    for (const n of r.notes || []) warn(n);
    if (j.latex_provisional) warn(`${j.name}'s LaTeX template is provisional: it was made without the journal's author guidelines, so check them before submitting.`);
  }
  if (kind === "pdf") {
    if (r.typeset === "typst" && r.note) warn(`${r.note}.`);   // (a cover letter without its LaTeX design)
    if ("accessible" in r) {
      if (r.accessible && r.figures) warn(`An accessible PDF (PDF/UA-1, tagged for screen readers); its figures are ${r.figures}.`);
      else if (r.accessible) info("An accessible PDF (PDF/UA-1, tagged for screen readers).");
      else if (j.thesis) warn(`Tagged for screen readers, but not yet an accessible PDF (PDF/UA-1), which UC Davis asks you to certify: ${r.reason}.`);
    }
  }
  if ((kind === "pdf" || kind === "docx") && r.supplement) info(`Its Supplementary Information is beside it: ${baseName(r.supplement)}.`);
  return notes;
}

// Whether the finished panel closes by itself: only a success with nothing to read, and only with
// the Settings switch on (prefs.exportAutoClose, on unless turned off)
export function closesByItself({ failed = false, notes = [], prefs = {} } = {}) {
  if (failed || prefs.exportAutoClose === false) return false;
  return notes.every((n) => n.level === "info");
}

// The countdown: CLOSE_AFTER_MS, then a short fade (none with reduced motion), then onClose. The
// pointer over the panel, or the keyboard inside it, holds it; leaving starts the countdown again
// from the beginning. timers: {set, clear} (setTimeout's by default; fake ones in the tests)
export class CloseTimer {
  constructor({ ms = CLOSE_AFTER_MS, fadeMs = FADE_MS, reduced = false, onFade = () => {}, onUnfade = () => {}, onClose, timers } = {}) {
    Object.assign(this, { ms, fadeMs, reduced, onFade, onUnfade, onClose });
    this.timers = timers || { set: (f, t) => setTimeout(f, t), clear: (id) => clearTimeout(id) };
    this.timer = null;
    this.armed = false;   // (only once the export has finished: begin)
    this.hovered = false;
    this.focused = false;
    this.fading = false;
    this.closed = false;
  }

  // The export finished: focus is on the panel itself now (the Cancel button that held it is gone)
  begin() {
    this.armed = true;
    this.focused = false;
    this.start();
  }

  // (never while the export is still going: the pointer leaving the panel, or focus leaving it, as
  // it does when you switch to Finder to watch the file come, only counts once it has finished)
  start() {
    this.halt();
    if (!this.armed || this.closed || this.hovered || this.focused) return;
    this.timer = this.timers.set(() => this.fade(), this.ms);
  }

  halt() {
    if (this.timer !== null) this.timers.clear(this.timer);
    this.timer = null;
    if (this.fading) { this.fading = false; this.onUnfade(); }
  }

  fade() {
    this.timer = null;
    if (this.reduced || !this.fadeMs) return this.close();
    this.fading = true;
    this.onFade();
    this.timer = this.timers.set(() => this.close(), this.fadeMs);
  }

  close() {
    if (this.closed) return;
    this.timer = null;
    this.closed = true;
    this.onClose();
  }

  // Closed some other way (OK, Show in Finder, Escape): no countdown left running
  stop() {
    this.halt();
    this.closed = true;
  }

  enter() { this.hovered = true; this.halt(); }
  leave() { this.hovered = false; this.start(); }
  focusIn() { this.focused = true; this.halt(); }
  focusOut() { this.focused = false; this.start(); }

  // Wired to the panel from when it opens: the pointer over it, and focus on something in it (the
  // panel itself holding focus, as it does when the export finishes, doesn't count)
  bind(el) {
    el.addEventListener("mouseenter", () => this.enter());
    el.addEventListener("mouseleave", () => this.leave());
    el.addEventListener("focusin", (e) => { if (e.target !== el) this.focusIn(); });
    el.addEventListener("focusout", (e) => { if (!e.relatedTarget || e.relatedTarget === el || !el.contains(e.relatedTarget)) this.focusOut(); });
    return this;
  }
}
