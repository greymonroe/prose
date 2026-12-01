// Making a journal of your own easily (journalcreate.py): My Journals ▸ Add a Journal… offers to start
// from the journal's reference style (found by name or ISSN in the list prose carries), to set it up
// from its author guidelines (read by prose's own rules, each value shown with the sentence it came
// from, kept, changed or skipped one by one), or the form as before; and a journal with its
// publisher's LaTeX class can have its Word layout measured from that class (with progress and Cancel).
// A "draft" is what the form shows, with the whole journal file beside it ({..., journal}).
import { call } from "./rpc.js";
import { openDialog, message, esc } from "./dialogs.js";

// Add a Journal…: how to start. Resolves to "style", "guidelines", "form" or null.
export function chooseHowToAdd() {
  const body = document.createElement("div");
  body.className = "journal-start";
  body.innerHTML = `
    <button type="button" class="journal-start-choice" data-v="style"><b>Start from a Journal’s Reference Style…</b>
      <span class="note">Find the journal by its name or ISSN among about 10,900 journals. prose fills in its name, ISSNs, reference style and whether citations are numbered or author and year.</span></button>
    <button type="button" class="journal-start-choice" data-v="guidelines"><b>Set Up from Author Guidelines…</b>
      <span class="note">Paste the guidelines’ web address or choose a page or PDF you saved. prose reads word limits, sections, statements and figure sizes, and shows the sentence each came from for you to check.</span></button>
    <button type="button" class="journal-start-choice" data-v="form"><b>Fill In the Form…</b>
      <span class="note">Type the journal’s page, figure sizes, reference style and sections yourself.</span></button>`;
  return openDialog({ title: "Add a journal", body, width: 520, buttons: [{ label: "Cancel", value: null }],
    onOpen: (dlg, finish) => body.addEventListener("click", (ev) => { const b = ev.target.closest("[data-v]"); if (b) finish(b.dataset.v); }) });
}

const styleRow = (s, i) => `<button type="button" class="journal-row journal-style-row" data-i="${i}"><span><b>${esc(s.title)}</b>
  <span class="note">${esc([s.issn && `ISSN ${s.issn}`, s.eissn && `online ${s.eissn}`, s.publisher, s.citations && `${s.citations} citations`].filter(Boolean).join(" · "))}</span></span></button>`;

// Start from a Journal's Reference Style…: search by name or ISSN, pick one. Resolves to a draft or null.
export async function findJournalStyle(initial = "") {
  const body = document.createElement("div");
  body.innerHTML = `<label>The journal’s name or ISSN <input type="search" name="q" value="${esc(initial)}" placeholder="Tree Genetics & Genomes, or 1614-2942" style="width:100%" autocomplete="off"></label>
    <div class="journal-list journal-styles" role="listbox"><p class="note">Type a few letters of the name, or the ISSN.</p></div>
    <p class="note">From the Citation Style Language list of reference styles (zotero.org/styles), carried by prose: no connection needed. Only the name, ISSNs, links and reference style come from there; you add the rest.</p>`;
  let found = [], pick = null;
  const list = body.querySelector(".journal-styles");
  const search = async () => {
    const q = body.querySelector("[name=q]").value.trim();
    if (!q) { found = []; list.innerHTML = `<p class="note">Type a few letters of the name, or the ISSN.</p>`; return; }
    try { found = await call("journal_styles_find", q); } catch (e) { list.innerHTML = `<p class="dialog-error">${esc(e.message)}</p>`; return; }
    list.innerHTML = found.length ? found.map(styleRow).join("") : `<p class="note">No journal by that name or ISSN in the list. Try fewer words, or Fill In the Form.</p>`;
  };
  let timer = null;
  const choice = await openDialog({ title: "Start from a journal’s reference style", body, width: 600,
    buttons: [{ label: "Cancel", value: null }],
    onOpen: (dlg, finish) => {
      const input = body.querySelector("[name=q]");
      input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(search, 150); });
      input.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); if (found[0]) { pick = found[0]; finish("pick"); } } });
      list.addEventListener("click", (ev) => { const b = ev.target.closest("[data-i]"); if (b) { pick = found[Number(b.dataset.i)]; finish("pick"); } });
      input.focus();
      if (initial) search();
    } });
  if (choice !== "pick" || !pick) return null;
  try { return await call("journal_style_start", pick.name); } catch (e) { await message("That journal couldn't be started", e.message); return null; }
}

