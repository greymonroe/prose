"""Making a journal of your own easily (Layout ▸ Journal ▸ My Journals ▸ Add a Journal…).

Three helps beside the form (myjournals.py keeps the journal once it's saved):

- **Start from a journal's reference style**: the Citation Style Language list shipped with the app
  (_labapp/cslindex.py: about 10,900 journals by name and ISSN) finds the journal, and its style
  starts a journal file (name, ISSNs, publisher, guidelines link, reference style, numbered or
  author-and-year citations: journalfile.starter). Nothing is downloaded until the journal is saved
  (its reference style, as for any journal of your own).
- **Set up from author guidelines**: the guidelines' web address or a page or PDF saved from the
  browser is read by rules (_labapp/guidelines.py: no AI service, nothing sent anywhere); each
  value found comes with the sentence it was read from, and the person keeps, changes or skips each
  before it goes into the form.
- **Measure the Word layout**: for a journal of your own with its publisher's LaTeX class, the
  sample manuscript is set in the class with Tectonic and its printed page measured
  (layoutmeasure.py), and written into the journal's file as word.layout, so Word export imitates it.

A "draft" passed between the dialogs is what the form shows (journalfile.legacy_view: name, figure
sizes, "manuscript") with the whole journal file beside it ("journal"), as an entry of the shared
list is kept.
"""
from __future__ import annotations

import copy
import os
import shutil
import tempfile

from ._labapp import cslindex
from ._labapp import guidelines as _guide
from ._labapp import journalfile as _files


# Start from a reference style ----------------------------------------------------------------------

def find_styles(query: str, limit: int = 30) -> list[dict]:
    """Journals in the reference styles' list for a name or ISSN: [{"name" (the style's), "title",
    "issn", "eissn", "citations" (in words), "publisher", "guidelines"}]."""
    out = []
    for e in cslindex.search(query or "", limit):
        s = _files.starter(e)
        out.append({"name": e["name"], "title": s["name"], "issn": e.get("issn") or "", "eissn": e.get("eissn") or "",
                    "citations": CITATIONS.get(e.get("citations") or "", ""), "publisher": e.get("publisher") or "",
                    "guidelines": s.get("guidelines") or s.get("homepage") or ""})
    return out


CITATIONS = {"numeric": "numbered", "author-date": "author and year", "note": "footnotes", "label": "labels", "author": "author names"}


def draft_of(journal: dict) -> dict:
    """What the Add a Journal form shows for a journal file, with the file beside it."""
    j = copy.deepcopy(journal)
    view = _files.legacy_view(j)
    view.pop("id", None)   # (a new journal: its id comes from the name it's saved under)
    _style_guess(j, view)
    return {**view, "journal": j}


def _style_guess(j: dict, view: dict) -> None:
    """No reference style yet (read from guidelines only): the form's guess from the name, as for a
    journal typed in by hand, rather than "a file you chose"."""
    ref = j.get("references") or {}
    if not (ref.get("csl") or ref.get("csl_text") or ref.get("file")):
        from .myjournals import csl_name
        view["manuscript"]["csl"] = {"name": csl_name(j["name"])}


def start_from_style(name: str) -> dict:
    """A draft journal from a reference style in the list, by the style's name: draft_of(starter)."""
    e = cslindex.find(name)
    if e is None:
        raise ValueError(f"There's no reference style called “{name}” in the list.")
    return draft_of(_files.starter(e))


# Set up from author guidelines ----------------------------------------------------------------------

def read_guidelines(source: str) -> dict:
    """The guidelines read from a web address (fetched now: the person asked) or a saved page or PDF:
    {"source", "chars" (how much text was read), "proposals": [{"field", "label", "value",
    "evidence", "others"}]}. ValueError/OSError say why not, in words."""
    source = (source or "").strip()
    if not source:
        raise ValueError("Paste the guidelines' web address, or choose a page or PDF saved from your browser.")
    if source.lower().startswith(("http://", "https://")):
        from . import __version__
        data, where = _guide.fetch(source, user_agent=f"Mozilla/5.0 (Macintosh) prose/{__version__}")
    else:
        path = os.path.expanduser(source)
        if not os.path.isfile(path):
            raise ValueError("That file isn't there any more; choose it again.")
        if os.path.getsize(path) > _guide.MAX_BYTES:
            raise ValueError("That file is larger than 8 MB; save only the guidelines' page.")
        with open(path, "rb") as fh:
            data = fh.read()
        where = path
    try:
        text = _guide.text_of(data, where, pages_of=_pdf_pages)
    except Exception as exc:   # noqa: BLE001 (a PDF that can't be read: said in words)
        raise ValueError(f"prose couldn't read the text of that file ({exc}).") from None
    if len(text.strip()) < 200:
        raise ValueError("That page has almost no text prose can read (some sites show their guidelines only to a browser). "
                         "Open it in your browser, save it as a PDF or Web Page, and choose the saved file.")
    return {"source": where if where.startswith(("http://", "https://")) else source, "chars": len(text),
            "proposals": _guide.extract(text)}


