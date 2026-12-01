// Spelling in plain text boxes (a comment's reply box, a figure's alt text, the statements and the
// decision letter for Response to Reviewers): the same checker as the text (grammar.js boxIssues: the
// Mac's dictionary, less the words prose knows: the Dictionary, species and genes, abbreviations and
// the scientific dictionary), the same wavy red underline. The web view's own checker is switched off
// for these boxes (it knows only the Mac's dictionary, so it underlined "chromothripsis").
//
// A text box can't underline its own words, so a see-through copy of the box lies over it (as for Tab
// completion, boxcomplete.js): the same font, padding, width and wrapping, its text invisible, the
// misspelled words underlined.
//
// Speed: a keystroke only moves the underlines already there along with the text (dropping the one on
// the word being changed); the copy is drawn again only when the change is before an underline, as a
// job of its own just after the keystroke, and the box is checked again a moment after typing stops.
// The word being typed, the cursor at its end, isn't underlined until you move on from it.
// (Browser-free: the tests give it a stand-in for the page.)
import { later } from "./completion.js";
import { COPIED, ghostBox, zoomOf } from "./boxcomplete.js";

const WORD_CHAR = /[\p{L}\p{N}'’]/u;

// The underlines after an edit: old text -> new text (the part that differs: one stretch, as typing,
// pasting or deleting changes it). Those before it stay, those after it move along, one touching it is
// dropped (that word is being changed: checked again when typing stops). -> {issues, at}: at, where the
// change starts
export function mapIssues(issues, before, after) {
  let p = 0;
  const n = Math.min(before.length, after.length);
  while (p < n && before[p] === after[p]) p++;
  let s = 0;
  while (s < n - p && before[before.length - 1 - s] === after[after.length - 1 - s]) s++;
  const oldEnd = before.length - s, newEnd = after.length - s, delta = after.length - before.length;
  // (a space or a full stop typed just after a word, or just before it, leaves it as it was)
  const apart = (c) => c === undefined || !WORD_CHAR.test(c);
  const out = [];
  for (const i of issues) {
    if (i.end < p || (i.end === p && apart(before[p]) && apart(after[p]))) out.push(i);
    else if (i.start > oldEnd || (i.start === oldEnd && apart(before[oldEnd - 1]) && apart(after[newEnd - 1]))) out.push({ ...i, start: i.start + delta, end: i.end + delta });
  }
  return { issues: out, at: p };
}

// The box's text in pieces: [{text, bad}] (bad: underlined)
export function spellSegments(text, issues) {
  const out = [];
  let k = 0;
  for (const i of [...issues].sort((a, b) => a.start - b.start)) {
    if (i.start < k || i.end > text.length || i.end <= i.start) continue;
    if (i.start > k) out.push({ text: text.slice(k, i.start), bad: false });
    out.push({ text: text.slice(i.start, i.end), bad: true });
    k = i.end;
  }
  if (k < text.length) out.push({ text: text.slice(k), bad: false });
  return out;
}

// The word being typed: the cursor at its end, in a focused box (not underlined yet)
export function typingWord(ta, i) {
  if (ta.ownerDocument.activeElement !== ta || ta.selectionStart !== ta.selectionEnd || ta.selectionEnd !== i.end) return false;
  return !(i.end < ta.value.length && WORD_CHAR.test(ta.value[i.end]));
}

// One box's spelling. check(text) -> Promise<[{start, end}]> (the misspelled words); on() -> whether
// spelling is checked (Grammar & Spelling ▸ Check Spelling)
export class BoxSpelling {
  constructor(ta, { check, on = () => true, view = null, delay = 400 } = {}) {
    this.ta = ta;
    this.check = check;
    this.on = on;
    this.delay = delay;
    this.win = view || ta.ownerDocument.defaultView;
    this.issues = [];      // the misspelled words now: {start, end}, in ta.value
    this.text = ta.value;  // the text they're in
    this.el = null;
    this.job = null;
    this.timer = null;
    this.seq = 0;
    this.stale = false;    // (drawn while hidden: drawn again when shown)
    this.stats = null;
    // (the web view's own checker off: it underlines scientific words prose knows)
    ta.spellcheck = false;
    ta.setAttribute("spellcheck", "false");
    this.onInput = () => this.edited();
    this.onFocus = () => this.refresh();
    // (left: the word last typed is underlined now, if it's misspelled)
    this.onBlur = () => { if (ta.value.trim()) this.soon(0); };
    this.onScroll = () => { if (this.el && this.el.style.display !== "none") { this.el.scrollTop = ta.scrollTop; this.el.scrollLeft = ta.scrollLeft; } };
    ta.addEventListener("input", this.onInput);
    ta.addEventListener("focus", this.onFocus);
    ta.addEventListener("blur", this.onBlur);
    ta.addEventListener("scroll", this.onScroll);
    ta.__spelling = this;
    if (ta.value.trim()) this.soon(0);
  }

  // Typed: the underlines moved with the text; drawn again just after the keystroke only if the change
  // is before one of them; checked again a moment after typing stops
  edited() {
    const t0 = this.stats ? performance.now() : 0;
    const value = this.ta.value;
    if (value !== this.text) {
      const had = this.issues;
      const { issues, at } = mapIssues(had, this.text, value);
      this.text = value;
      this.issues = issues;
      if (issues.length !== had.length || had.some((i) => i.end > at)) this.drawSoon();
    }
    this.soon();
    if (this.stats) { this.stats.keys += 1; this.stats.ms += performance.now() - t0; }
  }

  soon(delay = this.delay) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => { this.timer = null; this.run(); }, delay);
  }

  drawSoon() {
    if (this.job) return;
    this.job = later(() => { this.job = null; this.draw(); });
  }

  // The box checked: its misspelled words, if it's still as it was when asked
  async run() {
    const ta = this.ta, text = ta.value, seq = ++this.seq;
    let got = [];
    if (text.trim() && this.on()) {
      try { got = (await this.check(text)) || []; } catch { got = []; }
    }
    if (seq !== this.seq || ta.value !== text || !ta.isConnected) return;
    this.text = text;
    this.issues = got.filter((i) => i.end > i.start && i.end <= text.length && !typingWord(ta, i)).map((i) => ({ start: i.start, end: i.end }));
    this.draw();
  }

  // Shown again (a comment's card made active, the box focused): drawn where it now is
  refresh() {
    if (this.stale || this.issues.length) this.draw();
    if (this.text !== this.ta.value) this.soon(0);
  }

  // The copy over the box: its text invisible but for the misspelled words' underlines
  draw() {
    this.job?.cancel();
    this.job = null;
    const ta = this.ta;
    const issues = this.text === ta.value ? this.issues : [];
    if (!issues.length) {
      this.stale = false;
      if (this.el && this.el.style.display !== "none") { this.el.style.display = "none"; this.el.textContent = ""; }
      return;
    }
    // (hidden, as an inactive comment card's box is: drawn when it's shown)
    if (!ta.isConnected || !ta.offsetWidth) { this.stale = true; return; }
    this.stale = false;
    const doc = ta.ownerDocument;
    if (!this.el) {
      this.el = doc.createElement("div");
      this.el.className = "box-spell";
      this.el.setAttribute("aria-hidden", "true");
      ta.parentNode.insertBefore(this.el, ta.nextSibling);
    }
    const el = this.el, s = el.style, cs = this.win.getComputedStyle(ta);
    for (const k of COPIED) s[k] = cs[k];
    const b = ghostBox(ta);
    Object.assign(s, { position: "absolute", left: `${b.left}px`, top: `${b.top}px`, width: `${b.width}px`, height: `${b.height}px`,
      boxSizing: "border-box", margin: "0", border: "0", overflow: "hidden", color: "transparent", background: "transparent",
      pointerEvents: "none", userSelect: "none", zIndex: "1", display: "block" });
    if (!s.whiteSpace || s.whiteSpace === "normal") s.whiteSpace = "pre-wrap";
    if (!s.overflowWrap || s.overflowWrap === "normal") s.overflowWrap = "break-word";
    el.textContent = "";
    for (const seg of spellSegments(ta.value, issues)) {
      if (!seg.bad) { el.appendChild(doc.createTextNode(seg.text)); continue; }
      const w = doc.createElement("span");
      w.className = "gr-spelling";
      w.textContent = seg.text;
      el.appendChild(w);
    }
    // (a parent laid out so the copy's place is measured from elsewhere: moved by the difference)
    // (on screen, turned into the copy's own pixels: a comment's box is at the page's zoom, app.css #comments)
    const want = ta.getBoundingClientRect(), got = el.getBoundingClientRect();
    const k = zoomOf(got.width, s.width);
    const dx = want.left + ta.clientLeft * k - got.left, dy = want.top + ta.clientTop * k - got.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
      s.left = `${parseFloat(s.left) + dx / k}px`;
      s.top = `${parseFloat(s.top) + dy / k}px`;
    }
    el.scrollTop = ta.scrollTop;
    el.scrollLeft = ta.scrollLeft;
  }

  // The underlined word under the mouse (the right-click menu): {start, end} or null
  wordAt(x, y) {
    if (!this.el || this.el.style.display === "none") return null;
    const spans = [...this.el.children].filter((c) => c.className === "gr-spelling");
    const issues = [...this.issues].sort((a, b) => a.start - b.start);
    for (let k = 0; k < spans.length && k < issues.length; k++) {
      for (const r of spans[k].getClientRects ? spans[k].getClientRects() : [spans[k].getBoundingClientRect()]) {
        if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return issues[k];
      }
    }
    return null;
  }

  detach() {
    clearTimeout(this.timer);
    this.job?.cancel();
    const ta = this.ta;
    ta.removeEventListener("input", this.onInput);
    ta.removeEventListener("focus", this.onFocus);
    ta.removeEventListener("blur", this.onBlur);
    ta.removeEventListener("scroll", this.onScroll);
    this.el?.remove();
    delete ta.__spelling;
  }
}