// How a proposed value is shown and edited: numbers in a box, lists as text
const NUMBER = /^(limits\.|structure\.keywords\.min|structure\.running_title\.chars|figures\.depth_mm|figures\.pictures\.|figures\.text\.(min|max)_pt)/;
export function shown(p) {
  const v = p.value;
  if (p.field === "figures.types") return v.map((t) => `${t.name} ${t.width_mm} mm`).join("; ");
  if (p.field === "structure.sections" || p.field === "structure.statements") return v.map((x) => x.name).join(", ");
  if (Array.isArray(v)) return v.join(", ");
  if (v === true) return "yes";
  return String(v);
}

export function edited(p, text) {
  if (NUMBER.test(p.field)) { const n = Number(String(text).replace(/[, ]/g, "")); return Number.isFinite(n) && n > 0 ? n : null; }
  if (p.field === "figures.types") {
    const types = String(text).split(";").map((s) => s.trim()).filter(Boolean).map((s) => {
      const m = s.match(/^(.*?)\s*([\d.]+)\s*mm$/);
      return m ? { name: m[1].trim() || "Width", width_mm: Number(m[2]) } : null;
    });
    return types.every(Boolean) && types.length ? types : null;
  }
  if (p.field === "figures.export.formats" || p.field === "figures.text.fonts") {
    return String(text).split(",").map((s) => s.trim()).filter(Boolean).map((s) => (p.field.endsWith("formats") ? s.toLowerCase() : s));
  }
  if (p.field === "references.citations") return ["numeric", "author-date"].includes(text) ? text : p.value;
  return p.value;   // (sections and statements: kept or skipped as found)
}

// Set Up from Author Guidelines…: where to read them, then each value found to keep, change or skip.
// Resolves to a new draft (the given one with the values kept), or null.
export async function readGuidelines(draft = null) {
  const link = (draft && draft.journal && (draft.journal.guidelines || draft.journal.homepage)) || "";
  const where = document.createElement("div");
  where.innerHTML = `<p>prose reads the guidelines with its own rules, on this computer: nothing is sent to an AI service or anywhere else. Each value it finds is shown with the sentence it came from, for you to keep, change or skip.</p>
    <label>The author guidelines’ web address <input type="url" name="url" value="${esc(link)}" placeholder="https://…/author-guidelines" style="width:100%"></label>
    <p><button type="button" data-do="file">Choose a Saved Page or PDF…</button> <span class="note" data-show="file"></span></p>
    <p class="note">Many publishers turn away anything that isn’t a web browser. If prose can’t read the address, open it in your browser, choose File ▸ Save As (Web Page) or File ▸ Export as PDF, and choose the saved file here.</p>`;
  let file = null, got = null;
  const go = await openDialog({ title: "Set up from author guidelines", body: where, width: 580,
    buttons: [{ label: "Cancel", value: null }, { label: "Read", value: (dlg) => (file || dlg.querySelector("[name=url]").value.trim()), primary: true }],
    onOpen: () => where.querySelector("[data-do=file]").addEventListener("click", async () => {
      const path = await call("journal_guidelines_choose").catch(() => null);
      if (path) { file = path; where.querySelector("[data-show=file]").textContent = path.split(/[\\/]/).pop(); }
    }),
    validate: async (source) => {
      if (!source) return "Paste the guidelines’ web address, or choose a saved page or PDF.";
      try { got = await call("journal_guidelines_read", source); } catch (e) { return e.message; }
      return null;
    } });
  if (!go || !got) return null;
  if (!got.proposals.length) {
    await message("Nothing found to fill in", "prose read the page but found no word limits, sections, statements or figure sizes in it. Check it's the journal's author guidelines (some journals spread them over several pages: try each), or fill in the form yourself.");
    return null;
  }
  const review = document.createElement("div");
  review.className = "guideline-review";
  review.innerHTML = `<p>Found in ${esc(got.source.split(/[\\/]/).pop() || got.source)}. Untick what’s wrong, or change it; only what’s ticked goes into the journal. Check each against its sentence: the rules can misread a sentence written about another kind of article.</p>
    ${got.proposals.map((p, i) => `<div class="guideline-item" data-i="${i}">
      <label class="guideline-head"><input type="checkbox" checked> <b>${esc(p.label)}</b></label>
      <input type="text" class="guideline-value" value="${esc(shown(p))}" ${["structure.sections", "structure.statements"].includes(p.field) ? "readonly" : ""} aria-label="${esc(p.label)}">
      <blockquote class="guideline-quote">“${esc(p.evidence)}”</blockquote>
      ${p.others && p.others.length ? `<p class="note">Also found: ${p.others.map((o) => esc(shown({ ...p, value: o.value }))).join("; ")}</p>` : ""}
    </div>`).join("")}`;
  const kept = await openDialog({ title: "Check what prose found", body: review, width: 680,
    buttons: [{ label: "Cancel", value: null }, { label: "Use These", primary: true, value: (dlg) => [...dlg.querySelectorAll(".guideline-item")]
      .filter((el) => el.querySelector("input[type=checkbox]").checked)
      .map((el) => { const p = got.proposals[Number(el.dataset.i)]; return { ...p, value: edited(p, el.querySelector(".guideline-value").value) }; })
      .filter((p) => p.value !== null) }] });
  if (!kept) return null;
  try { return await call("journal_guidelines_apply", draft, kept, got.source); } catch (e) { await message("Those values couldn't be used", e.message); return null; }
}