def _pdf_pages(data: bytes) -> list[str]:
    """A PDF's pages' text through prose's PDF helper (pdf.py: PDFium is used from one place only)."""
    from . import pdf
    fd, path = tempfile.mkstemp(suffix=".pdf", prefix="prose-guidelines-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        sizes = pdf.sizes(path)
        got = pdf.text_bounded(path, {i + 1: (0.0, 0.0, w, h) for i, (w, h) in enumerate(sizes)})
        return [got.get(i + 1, "") for i in range(len(sizes))]
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def apply_guidelines(draft: dict | None, accepted: list, source: str = "") -> dict:
    """The draft (or a new journal file) with the values the person kept: a new draft."""
    base = (draft or {}).get("journal") if isinstance((draft or {}).get("journal"), dict) else None
    if base is None:
        name = " ".join(str((draft or {}).get("name") or "").split()) or "New journal"
        base = {"format": _files.FORMAT, "id": _files.slug(name), "name": name}
    clean = []
    for p in accepted or []:
        if isinstance(p, dict) and p.get("field") in _guide.LABELS and "value" in p:
            clean.append({"field": p["field"], "value": p["value"], "evidence": str(p.get("evidence") or ""),
                          **({"each": p["each"]} if isinstance(p.get("each"), dict) else {})})
    j = _guide.apply(base, clean, source=source or None)
    return draft_of(j) if _files.validate(j)[0] == [] else _draft_unchecked(j)


def _draft_unchecked(j: dict) -> dict:
    """A draft whose figure sizes are still to be filled in (the form asks for them)."""
    fig = j.get("figures") or {}
    view = {"name": j["name"], "depth_mm": fig.get("depth_mm"), "types": copy.deepcopy(fig.get("types") or []),
            "note": fig.get("note", ""), "source": fig.get("source") or "added by you", "user": True,
            "manuscript": _files.form_of(j), **_files.rules_of(j)}
    _style_guess(j, view)
    return {**view, "journal": j}


def journal_draft(ident: str) -> dict:
    """One of your own journals as a draft, to read its guidelines into it (Edit ▸ Read the Author Guidelines…)."""
    from . import myjournals
    e = next((e for e in myjournals.entries() if e["id"] == ident), None)
    if e is None:
        raise ValueError("There's no such journal.")
    d = draft_of(myjournals.journal_of(e))
    d["id"] = ident
    return d


# Measure the Word layout ------------------------------------------------------------------------------

def can_measure(ident: str) -> dict:
    """Whether a journal of your own's Word layout can be measured here: {"ok", "why", "class"}."""
    from . import myjournals
    from .tools import tool
    e = next((e for e in myjournals.entries() if e["id"] == ident), None)
    if e is None:
        return {"ok": False, "why": "There's no such journal.", "class": None}
    lx = (myjournals.journal_of(e).get("latex") or {})
    if not lx.get("class"):
        return {"ok": False, "why": "Its Word layout is measured from the publisher's LaTeX class, and this journal uses prose's "
                                    "standard article. Edit it and add the publisher's LaTeX package first.", "class": None}
    if not tool("tectonic"):
        return {"ok": False, "why": "Measuring needs Tectonic, the LaTeX program prose uses for LaTeX export, and it isn't "
                                    "installed here. Install prose's full environment (the installer does), then try again.",
                "class": lx["class"]}
    d = myjournals.folder(ident)
    missing = [f for f in (lx.get("files") or {}) if not os.path.isfile(os.path.join(d, f))]
    if missing:
        return {"ok": False, "why": f"The publisher's files aren't all here ({', '.join(missing[:4])}). Edit the journal and choose "
                                    "the publisher's LaTeX package again.", "class": lx["class"]}
    return {"ok": True, "why": "", "class": lx["class"]}


def measure_layout(ident: str, progress) -> dict:
    """Set prose's sample in a journal of your own's publisher class, measure the printed page and
    keep it as the journal's word.layout. progress: exporting.Progress (its Cancel stops it).
    {"name", "class", "summary"}. Nothing in your documents is touched: the sample is set in a
    scratch folder that's removed afterwards.

    The work runs in a process of its own (python -m prose.layoutmeasure --own ID): measuring reads
    the PDF with PDFium directly, which prose otherwise uses only through its PDF helper, and a
    process of its own can be stopped at once by Cancel."""
    import json
    import queue
    import signal
    import subprocess
    import sys
    import threading
    from . import journals
    from .tools import HIDDEN
    can = can_measure(ident)
    if not can["ok"]:
        raise ValueError(can["why"])
    progress.begin(f"Setting the sample in {can['class']}", 0.0, 1.0)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = {**os.environ, "PYTHONPATH": here + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")}
    extra = {"start_new_session": True} if os.name != "nt" else {}
    proc = subprocess.Popen([sys.executable, "-m", "prose.layoutmeasure", "--own", ident], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, env=env, cwd=here, **HIDDEN, **extra)
    lines: queue.Queue = queue.Queue()

    def read():
        for ln in proc.stdout:
            lines.put(ln.rstrip("\n"))
        lines.put(None)
    threading.Thread(target=read, daemon=True).start()
    result, said = None, []
    while True:
        if progress.cancelled:
            try:
                os.killpg(proc.pid, signal.SIGTERM) if extra else proc.terminate()
            except OSError:
                pass
            proc.wait()
            progress.check()
        try:
            ln = lines.get(timeout=0.2)
        except queue.Empty:
            continue
        if ln is None:
            break
        if ln.startswith("STEP "):
            f, _, step = ln[5:].partition(" ")
            progress.part(float(f), drift_to=min(1.0, float(f) + 0.3), step=step)
        elif ln.startswith("RESULT "):
            result = json.loads(ln[7:])
        else:
            said.append(ln)
    proc.wait()
    progress.check()
    if proc.returncode != 0 or result is None:
        why = next((ln[6:] for ln in reversed(said) if ln.startswith("ERROR ")), "") or "\n".join(said[-6:])
        raise ValueError(f"The Word layout couldn't be measured: {why or 'LaTeX stopped.'}")
    journals.refresh_user()
    return result


def measure_own(ident: str, say=print) -> dict:
    """The measuring itself (run by python -m prose.layoutmeasure --own ID, in a process of its own):
    each step said as "STEP <fraction> <words>"."""
    from . import journals, myjournals
    from . import layoutmeasure as lm
    from ._labapp import journals as _table
    from .workspace import Workspace
    can = can_measure(ident)
    if not can["ok"]:
        raise ValueError(can["why"])
    key = myjournals.PREFIX + ident
    journals.refresh_user()
    work = tempfile.mkdtemp(prefix="prose-measure-")
    ws = Workspace()
    try:
        say(f"STEP 0.02 Making the sample's figures")
        lm.figure_pdf(os.path.join(ws.assets, "fig1.pdf"), 80, 60)
        lm.figure_pdf(os.path.join(ws.assets, "fig2.pdf"), 160, 90)
        say(f"STEP 0.05 Setting the sample in {can['class']}")
        pdf = lm.compile_journal(key, ws, work)
        say("STEP 0.45 Reading the printed page")
        measured = lm.measure(pdf)
        say("STEP 0.5 Setting the submission version")
        sub = lm.measure(lm.compile_journal(key, ws, work, submission=True))
        say("STEP 0.9 Keeping the layout")
        layout = lm.entry_for(key, measured, sub)
        layout["measured_from"] = layout["measured_from"].replace("(tools/measure_journal_layout.py)", "(My Journals ▸ Measure Word Layout)")
        kept = []
        for e in myjournals.entries():
            if e["id"] == ident:
                j = copy.deepcopy(myjournals.journal_of(e))
                j.setdefault("word", {})["layout"] = layout
                e = {**e, "journal": j}
            kept.append(e)
        _table.write_user(myjournals.user_file(), kept)
        name = next(e["name"] for e in kept if e["id"] == ident)
        return {"name": name, "class": can["class"], "summary": summary(layout)}
    finally:
        try:
            ws.close()
        except Exception:   # noqa: BLE001
            pass
        shutil.rmtree(work, ignore_errors=True)


def summary(layout: dict | None) -> str:
    """A measured layout in a few words: "A4, two columns, Times New Roman 10 pt"."""
    if not layout:
        return ""
    page = layout.get("page") or {}
    w, h = page.get("width_mm"), page.get("height_mm")
    paper = "A4" if w and abs(w - 210) < 2 and h and abs(h - 297) < 2 else "US Letter" if w and abs(w - 215.9) < 2 else \
        (f"{w:g} × {h:g} mm" if w and h else "")
    cols = (layout.get("columns") or {}).get("count") or 1
    body = layout.get("body") or {}
    parts = [paper, "one column" if cols == 1 else f"{cols} columns"]
    if body.get("font"):
        parts.append(f"{body['font']} {body.get('size', ''):g} pt" if isinstance(body.get("size"), (int, float)) else body["font"])
    return ", ".join(p for p in parts if p)
