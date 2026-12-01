// Help ▸ Cite prose: the reference (APA) copied straight away and shown, with BibTeX and RIS to copy
// for a reference manager. prose writes them from its CITATION.cff (labapp's citation.py), so the
// version and date are this copy's; once Zenodo gives a release a DOI, it's in them too.
import { call } from "./rpc.js";
import { openDialog } from "./dialogs.js";
import { copyText as pageCopy } from "./resubmit.js";

// Text onto the clipboard: by prose itself where it can (a menu bar command isn't a click in the
// page, which the page's own way needs), else the page's own way (Windows, Linux)
export async function copyCitation(text, html = null) {
  try {
    if (await call("copy_text", text, html)) return true;
  } catch { /* the page's own way, below */ }
  return pageCopy(text);
}

export async function citeProse() {
  const c = await call("citation");
  const copied = await copyCitation(c.apa, c.apa_html);
  const body = document.createElement("div");
  body.className = "cite-prose";
  const p = (cls, text) => {
    const el = document.createElement("p");
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  };
  const ref = p("cite-ref");
  ref.innerHTML = c.apa_html;   // (escaped by citation.py: the title in italics)
  const status = p("note", copied ? "Copied. Paste it into your reference list." : "Select the reference and copy it (⌘C or Ctrl+C).");
  status.setAttribute("role", "status");
  const row = document.createElement("div");
  row.className = "cite-copy";
  const copyButton = (label, text, what, html = null) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.onclick = async () => {
      status.textContent = (await copyCitation(text, html)) ? `${what} copied.` : `Couldn’t copy the ${what.toLowerCase()}.`;
    };
    row.appendChild(b);
  };
  copyButton("Copy Reference", c.apa, "The reference", c.apa_html);
  copyButton("Copy BibTeX", c.bibtex, "BibTeX");
  copyButton("Copy RIS", c.ris, "RIS");
  const code = (label, text) => {
    const d = document.createElement("details");
    const s = document.createElement("summary");
    s.textContent = label;
    const pre = document.createElement("pre");
    pre.textContent = text;
    pre.style.whiteSpace = "pre-wrap";
    pre.style.userSelect = "text";
    d.append(s, pre);
    return d;
  };
  body.append(p("", `If ${c.title} helped you write your paper or thesis, please cite it (version ${c.version}):`), ref, status, row,
    code("BibTeX", c.bibtex), code("RIS", c.ris),
    p("note", "Reference managers take BibTeX or RIS: copy one, then in Zotero choose File ▸ Import from Clipboard."));
  return openDialog({ title: `Cite ${c.title}`, body, width: 520, buttons: [{ label: "Done", value: true, primary: true }] });
}
