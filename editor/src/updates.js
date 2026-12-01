// Updates: a note in the status bar when a new version is ready, Settings ▸ Updates, Check for
// Updates… (prose ▸ on a Mac, Help ▸ elsewhere), and What's new once after updating. Looking,
// downloading and installing happen in Python (prose/updates.py, the shared _labapp/updates.py);
// this asks how it's going. What it says is updatestatus.js's.

import { call } from "./rpc.js";
import { esc, message, openDialog } from "./dialogs.js";
import { MODES, chipText, describe, notesHTML, pending, viewButtons } from "./updatestatus.js";

export class Updates {
  constructor(app) {
    this.app = app;
    this.status = null;
    this.timer = null;
    this.view = null;           // Settings ▸ Updates's part that says how it's going, while it's open
    this.restartDelay = 1800;   // ms to read that prose closes and opens again (the self-test needs less)
  }

  // The status bar's note (shown only when there's something to do), and a look at how it's going
  init() {
    this.chip = document.createElement("button");
    this.chip.type = "button";
    this.chip.className = "update-chip";
    this.chip.hidden = true;
    this.chip.onclick = () => this.chipClicked();
    this.poll(true);
    setInterval(() => this.poll(), 30000);
    return this.chip;
  }

  async poll(first = false) {
    clearTimeout(this.timer);
    try { this.status = await call("update_status"); } catch { return this.status; }
    this.render();
    // (What's new once, in the window prose opened with)
    if (first && this.status.updated && this.app.info && this.app.info.firstWindow) this.updatedDialog(this.status.updated);
    if (this.status.busy) this.timer = setTimeout(() => this.poll(), 1000);   // (every second while it looks or downloads)
    return this.status;
  }

  render() {
    const p = pending(this.status);
    const [label, title] = chipText(p, this.status);
    if (this.chip) {
      this.chip.hidden = !p;
      this.chip.textContent = label;
      this.chip.title = title;
      this.chip.setAttribute("aria-label", title);
      this.chip.classList.toggle("warn", !!p && p.kind === "failed");
    }
    if (this.view && this.view.isConnected) this.renderView();
  }

  chipClicked() {
    const p = pending(this.status);
    if (!p) return null;
    return p.kind === "failed" ? this.failedDialog(p) : this.newVersionDialog(p);
  }

  // Check for Updates…: look now and say what there is
  async checkNow() {
    let s;
    try { s = this.status = await call("update_check"); } catch (e) { return message("Check for Updates", `Couldn't look for updates: ${e.message}.`); }
    this.render();
    const p = pending(s);
    if (p && (p.kind === "ready" || p.kind === "available")) return this.newVersionDialog(p);
    return message("Check for Updates", describe(s));
  }

