// Find a Journal… (Layout ▸ Journal ▸ Find a Journal…, and the journal list's own button): every
// journal prose knows, your own, and the library's (journallibrary.py), found by name, ISSN or
// alias. A journal from the library is fetched the first time it's chosen (its checksum checked)
// and kept on this computer for prose and mosaic, so it works offline from then on.
//
// Badges: Verified (a maintainer checked it against the journal's guidelines), Community (shared
// by someone, passed every automatic check, not yet checked by a maintainer).

import { call } from "./rpc.js";
import { openDialog, message, esc } from "./dialogs.js";

export const BADGES = {
  verified: { label: "Verified", title: "A maintainer checked it against the journal's own guidelines" },
  community: { label: "Community", title: "Shared by someone; passed every automatic check, not yet checked by a maintainer" },
  unverified: { label: "Not checked", title: "Not checked against the journal's guidelines" },
};

export function badgeHtml(verified) {
  const b = BADGES[verified];
  return b ? `<span class="journal-badge journal-badge-${esc(verified)}" title="${esc(b.title)}" style="display:inline-block;font-size:10px;line-height:14px;padding:0 5px;margin-left:6px;border-radius:7px;vertical-align:1px;color:#fff;background:${verified === "verified" ? "#2e7d32" : "#8a8a8a"}">${esc(b.label)}</span>` : "";
}

const WHERE = { built_in: "on this computer", fetched: "on this computer (from the library)", mine: "one of your own", library: "from the library" };

export function resultRow(r) {
  const issn = r.issn && r.issn.length ? ` · ISSN ${r.issn.join(", ")}` : "";
  return `<label class="journal-row journal-find-row" data-id="${esc(r.id)}"><input type="radio" name="found" value="${esc(r.id)}">
    <span><b>${esc(r.name)}</b>${badgeHtml(r.verified)}<br><span class="note">${esc(r.publisher || r.group || "")}${esc(issn)} · ${esc(WHERE[r.where] || "")}${r.where === "library" && r.needs && r.needs.length ? ` · LaTeX needs its publisher’s files` : ""}</span></span></label>`;
}

// The journals every part of the editor reads, changed in place (as My Journals does)
export function tookJournals(app, journals) {
  if (!journals) return;
  for (const k of Object.keys(app.info.journals)) delete app.info.journals[k];
  Object.assign(app.info.journals, journals);
}

// A journal from Find's list made ready: its key, or null (said why)
export async function ready(app, r) {
  if (r.key && app.info.journals[r.key]) return r.key;
  let got;
  try {
    got = await call("use_library_journal", r.id, null);
  } catch (e) {
    await message(`${r.name} couldn't be fetched`, e.message);
    return null;
  }
  tookJournals(app, got.journals);
  if (got.notes && got.notes.length) await message(`About ${got.name}`, got.notes.join("\n\n"));
  app.flash(`${got.name} is on this computer now (${got.badge || "from the library"})`, 4000);
  return got.key;
}

// The dialog. Resolves to the chosen journal's key (fetched if it had to be), or null.
export async function findJournal(app, query = "") {
  const body = document.createElement("div");
  body.className = "journal-picker journal-find";
  body.innerHTML = `<input type="search" placeholder="Journal name, ISSN or abbreviation" autocomplete="off" value="${esc(query)}">
    <p class="note journal-find-where"></p><div class="journal-list journal-find-list"></div>`;
  const input = body.querySelector("input");
  const list = body.querySelector(".journal-find-list");
  const where = body.querySelector(".journal-find-where");
  let results = [];
  let seq = 0;
  const show = async (refresh) => {
    const mine = ++seq;
    let got;
    try { got = await call("find_journals", input.value, !!refresh); } catch (e) { where.textContent = e.message; return; }
    if (mine !== seq) return;
    results = got.results;
    where.textContent = got.offline ? `The library (${got.where}) can't be reached just now: searching what's known from its last list. A journal not on this computer yet needs a connection the first time.` : `Searching prose's journals, your own, and the library (${got.where}).`;
    list.innerHTML = results.length ? results.map(resultRow).join("") : (input.value.trim() ? `<p class="note">No journal matches “${esc(input.value.trim())}”. My Journals ▸ Add a Journal… sets one up.</p>` : "");
    const first = list.querySelector("input");
    if (first) first.checked = true;
  };
  input.addEventListener("input", () => show(false));
  const chosen = await openDialog({
    title: "Find a Journal", body, width: 560,
    buttons: [{ label: "Cancel", value: null }, { label: "Use This Journal", value: (dlg) => (dlg.querySelector("input[name=found]:checked") || {}).value || null, primary: true }],
    onOpen: () => { input.focus(); show(true); },
  });
  if (!chosen) return null;
  const r = results.find((x) => x.id === chosen);
  return r ? ready(app, r) : null;
}

// A document set for a journal this computer doesn't list yet (one from the library): fetched as it
// opens; offline, a bar says so and the document keeps the journal's id, so it switches back by
// itself once the journal is here.
export async function documentJournal(app, wanted, version) {
  let got;
  try { got = await call("document_journal", wanted, version || null); } catch (e) { got = { key: null, missing: e.message }; }
  if (got.key) {
    tookJournals(app, got.journals);
    delete app.settings.journalWanted;
    app.setJournal(got.key);
    app.settings.journalVersion = got.version;
    if (got.update) app.flash(`${app.journal().name} ${got.update} is in the library: Layout ▸ Journal ▸ Find a Journal… updates this document to it`, 6000);
    return got.key;
  }
  journalBar(`This document is set for ${app.settings.journalName || wanted}, which isn't on this computer yet. prose will get it when you're online. ${got.missing || ""}`);
  return null;
}

export function journalBar(text) {
  let bar = document.querySelector(".journal-bar");
  if (!bar) {
    bar = document.createElement("div");
    bar.className = "journal-bar";
    bar.setAttribute("role", "status");
    bar.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);top:96px;z-index:40;max-width:640px;padding:6px 30px 6px 12px;border-radius:6px;background:#fff6d6;color:#3d3300;border:1px solid #e3cf7a;font-size:12px;box-shadow:0 1px 4px rgba(0,0,0,.15)";
    document.body.appendChild(bar);
  }
  bar.innerHTML = `${esc(text)}<button type="button" aria-label="Close" style="position:absolute;right:6px;top:4px;border:0;background:none;cursor:pointer">×</button>`;
  bar.querySelector("button").onclick = () => bar.remove();
  return bar;
}
