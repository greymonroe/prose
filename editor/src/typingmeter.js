// How long typing takes, measured as it's really done and kept in the log (Help ▸ Report a
// Problem takes the log along), so slow typing can be traced to what caused it.
//
// For each key that changes the text: the time from the key going down to the next frame the
// window draws (what the typist sees as the delay). Every minute in which there was typing, one
// line goes to the log if it was slow (a median over 30 ms or one key in twenty over 100 ms):
//
//   typing: 212 keys, median 41 ms, p95 180 ms, worst 950 ms; slow: renderNow 64 ms ×12, place 31 ms ×9
//
// "slow" lists the editor's own jobs that took over 25 ms in that minute (the pages being asked
// for, the comments being placed, a recovery copy written…), the longest first.

const SLOW_JOB = 25;      // ms: a job of the editor's worth naming
const REPORT_EVERY = 60000;
const JOBS = ["renderNow", "writeRecovery", "checkIssues", "refreshBibliography", "refreshCitationTexts", "countsNow", "updateStatus", "pandocOpts"];

export function installTypingMeter(app, say) {
  const view = app.view;
  if (!view || app.typingMeter) return null;
  const keys = [];            // (each key's delay, this minute)
  const jobs = new Map();     // name -> {n, worst}
  const note = (name, ms) => {
    if (ms < SLOW_JOB) return;
    const j = jobs.get(name) || { n: 0, worst: 0 };
    j.n += 1;
    j.worst = Math.max(j.worst, ms);
    jobs.set(name, j);
  };
  const timed = (obj, name, label = name) => {
    const fn = obj && obj[name];
    if (typeof fn !== "function") return;
    obj[name] = function timedJob(...args) {
      const t = performance.now();
      try { return fn.apply(this, args); } finally { note(label, performance.now() - t); }
    };
  };
  for (const name of JOBS) timed(app, name);
  timed(app.comments, "place");
  timed(app.comments, "render", "comments");
  timed(app.navigation, "update", "navigation");
  timed(app.ribbon, "refresh", "ribbon");

  let pending = null;
  view.dom.addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.key.length > 1 && !["Backspace", "Delete", "Enter"].includes(e.key)) return;
    if (pending !== null) return;   // (a key held or typed before the last one showed: one delay for both)
    pending = performance.now();
    requestAnimationFrame(() => {
      // (the frame after the editor has taken the key: what's on screen now has it)
      requestAnimationFrame(() => { if (pending !== null) { keys.push(performance.now() - pending); pending = null; } });
    });
  }, true);

  const report = () => {
    if (keys.length >= 20) {
      const s = [...keys].sort((a, b) => a - b);
      const med = s[Math.floor(s.length / 2)], p95 = s[Math.floor(s.length * 0.95)], worst = s[s.length - 1];
      if (med > 30 || p95 > 100) {
        const slow = [...jobs.entries()].sort((a, b) => b[1].worst - a[1].worst).slice(0, 6)
          .map(([name, j]) => `${name} ${Math.round(j.worst)} ms ×${j.n}`).join(", ");
        say(`typing: ${s.length} keys, median ${Math.round(med)} ms, p95 ${Math.round(p95)} ms, worst ${Math.round(worst)} ms${slow ? `; slow: ${slow}` : ""}`);
      }
    }
    keys.length = 0;
    jobs.clear();
  };
  const timer = setInterval(report, REPORT_EVERY);
  app.typingMeter = { keys, jobs, report, stop: () => clearInterval(timer) };
  return app.typingMeter;
}