  // Settings ▸ Updates: the setting and test versions (kept with the dialog's Save), and how it's
  // going with buttons that act straight away
  settingsHTML(prefs) {
    const s = this.status || {};
    const mode = prefs.updates || "auto";
    const choose = s.kind === "installed"
      ? `<label class="field">When a new version is out <select class="upd-mode">${MODES.map(([v, l]) => `<option value="${v}"${v === mode ? " selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label class="check"><input type="checkbox" class="upd-test" ${prefs.update_channel === "test" ? "checked" : ""}> Get test versions too: newer, but less tried.</label>` : "";
    return `<h3>Updates</h3>${choose}<div class="update-view"></div>`;
  }

  wireSettings(body) {
    this.view = body.querySelector(".update-view");
    this.viewKey = null;
    this.renderView();
    call("update_status").then((st) => { this.status = st; this.render(); }).catch(() => {});
  }

  fromSettings(body) {
    const mode = body.querySelector(".upd-mode"), test = body.querySelector(".upd-test");
    return mode ? { updates: mode.value, update_channel: test && test.checked ? "test" : "stable" } : {};
  }

  // After Settings is saved: a look straight away with the new setting (none when switched off)
  async settingsSaved(before, after) {
    this.view = null;
    if (before.updates === after.updates && before.update_channel === after.update_channel) return;
    try { this.status = await call(after.updates === "off" ? "update_status" : "update_check"); } catch { return; }
    this.render();
  }

  renderView() {
    const s = this.status || {};
    const said = describe(s), buttons = viewButtons(s);
    // (drawn again only when something changed, keeping the focus on the button it was on)
    const key = JSON.stringify([said, buttons]);
    if (key === this.viewKey && this.view.childElementCount) return;
    this.viewKey = key;
    const focused = this.view.contains(document.activeElement) ? document.activeElement.textContent : null;
    this.view.innerHTML = `<p class="muted update-status" role="status">${esc(said)}</p>`
      + (buttons.length ? `<p class="update-buttons">${buttons.map(([label, act]) => `<button type="button" data-act="${act}"${act === "restart" || act === "update" ? ' class="primary"' : ""}>${esc(label)}</button>`).join(" ")}</p>` : "");
    for (const b of this.view.querySelectorAll("button")) b.onclick = () => this.act(b.dataset.act);
    if (focused) [...this.view.querySelectorAll("button")].find((b) => b.textContent === focused)?.focus();
  }

  async act(what) {
    if (what === "check") {
      this.status = { ...(this.status || {}), busy: "checking" };
      this.renderView();
      try { this.status = await call("update_check"); } catch { /* said in the view on the next look */ }
      return this.render();
    }
    if (what === "restart" || what === "update") return this.install("update");
    if (what === "back") return this.goBack();
    if (what === "unskip") { this.status = await call("update_skip", null); return this.render(); }
    if (what === "log") return call("update_log").catch(() => {});
    return null;
  }

  // A new version: what's new, and installing it (Restart Now, or Update Now with Ask me first)
  async newVersionDialog(v) {
    const ready = v.kind === "ready";
    const hints = [
      v.prerelease ? "This is a test version: newer, but less tried." : "",
      v.env_changed ? "This update also brings new versions of the tools prose uses, so it takes a few minutes to install." : "",
      ready && this.status && this.status.mode === "auto" ? "If you don't restart now, it installs when you quit prose." : "",
    ].filter(Boolean).map((t) => `<p class="muted">${esc(t)}</p>`).join("");
    const choice = await openDialog({ title: `prose ${v.version}`, width: 520, body: `<div class="whats-new">${notesHTML(v.notes)}</div>${hints}`,
      buttons: [{ label: "Later", value: null }, { label: "Skip This Version", value: "skip" }, { label: ready ? "Restart Now" : "Update Now", value: "install", primary: true }] });
    if (choice === "install") return this.install("update");
    if (choice === "skip") {
      this.status = await call("update_skip", v.version);
      this.render();
      this.app.flash(`Skipping prose ${v.version}; a newer version will still come`);
    }
    return choice;
  }

  async goBack() {
    const prev = this.status && this.status.previous;
    if (!prev) return;
    const ok = await openDialog({ title: `Go back to prose ${prev.version}?`, width: 480,
      body: `<p>prose installs ${esc(prev.version)} instead of ${esc(this.status.version)} and opens again. Automatic updates skip ${esc(this.status.version)}; the version after it installs as usual.</p><p class="muted">Documents saved with ${esc(this.status.version)} may use things the older version doesn't know about.</p>`,
      buttons: [{ label: "Cancel", value: false }, { label: `Go Back to ${prev.version}`, value: true, primary: true }] });
    if (ok) await this.install("previous");
  }

  // Download what's to install (if it isn't yet), then close, install and open again. This
  // window's unsaved changes are saved first, or kept as a recovery copy; the other windows' are
  // kept as copies too (api.py update_restart). prose offers the copies back when it opens again.
  async install(which) {
    const app = this.app;
    if (app.dirty) {
      const choice = await openDialog({ title: "Unsaved changes", width: 480,
        body: `<p>“${esc(app.name)}” has unsaved changes.</p><p class="muted">Without saving, prose keeps a copy and offers it back when it opens again.</p>`,
        buttons: [{ label: "Cancel", value: null }, { label: "Restart Without Saving", value: "keep" }, { label: "Save and Restart", value: "save", primary: true }] });
      if (!choice) return false;
      if (choice === "save") {
        const saved = await app.save(false);
        if (!saved || app.dirty) return false;
      } else if (!(await app.writeRecovery())) {
        await message("Couldn't keep a copy", "prose couldn't keep a copy of the unsaved changes, so it didn't restart. Save the document, then try again.");
        return false;
      }
    }
    let dlg = null;
    const closed = openDialog({ title: "Updating prose", body: '<p class="update-progress" role="status">Downloading…</p>',
      buttons: [{ label: "Cancel", value: null }], onOpen: (d) => { dlg = d; } });
    const say = (text) => { if (dlg) dlg.querySelector(".update-progress").textContent = text; };
    let open = true;
    closed.then(() => { open = false; });
    try {
      const s = this.status || {};
      if (which === "previous" || !s.staged || s.staged.go_back) this.status = await call("update_get", which);
    } catch (e) {
      say(`It couldn't be downloaded: ${e.message}.`);
      return false;
    }
    if (!open) return false;   // (cancelled meanwhile)
    const staged = (this.status && this.status.staged) || {};
    say(`prose closes now and opens again when ${staged.version || "the new version"} is installed, `
      + (staged.env_changed ? "in a few minutes (the tools it uses are updated too)." : "in about a minute."));
    if (dlg) dlg.querySelector(".dialog-buttons button").textContent = "OK";
    await new Promise((r) => setTimeout(r, this.restartDelay));
    const ok = await call("update_restart").catch(() => false);
    if (!ok) say("There's nothing to install after all.");
    return ok;
  }

  async failedDialog(f) {
    const s = this.status || {};
    const again = s.tries < s.max_tries && s.mode === "auto" ? "prose tries again when you next quit it."
      : "prose won't try again by itself. If it keeps failing, report a problem (Help ▸ Report a Problem…) with the installer's log.";
    const choice = await openDialog({ title: "The update didn't install", width: 480,
      body: `<p>prose ${esc(f.version)} didn't install: ${esc(f.error)}.</p><p class="muted">${esc(again)}</p>`,
      buttons: [{ label: "Close", value: null }, { label: "Show the Log", value: "log" }, { label: "Try Again Now", value: "again", primary: true }] });
    if (choice === "log") call("update_log").catch(() => {});
    if (choice === "again") return this.install("update");
    return choice;
  }

  async updatedDialog(u) {
    const title = u.go_back ? `Back to prose ${u.version}` : `Updated to prose ${u.version}`;
    const body = u.go_back ? `<p>prose went back to ${esc(u.version)}. Automatic updates skip ${esc(u.from)}; the version after it installs as usual.</p>` : notesHTML(u.notes);
    await openDialog({ title, width: 520, body: `<div class="whats-new">${body}</div>` });
    call("update_seen").catch(() => {});
  }
}