// My Journals ▸ Measure Word Layout…: the sample set in the journal's publisher class and its printed
// page measured, with a progress bar and Cancel. Resolves to the result ({name, class, summary}) or null.
export async function measureLayout(journal) {
  const can = await call("my_journal_measure_check", journal.id);
  if (!can.ok) { await message("The Word layout can't be measured", can.why); return null; }
  const sure = await openDialog({ title: `Measure ${journal.name}’s Word layout?`, width: 520,
    body: `<p>prose sets its sample manuscript in the publisher’s class (${esc(can.class)}) with LaTeX, measures the printed page (paper, margins, columns, fonts, sizes and spacing of each style) and keeps it with the journal, so File ▸ Export ▸ Word imitates it.</p>
      <p class="note">It takes a minute or two. Your documents aren’t touched.</p>`,
    buttons: [{ label: "Cancel", value: false }, { label: "Measure", value: true, primary: true }] });
  if (!sure) return null;
  const job = await call("my_journal_measure_start", journal.id);
  const body = document.createElement("div");
  body.innerHTML = `<p class="measure-step">Starting…</p><progress class="measure-bar" max="1" value="0" style="width:100%"></progress>`;
  let result = null, error = null, cancelled = false;
  await openDialog({ title: `Measuring ${journal.name}’s Word layout`, body, width: 480,
    buttons: [{ label: "Cancel", value: "cancel" }],
    onOpen: (dlg, finish) => {
      const btn = dlg.querySelector(".dialog-buttons button");
      btn.addEventListener("click", () => { cancelled = true; call("export_cancel", job.job).catch(() => {}); }, { capture: true });
      (async () => {
        for (;;) {
          let st;
          try { st = await call("export_status", job.job); } catch (e) { st = { done: true, error: e.message }; }
          if (st.done) { result = st.result; error = st.error; cancelled = cancelled || st.cancelled; finish("done"); return; }
          body.querySelector(".measure-step").textContent = `${st.step || "Working"}…`;
          body.querySelector(".measure-bar").value = st.fraction || 0;
          await new Promise((r) => setTimeout(r, 300));
        }
      })();
    } });
  if (cancelled && !result) return null;
  if (error) { await message("The Word layout couldn't be measured", error); return null; }
  return result;
}

// The form's line about a draft: where its values came from, in a sentence
export function draftNote(j) {
  const bits = [];
  if (j.issn && (j.issn.print || j.issn.online)) bits.push(`ISSN ${[j.issn.print, j.issn.online].filter(Boolean).join(", ")}`);
  if (j.references && j.references.csl) bits.push(`reference style ${j.references.csl}${j.references.citations ? ` (${j.references.citations === "numeric" ? "numbered" : j.references.citations === "author-date" ? "author and year" : j.references.citations})` : ""}`);
  const read = j.evidence && j.evidence.guidelines_read;
  if (read) bits.push(`${read.fields.length} value${read.fields.length === 1 ? "" : "s"} from its author guidelines`);
  return bits.length ? `Started with ${bits.join("; ")}. Add what's missing (figure sizes are needed), then Save.` : "";
}
