// Updates, what's shown of them: the status bar's note, the sentence saying where things stand,
// Settings ▸ Updates's buttons, What's new. Browser-free (the tests import it); the window's side is
// updates.js, and looking, downloading and installing are Python's (prose/updates.py).

import { esc } from "./dialogs.js";

export const MODES = [["auto", "Install it when prose quits"], ["ask", "Ask me first"], ["off", "Don't look for updates"]];

// What's new, as release notes are written: "- " lines a list, "#" lines headings, the rest paragraphs
export function notesHTML(text) {
  const out = [];
  let list = null;
  for (const raw of String(text || "").split(/\r?\n/)) {
    const line = raw.trim();
    if (/^[-*] /.test(line)) {
      if (!list) out.push(list = []);
      list.push(`<li>${esc(line.slice(2))}</li>`);
      continue;
    }
    list = null;
    if (line) out.push(/^#+ /.test(line) ? `<p class="notes-heading">${esc(line.replace(/^#+ /, ""))}</p>` : `<p>${esc(line)}</p>`);
  }
  const html = out.map((x) => (Array.isArray(x) ? `<ul class="release-notes">${x.join("")}</ul>` : x)).join("");
  return html || '<p class="muted">No notes came with this version.</p>';
}

// "just now", "5 min ago", "3 h ago", "2 days ago" (t: seconds, as Python keeps it)
export function since(t, now = Date.now()) {
  if (!t) return "";
  const min = Math.round((now / 1000 - t) / 60);
  return min < 1 ? "just now" : min < 60 ? `${min} min ago` : min < 60 * 36 ? `${Math.round(min / 60)} h ago` : `${Math.round(min / 60 / 24)} days ago`;
}

// What there is to do: the version ready to install, the newer one there is (Ask me first), or an
// install that failed; null when nothing
export function pending(s) {
  if (!s || s.kind !== "installed") return null;
  if (s.failed && !s.installing && (!s.staged || s.staged.version === s.failed.version)) return { kind: "failed", ...s.failed };
  if (s.staged && !s.staged.go_back) return { kind: "ready", ...s.staged };
  if (s.update && s.mode === "ask") return { kind: "available", ...s.update };
  return null;
}

// The status bar's note for it: [label, what a pointer resting on it says]
export function chipText(p, s) {
  if (!p) return ["", ""];
  if (p.kind === "ready") return [`prose ${p.version} is ready`, s && s.mode === "auto"
    ? `prose ${p.version} is downloaded and installs when you quit. Click to see what's new or restart now.`
    : `prose ${p.version} is downloaded. Click to see what's new and install it.`];
  if (p.kind === "available") return [`prose ${p.version} is out`, `prose ${p.version} is out. Click to see what's new and update.`];
  return ["The update didn't install", `prose ${p.version} didn't install: ${p.error}. Click for more.`];
}

// Where things stand, in a sentence
export function describe(s = {}, now = Date.now()) {
  if (s.kind === "source") return "This prose runs from its source folder, so it doesn't update itself (use git pull).";
  if (s.kind !== "installed") return "This copy of prose wasn't set up by its installer, so it can't update itself. Install the newest version once, and it will from then on.";
  if (s.installing) return "An update is installing.";
  if (s.busy === "checking") return "Looking for a newer version…";
  if (s.busy === "downloading") return `Downloading prose ${(s.update && s.update.version) || ""}… ${Math.round((s.progress || 0) * 100)}%`;
  if (s.failed && !(s.staged && s.staged.version !== s.failed.version)) return `prose ${s.failed.version} didn't install: ${s.failed.error}.`;
  if (s.staged && !s.staged.go_back) return `prose ${s.staged.version} is ready` + (s.mode === "auto" ? ": it installs when you quit prose, or restart now." : ".");
  if (s.update) return `prose ${s.update.version} is out${s.update.prerelease ? " (a test version)" : ""}.`;
  if (s.error) return `Couldn't look for updates: ${s.error}.`;
  const skipping = s.skip && s.newest && s.newest.version === s.skip ? ` Skipping ${s.skip}.` : "";
  if (!s.checked) return s.mode === "off" ? `You have prose ${s.version}. It doesn't look for updates.` : `You have prose ${s.version}. It hasn't looked for updates yet.`;
  return `You have prose ${s.version}, the newest${s.channel === "test" ? ", test versions included" : ""}.${skipping} Looked ${since(s.checked, now)}.`;
}

// Settings ▸ Updates's buttons for this state: [label, what it does]
export function viewButtons(s = {}) {
  if (s.kind !== "installed") return [];
  const out = [["Check Now", "check"]];
  const p = pending(s);
  if (p && p.kind === "ready") out.push(["Restart Now", "restart"]);
  if (p && p.kind === "available") out.push([`Update to ${p.version}`, "update"]);
  if (s.previous) out.push([`Go Back to ${s.previous.version}`, "back"]);
  if (s.skip && s.newest && s.newest.version === s.skip && !s.update) out.push([`Install ${s.skip} After All`, "unskip"]);
  if (s.log) out.push(["Show the Installer Log", "log"]);
  return out;
}
