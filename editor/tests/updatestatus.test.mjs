// Updates, what's shown of them (updatestatus.js): the status bar's note for each state, the
// sentence in Settings ▸ Updates and Check for Updates…, its buttons, and What's new as HTML.
import { test } from "node:test";
import assert from "node:assert/strict";
import { chipText, describe, notesHTML, pending, since, viewButtons } from "../src/updatestatus.js";

const base = { kind: "installed", mode: "auto", channel: "stable", version: "0.2.0", busy: null, error: null, failed: null,
  update: null, staged: null, previous: null, skip: null, newest: null, installing: false, checked: null, log: null };
const v = { version: "0.2.1", notes: "- Faster pages", prerelease: false, env_changed: false, go_back: false };
const NOW = Date.UTC(2026, 11, 1, 12);

test("a downloaded update is ready: the note says it installs when prose quits (automatic) or waits (ask)", () => {
  const s = { ...base, staged: v, update: v };
  assert.equal(pending(s).kind, "ready");
  const [label, title] = chipText(pending(s), s);
  assert.equal(label, "prose 0.2.1 is ready");
  assert.match(title, /installs when you quit/);
  assert.match(chipText(pending({ ...s, mode: "ask" }), { ...s, mode: "ask" })[1], /Click to see what's new and install it/);
  assert.equal(describe(s), "prose 0.2.1 is ready: it installs when you quit prose, or restart now.");
});

test("with Ask me first a newer version shows as out; automatic shows nothing until it's downloaded", () => {
  assert.equal(pending({ ...base, mode: "ask", update: v }).kind, "available");
  assert.equal(chipText(pending({ ...base, mode: "ask", update: v }))[0], "prose 0.2.1 is out");
  assert.equal(pending({ ...base, update: v }), null);
});

test("a failed install shows until a newer version is downloaded; a go-back download isn't a note", () => {
  const failed = { version: "0.2.1", error: "conda wasn't found" };
  assert.equal(pending({ ...base, staged: v, failed }).kind, "failed");
  assert.equal(chipText(pending({ ...base, staged: v, failed }))[0], "The update didn't install");
  assert.equal(pending({ ...base, staged: { ...v, version: "0.2.2" }, failed }).kind, "ready");
  assert.equal(pending({ ...base, staged: { ...v, version: "0.1.9", go_back: true } }), null);
  assert.equal(pending({ ...base, staged: v, failed, installing: true }).kind, "ready");
});

test("only an installed copy updates itself: a checkout and a copy not made by the installer say so", () => {
  assert.equal(pending({ ...base, kind: "source", staged: v }), null);
  assert.match(describe({ kind: "source" }), /source folder.*git pull/);
  assert.match(describe({ kind: "other" }), /wasn't set up by its installer/);
  assert.deepEqual(viewButtons({ kind: "source" }), []);
});

test("where things stand, in a sentence", () => {
  assert.equal(describe({ ...base, busy: "checking" }), "Looking for a newer version…");
  assert.equal(describe({ ...base, busy: "downloading", update: v, progress: 0.42 }), "Downloading prose 0.2.1… 42%");
  assert.equal(describe({ ...base, mode: "ask", update: { ...v, prerelease: true } }), "prose 0.2.1 is out (a test version).");
  assert.equal(describe({ ...base, error: "GitHub couldn't be reached" }), "Couldn't look for updates: GitHub couldn't be reached.");
  assert.equal(describe({ ...base }), "You have prose 0.2.0. It hasn't looked for updates yet.");
  assert.equal(describe({ ...base, mode: "off" }), "You have prose 0.2.0. It doesn't look for updates.");
  assert.equal(describe({ ...base, checked: NOW / 1000 - 600, channel: "test" }, NOW), "You have prose 0.2.0, the newest, test versions included. Looked 10 min ago.");
  assert.equal(describe({ ...base, checked: NOW / 1000 - 60, skip: "0.2.1", newest: v }, NOW), "You have prose 0.2.0, the newest. Skipping 0.2.1. Looked 1 min ago.");
});

test("Settings ▸ Updates's buttons follow the state", () => {
  const labels = (s) => viewButtons(s).map((b) => b[0]);
  assert.deepEqual(labels(base), ["Check Now"]);
  assert.deepEqual(labels({ ...base, staged: v, update: v, previous: { version: "0.2.0" }, log: "/x/install.log" }),
    ["Check Now", "Restart Now", "Go Back to 0.2.0", "Show the Installer Log"]);
  assert.deepEqual(labels({ ...base, mode: "ask", update: v }), ["Check Now", "Update to 0.2.1"]);
  assert.deepEqual(labels({ ...base, skip: "0.2.1", newest: v }), ["Check Now", "Install 0.2.1 After All"]);
});

test("What's new: lists, headings and paragraphs, its text escaped", () => {
  assert.equal(notesHTML("## Fixed\n- A <b> tag\n- Two\n\nThanks."),
    '<p class="notes-heading">Fixed</p><ul class="release-notes"><li>A &lt;b&gt; tag</li><li>Two</li></ul><p>Thanks.</p>');
  assert.match(notesHTML(""), /No notes came with this version/);
});

test("since: minutes, hours, days", () => {
  assert.equal(since(null), "");
  assert.equal(since(NOW / 1000 - 10, NOW), "just now");
  assert.equal(since(NOW / 1000 - 3 * 3600, NOW), "3 h ago");
  assert.equal(since(NOW / 1000 - 3 * 86400, NOW), "3 days ago");
});
