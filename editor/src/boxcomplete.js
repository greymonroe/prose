// Tab completion in plain text boxes (a comment's reply box, a figure's alt text, the statements and
// the decision letter for Response to Reviewers): the same grey rest of the word as in the text
// (completion.js: the same words, the same "one clearly leads" rule, the same Complete Words switch).
// Tab takes it, Escape puts it away, any other key carries on; with nothing showing, Tab and Escape
// do what they always did in that box.
//
// A text box can't show grey text inside itself, so a see-through copy of the box lies over it: the
// same font, padding, width and wrapping, its text up to the cursor invisible, then the grey rest. It
// wraps at the box's edge as the word would once taken (a break allowed just before the grey, so the
// letters typed stay where they are). It's only offered with the cursor at the end of its line,
// where the grey covers nothing.
//
// Speed: a keystroke only hides the grey; the lookup runs just after it, as a job of its own (a new
// keystroke cancels it), and the copy is laid out only when there is something to show.
// (Browser-free: the tests give it a stand-in for the page.)
import { later, MIN_TYPED } from "./completion.js";

const WORD_CHAR = /[\p{L}'’-]/u;
// (keys that change nothing: the grey stays)
const MODIFIERS = new Set(["Shift", "Alt", "Meta", "Control", "CapsLock", "Fn", "Dead", "Process", "Unidentified"]);
// (the box's own look, copied onto the see-through copy)
export const COPIED = ["fontFamily", "fontSize", "fontWeight", "fontStyle", "fontVariant", "fontStretch", "fontKerning", "fontFeatureSettings",
  "lineHeight", "letterSpacing", "wordSpacing", "textIndent", "textTransform", "textAlign", "tabSize", "direction",
  "whiteSpace", "overflowWrap", "wordBreak", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"];

// The letters typed before the cursor in a box, if it's at the end of a word being typed and nothing
// but spaces follows on its line: { typed, at } (at: the cursor), or null
export function typedInBox(value, start, end = start) {
  if (start !== end || start == null) return null;
  const nl = value.indexOf("\n", start);
  const rest = value.slice(start, nl < 0 ? value.length : nl);
  if (rest.trim()) return null;   // (more on the line: the grey would cover it)
  if (start < value.length && WORD_CHAR.test(value[start])) return null;
  const m = /[\p{L}][\p{L}'’-]*$/u.exec(value.slice(Math.max(0, start - 60), start));
  if (!m || /['’-]$/.test(m[0]) || m[0].length < MIN_TYPED) return null;
  return { typed: m[0], at: start };
}

// Where the see-through copy goes, in its (and the box's) positioned parent: over the box's inside
// (its padding and text, not its border or scroll bar)
export function ghostBox(ta) {
  return { left: ta.offsetLeft + ta.clientLeft, top: ta.offsetTop + ta.clientTop, width: ta.clientWidth, height: ta.clientHeight };
}

// How much a zoom stretches the copy: its width on screen over the width it was given (1 when unknown)
export function zoomOf(screenW, cssW) {
  const w = parseFloat(cssW);
  return w > 0 && screenW > 0 ? screenW / w : 1;
}

// The copy laid over the box: its text to the cursor invisible, then the grey rest
export function layoutGhost(ta, el, before, rest, cs) {
  const s = el.style;
  for (const k of COPIED) s[k] = cs[k];
  const b = ghostBox(ta);
  Object.assign(s, { position: "absolute", left: `${b.left}px`, top: `${b.top}px`, width: `${b.width}px`, height: `${b.height}px`,
    boxSizing: "border-box", margin: "0", border: "0", overflow: "hidden", color: "transparent", background: "transparent",
    pointerEvents: "none", userSelect: "none", zIndex: "1", display: "block" });
  if (!s.whiteSpace || s.whiteSpace === "normal") s.whiteSpace = "pre-wrap";
  if (!s.overflowWrap || s.overflowWrap === "normal") s.overflowWrap = "break-word";
  el.textContent = "";
  el.appendChild(el.ownerDocument.createTextNode(before));
  el.appendChild(el.ownerDocument.createElement("wbr"));
  const g = el.ownerDocument.createElement("span");
  g.className = "completion-ghost";
  g.style.color = cs.color;
  g.textContent = rest;
  el.appendChild(g);
  el.scrollTop = ta.scrollTop;
  el.scrollLeft = ta.scrollLeft;
  return g;
}

// One box's completion. lookup(typed) -> {word, rest} | null (completion.js CompletionIndex);
// on() -> the Complete Words switch
export class BoxCompletion {
  constructor(ta, { lookup, on = () => true, stats = null, view = null } = {}) {
    this.ta = ta;
    this.lookup = lookup;
    this.on = on;
    this.stats = stats;
    this.win = view || ta.ownerDocument.defaultView;
    this.shown = null;   // {at, rest, word, len} while the grey shows
    this.el = null;
    this.job = null;
    this.onKey = (e) => this.keydown(e);
    this.onInput = (e) => this.input(e);
    this.onHide = () => this.hide();
    this.onScroll = () => { if (this.el && this.shown) { this.el.scrollTop = ta.scrollTop; this.el.scrollLeft = ta.scrollLeft; } };
    ta.addEventListener("keydown", this.onKey);
    ta.addEventListener("input", this.onInput);
    ta.addEventListener("blur", this.onHide);
    ta.addEventListener("mousedown", this.onHide);
    ta.addEventListener("scroll", this.onScroll);
    ta.__completion = this;
  }

  keydown(e) {
    if (!this.shown || e.isComposing) return;
    const plain = !e.shiftKey && !e.metaKey && !e.ctrlKey && !e.altKey;
    if (e.key === "Tab" && plain) {
      e.preventDefault();
      e.stopImmediatePropagation();
      this.accept();
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopImmediatePropagation();
      this.hide();
      return;
    }
    // (a letter: input() sees whether it's the grey's next one; anything else moves on or edits)
    if (MODIFIERS.has(e.key)) return;
    if (e.key.length > 1 || e.metaKey || e.ctrlKey) this.hide();
  }

  input(e) {
    if (this.accepting || e.isComposing) return;
    const ta = this.ta, s = this.shown;
    // (the grey's next letter typed: it stays, a letter shorter)
    if (s && s.rest.length > 1 && ta.selectionStart === ta.selectionEnd && ta.selectionStart === s.at + 1
      && ta.value.length === s.len + 1 && ta.value[s.at] === s.rest[0]) {
      this.show({ ...s, at: s.at + 1, rest: s.rest.slice(1) });
      return;
    }
    this.hide();
    // (typing: a lookup just after the keystroke)
    if (e.inputType && !e.inputType.startsWith("insert")) return;
    if (!this.on()) return;
    this.job = later(() => {
      this.job = null;
      if (this.shown || !ta.isConnected || ta.ownerDocument.activeElement !== ta) return;
      const t0 = this.stats ? performance.now() : 0;
      const t = typedInBox(ta.value, ta.selectionStart, ta.selectionEnd);
      const found = t && this.lookup(t.typed);
      if (found && found.rest) this.show({ at: t.at, rest: found.rest, word: found.word });
      if (this.stats) { this.stats.jobs += 1; this.stats.ms += performance.now() - t0; this.stats.shown += found ? 1 : 0; }
    });
  }

  // The grey shown: the see-through copy laid out over the box (made the first time)
  show(s) {
    const ta = this.ta;
    this.shown = { ...s, len: ta.value.length };
    if (!this.el) {
      this.el = ta.ownerDocument.createElement("div");
      this.el.className = "box-ghost";
      this.el.setAttribute("aria-hidden", "true");
      ta.parentNode.insertBefore(this.el, ta.nextSibling);
    }
    const cs = this.win.getComputedStyle(ta);
    layoutGhost(ta, this.el, ta.value.slice(0, s.at), s.rest, cs);
    // (a parent laid out so the copy's place is measured from elsewhere: moved by the difference)
    // (on screen, turned into the copy's own pixels: a comment's box is at the page's zoom, app.css #comments)
    const want = ta.getBoundingClientRect(), got = this.el.getBoundingClientRect();
    const k = zoomOf(got.width, this.el.style.width);
    const dx = want.left + ta.clientLeft * k - got.left, dy = want.top + ta.clientTop * k - got.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
      this.el.style.left = `${parseFloat(this.el.style.left) + dx / k}px`;
      this.el.style.top = `${parseFloat(this.el.style.top) + dy / k}px`;
    }
  }

  hide() {
    this.job?.cancel();
    this.job = null;
    if (!this.shown) return;
    this.shown = null;
    if (this.el) { this.el.style.display = "none"; this.el.textContent = ""; }
  }

  // Tab: the rest typed in, as typing (the box's own Undo takes it back); the cursor after it
  accept() {
    const s = this.shown, ta = this.ta;
    if (!s) return false;
    this.hide();
    this.accepting = true;
    try {
      ta.focus();
      ta.setSelectionRange(s.at, s.at);
      let done = false;
      try { done = !!ta.ownerDocument.execCommand && ta.ownerDocument.execCommand("insertText", false, s.rest) && ta.value.slice(s.at, s.at + s.rest.length) === s.rest; } catch { done = false; }
      if (!done) {
        ta.setRangeText(s.rest, s.at, s.at, "end");
        ta.dispatchEvent(new (this.win.InputEvent || this.win.Event)("input", { bubbles: true, inputType: "insertReplacementText", data: s.rest }));
      }
    } finally { this.accepting = false; }
    return true;
  }

  detach() {
    this.hide();
    const ta = this.ta;
    ta.removeEventListener("keydown", this.onKey);
    ta.removeEventListener("input", this.onInput);
    ta.removeEventListener("blur", this.onHide);
    ta.removeEventListener("mousedown", this.onHide);
    ta.removeEventListener("scroll", this.onScroll);
    this.el?.remove();
    delete ta.__completion;
  }
}
