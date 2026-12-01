// How long a document takes to open, in steps, kept in prose's log (Help ▸ Report a Problem
// takes the log along), so a slow open can be traced to the step that caused it. One line per
// document opened:
//
//   opened “sunflower_draft_v5” in 1.8 s (from launch): start 0.7, page 0.5, setup 0.3, read 0.1,
//   convert 0.0, editor 0.1, links 0.0, panels 0.0, shown 0.1; pages 1.8 s after; no stalls
//
// (the document's name in curly quotes: Help ▸ Report a Problem takes those out of the log)
//
// From launch (a document double-clicked, or prose started with it): from the moment the
// process started. Otherwise (File ▸ Open, Open Recent, a drop): from the moment it was asked for.
//   start   Python starting: from the process starting to prose's window being made
//   page    the window's page loading the editor's script
//   setup   the editor setting itself up (its settings, the ribbon, the menus) until it asks for
//           the document
//   read    the document read from its file (Python: unzipping, the figures copied)
//   convert its text made the editor's (pandoc's form into the editor's)
//   editor  the editor given the document (and its comments put back on their words)
//   links   figure mentions linked (figrefs.js), on open
//   panels  panel labels made live (panels.js), on open
//   shown   the rest, up to the window drawing the document: from then it can be typed in
//   pages   the typeset pages shown beside it, counted from when it could be typed in
//   stalls  the window (in front) not answering, so a key typed would wait, for over 0.1 s in the
//           first 10 seconds after it could be typed in: how many, the longest, when the last ended
//
// Every step is timed with performance.now() or Date.now() (epoch ms, which Python's
// time.time() shares, for the steps before the page): nothing is added to the open itself.

const WATCH_MS = 10000;
const focused = () => { try { return document.hasFocus() && !document.hidden; } catch { return false; } };
const hidden = () => { try { return document.hidden; } catch { return true; } };

export class OpenClock {
  constructor(say, { watchMs = WATCH_MS } = {}) {
    this.say = say;
    this.watchMs = watchMs;
    this.run = null;
  }

  // An open starting. For the document prose was started with: launch, Python's moments (epoch
  // ms: process, window), and started, when the editor's own start began
  begin(name, launch = null, started = null) {
    const now = Date.now();
    this.run = { name, at: now, steps: [], launch, last: now, done: false };
    if (launch && launch.process) {
      const made = launch.window || Math.round(performance.timeOrigin || now);
      const own = started || now;
      this.run.at = launch.process;
      this.run.steps.push(["start", made - launch.process], ["page", own - made], ["setup", now - own]);
    }
    return this.run;
  }

  // A step done: the time since the last one is put down to it
  mark(step) {
    const r = this.run;
    if (!r || r.done || r.usable) return;   // (another load after it was shown isn't this open's)
    const now = Date.now();
    r.steps.push([step, now - r.last]);
    r.last = now;
  }

  // The document drawn: what's left of the open is "shown", then wait for the pages
  shown() {
    const r = this.run;
    if (!r || r.done || r.usable) return;
    let once = false;
    const later = () => {
      if (once || this.run !== r) return;
      once = true;
      this.mark("shown");
      r.usable = Date.now();
      r.total = r.usable - r.at;
      this.watch(r);
      // (no pages to wait for (Draft view, pages failed): said without them after a minute)
      r.timer = setTimeout(() => this.pages(null), 60000);
      if (r.pagesAt) this.pages(r.pagesOk);   // (the pages came first)
    };
    // (the next frame drawn, and a turn after it so its painting is counted; a window that's
    // hidden or covered draws no frames: then as soon as the editor is free, 0.25 s on)
    if (!hidden()) requestAnimationFrame(() => setTimeout(later, 0));
    setTimeout(later, hidden() ? 0 : 250);
  }

  // The window answering or not, after the document could be typed in: a timer every 50 ms, and
  // how late each comes (a key typed then waits as long); for watchMs (10 seconds)
  watch(r) {
    r.stalls = [];
    r.watching = true;
    let prev = performance.now(), front = focused();
    const until = prev + this.watchMs;
    const tick = () => {
      const now = performance.now(), late = now - prev - 50, still = focused();
      // (only in the window in front: macOS slows the timers of one behind others to once a second)
      if (late > 100 && front && still) r.stalls.push({ ms: late, end: Date.now() - r.usable });
      prev = now;
      front = still;
      if (now < until && this.run === r) setTimeout(tick, 50);
      else { r.watching = false; if (r.pagesAt || r.pagesGone) this.pages(r.pagesOk); }
    };
    setTimeout(tick, 50);
  }

  // The typeset pages shown (ok false: they couldn't be made; null: none came): once the window
  // has been watched for stalls as well, the line is written
  pages(ok = true) {
    const r = this.run;
    if (!r || r.done) return null;
    if (!r.pagesAt && !r.pagesGone) {
      if (ok === null) r.pagesGone = true; else r.pagesAt = Date.now();
      r.pagesOk = ok;
    }
    if (!r.usable || r.watching) return null;
    r.done = true;
    clearTimeout(r.timer);
    const s = (ms) => (Math.max(0, ms) / 1000).toFixed(1);
    const steps = r.steps.map(([k, ms]) => `${k} ${s(ms)}`).join(", ");
    const wait = (r.pagesAt || Date.now()) - r.usable;
    ok = r.pagesOk;
    const after = ok === null ? "pages not typeset" : ok ? `pages ${s(wait)} s after` : `pages failed after ${s(wait)} s`;
    const st = r.stalls || [];
    const stalls = st.length ? `; ${st.length} stall${st.length === 1 ? "" : "s"}, longest ${s(Math.max(...st.map((x) => x.ms)))} s, the last over at ${s(st[st.length - 1].end)} s` : "; no stalls";
    const line = `opened “${r.name}” in ${s(r.total)} s${r.launch ? " (from launch)" : ""}: ${steps}; ${after}${stalls}`;
    r.line = line;
    try { this.say(line); } catch { /* the log is only a help */ }
    return line;
  }
}
