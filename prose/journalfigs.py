"""Figures from mosaic in the journal's look. A figure placed from a mosaic export (main_figures_v1.pdf
beside main_figures_v1.mff, or an older main_figures_v1.mosaic) gets its panel labels as the journal
draws them when the manuscript switches journal: mosaic makes a copy beside them,
"main_figures_v1_cell.mff" (named like the document it's a copy of: "_cell.mosaic" for a .mosaic) and its PDF
(`mosaic export --journal`, mosaic's relabel.py), and the figure shows that copy's page. The
author's own files are never written over.

prose remembers each copy it made, and what from (journal_copies.json in prose's settings). A copy
nobody has changed since is made again when its mosaic document or the author's own export of it changes; a
copy changed since (in mosaic) is left as it is, and the author told."""
from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time

from . import constants
from .tools import HIDDEN

MOSAIC_EXT = constants.MOSAIC_EXTS   # (.mff, then the older .mosaic and .figasm: a figure's document is found by any)
_lock = threading.RLock()
_sigs: dict = {}        # (path, size, mtime) -> sha256: a big file read again only when it changes
_capable: dict = {}     # mosaic's command line -> whether it can relabel


def registry_path() -> str:
    return os.path.join(constants.SETTINGS_DIR, "journal_copies.json")


def _load() -> dict:
    try:
        with open(registry_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(reg: dict) -> None:
    path = registry_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(reg, fh, indent=1)
    os.replace(path + ".tmp", path)


def signature(path: str | None) -> str | None:
    """A file's sha256 (None if it isn't there)."""
    if not path:
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (os.path.abspath(path), st.st_size, st.st_mtime_ns)
    with _lock:
        if key not in _sigs:
            h = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            _sigs[key] = h.hexdigest()
        return _sigs[key]


def _env() -> dict:
    # (mosaic's own Python, not one prose's app set up)
    return {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONEXECUTABLE", "__PYVENV_LAUNCHER__")}


def find_mosaic() -> str | None:
    """mosaic's command line, one that can relabel (`export --journal`): PROSE_MOSAIC, else on the
    PATH, else in a conda environment."""
    from .tools import in_conda_envs
    found = [os.environ.get("PROSE_MOSAIC"), shutil.which("mosaic"), *in_conda_envs("mosaic")]
    for path in found:
        if path and os.path.isfile(path) and (os.name == "nt" or os.access(path, os.X_OK)):
            if path not in _capable:
                try:
                    out = subprocess.run([path, "export", "--help"], capture_output=True, text=True, timeout=60, env=_env(), **HIDDEN).stdout
                    _capable[path] = "--journal" in out
                except (OSError, subprocess.SubprocessError):
                    _capable[path] = False
            if _capable[path]:
                return path
    return None


def _run(mosaic: str, args: list[str], progress=None, timeout: float = 1800) -> dict:
    """`mosaic export … --json`, its report (stopped if the progress is cancelled)."""
    proc = subprocess.Popen([mosaic, "export", *args, "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=_env(), **HIDDEN)
    if progress is not None:
        progress.proc = proc
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise RuntimeError("mosaic took too long")
    finally:
        if progress is not None:
            progress.proc = None
    if progress is not None:
        progress.check()
    if proc.returncode != 0:
        lines = (err or out or "").strip().splitlines()
        raise RuntimeError(lines[-1] if lines else "mosaic couldn't export")
    return json.loads(out.strip().splitlines()[-1])


def source_of(original: str | None) -> str | None:
    """The mosaic document a figure file was exported from: beside it, with the same name (a journal
    copy prose made: the document it was made from). A figure placed from a mosaic document itself
    (mosaicdocs.py): that document."""
    if not original:
        return None
    if os.path.splitext(original)[1].lower() in MOSAIC_EXT:
        return original
    for rec in _load().values():
        if rec.get("pdf") == original and rec.get("source"):
            return rec["source"]
    stem = os.path.splitext(original)[0]
    return next((stem + ext for ext in MOSAIC_EXT if os.path.isfile(stem + ext)), None)


def copy_paths(source: str, key: str) -> tuple[str, str]:
    """A journal's copy of a mosaic document and its PDF: main_figures_v1_cell.mff, .pdf. The copy
    has its document's own extension (an older main_figures_v1.mosaic's is _cell.mosaic, as it
    always was), so copies made before .mff are still found, and an older mosaic can make it."""
    base, ext = os.path.splitext(source)
    ext = ext if ext.lower() in MOSAIC_EXT else constants.MOSAIC_EXT
    return f"{base}_{key}{ext}", f"{base}_{key}.pdf"


def state(source: str, key: str, original: str | None = None) -> str:
    """A journal's copy: "missing"; "current" (prose's, as it made it, from the files as they are);
    "stale" (prose's, untouched, but the mosaic document or the author's export of it has changed since);
    "edited" (changed since prose made it, or not prose's)."""
    copy, pdf = copy_paths(source, key)
    present = [p for p in (copy, pdf) if os.path.exists(p)]
    if not present:
        return "missing"
    rec = _load().get(copy)
    if not rec or any(signature(p) != rec.get("copy_sig" if p == copy else "pdf_sig") for p in present):
        return "edited"
    if len(present) < 2 or signature(source) != rec.get("source_sig") or \
            (original and rec.get("original") == original and signature(original) != rec.get("original_sig")):
        return "stale"
    return "current"


def shown_copy(source: str, key: str, original: str | None) -> str:
    """The file a figure shows for a journal's copy: the copy's PDF; the copy itself (main_figures_cell.mff)
    for a figure placed from its mosaic document, which follows the copy as it follows the document."""
    copy, pdf = copy_paths(source, key)
    return copy if original and os.path.splitext(original)[1].lower() in MOSAIC_EXT else pdf


def _record_of(reg: dict, shown: str | None) -> dict | None:
    return reg.get(shown) if shown in reg else next((r for r in reg.values() if r.get("pdf") == shown), None)


def stale_copies(figures: list[dict]) -> list[str]:
    """The figures (ids) showing a journal copy prose made, whose author has exported their own figure
    again since: the copy is to be made again (the editor checks re-exports; a mosaic document saved as it's
    edited isn't a reason on its own). A figure placed from its mosaic document: the document saved
    since, while the copy is as prose made it (one changed in mosaic since is left: edited_copies)."""
    reg, out = _load(), []
    for f in figures:
        shown = f.get("journalCopy")
        rec = _record_of(reg, shown)
        if rec and rec.get("original") == f.get("original") and signature(f.get("original")) not in (None, rec.get("original_sig")):
            if shown in reg and signature(shown) != rec.get("copy_sig"):
                continue
            out.append(f.get("id"))
    return out


def edited_copies(figures: list[dict]) -> list[dict]:
    """Figures placed from a mosaic document showing a journal's copy that was changed in mosaic since
    prose made it, while the document itself has been saved since too: the copy is left as it is, and
    the author told ([{"id", "copy", "sig" (the document's, now), "note"}])."""
    reg, out = _load(), []
    for f in figures:
        shown = f.get("journalCopy")
        rec = reg.get(shown) if shown else None
        if not rec or rec.get("original") != f.get("original") or signature(shown) == rec.get("copy_sig"):
            continue
        now = signature(f.get("original"))
        if now not in (None, rec.get("original_sig")):
            out.append({"id": f.get("id"), "copy": shown, "sig": now,
                        "note": f"{os.path.basename(shown)} was changed in mosaic after prose made it, so prose leaves it as it is, "
                                f"though {os.path.basename(f.get('original'))} has changed since. To have the change, delete "
                                f"{os.path.basename(shown)} and relabel, or make the change in the copy too."})
    return out


def _counts(mosaic: str, source: str, name: str, cache: dict) -> list[int]:
    key = (source, signature(source), name)
    if key not in cache:
        cache[key] = _run(mosaic, [source, "--journal", name, "--dry-run"])["labels"]
    return cache[key]


_COUNTS: dict = {}   # (source, its signature, journal) -> labels to change on each page


def label_states(figures: list[dict], key: str, name: str) -> dict:
    """For Check for Submission: each figure from mosaic ({"id", "original", "page", "journalCopy"}):
    {"id", "needs" (its page's labels aren't the journal's), "copy" (the journal's copy, if it's
    shown: its PDF), "state"}; and "mosaic": whether mosaic's command line was found."""
    mosaic = find_mosaic()
    out = {"mosaic": bool(mosaic), "figures": []}
    for f in figures:
        source = source_of(f.get("original"))
        if not source:
            continue
        item = {"id": f.get("id"), "source": source, "needs": None, "state": state(source, key, f.get("original")),
                "copy": shown_copy(source, key, f.get("original"))}
        if mosaic:
            try:
                counts = _counts(mosaic, source, name, _COUNTS)
                page = int(f.get("page") or 1)
                item["needs"] = 0 < page <= len(counts) and counts[page - 1] > 0
            except (RuntimeError, ValueError, OSError):
                pass
        out["figures"].append(item)
    return out


def prepare(figures: list[dict], key: str, name: str, progress=None) -> dict:
    """Each figure ({"id", "original", "page", "journalCopy"}) as it should show in the journal (key;
    name: the journal as mosaic calls it): from its own file, or from the journal's copy of its mosaic
    document, made (or made again) where needed. Returns {"figures": [{"id", "show" (the file to show),
    "journalCopy" (the copy's PDF, or ""; for a figure placed from its mosaic document, the copy itself),
    "pdf" (the copy's PDF, when it's shown)}], "made": [copies made], "notes": [what to tell the author]}."""
    out: dict = {"figures": [], "made": [], "notes": []}
    by_source: dict = {}
    loose = 0
    for f in figures:
        source = source_of(f.get("original"))
        if source:
            by_source.setdefault(source, []).append(f)
        elif f.get("original"):
            loose += 1
    if not by_source:
        return out
    mosaic = find_mosaic()
    if not mosaic:
        out["notes"].append("mosaic's command line wasn't found (or is older than its --journal option), so the figures "
                            "from mosaic keep their panel labels as they are.")
        return out
    steps = 2 * len(by_source)
    for i, (source, figs) in enumerate(sorted(by_source.items())):
        doc_name = os.path.basename(source)
        if progress is not None:
            progress.begin(f"Reading {doc_name}", 2 * i / steps, (2 * i + 1) / steps)
        original = figs[0].get("original")
        try:
            counts = _counts(mosaic, source, name, _COUNTS)
        except (RuntimeError, ValueError, OSError) as exc:
            out["notes"].append(f"mosaic couldn't read {doc_name} ({exc}), so its figures keep their labels.")
            continue
        from .workspace import measure
        try:
            pages = measure(original)["pages"] if original and original.lower().endswith(".pdf") and os.path.isfile(original) else len(counts)
        except Exception:   # noqa: BLE001 (a file pdfium can't read: left as it is)
            pages = len(counts)
        if pages != len(counts):
            out["notes"].append(f"{os.path.basename(original)} has {pages} page{'s' if pages != 1 else ''} but {doc_name} has "
                                f"{len(counts)}, so which page is which isn't certain: its figures keep their labels.")
            continue
        needs = {f.get("id"): 0 < int(f.get("page") or 1) <= len(counts) and counts[int(f.get("page") or 1) - 1] > 0 for f in figs}
        copy, pdf = copy_paths(source, key)
        if any(needs.values()):
            st = state(source, key, original)
            if st in ("missing", "stale"):
                if progress is not None:
                    progress.begin(f"Making {os.path.basename(pdf)}", (2 * i + 1) / steps, (2 * i + 2) / steps)
                    progress.part(0.0, drift_to=0.9)
                rep = _run(mosaic, [source, "--journal", name, "--copy", copy, "-o", os.path.splitext(pdf)[0], "-f", "pdf"], progress)
                with _lock:
                    reg = _load()
                    reg[copy] = {"source": source, "source_sig": signature(source), "original": original,
                                 "original_sig": signature(original), "pdf": pdf, "copy_sig": signature(copy),
                                 "pdf_sig": signature(pdf), "journal": key, "made": time.time()}
                    _save(reg)
                out["made"].append(os.path.basename(shown_copy(source, key, original)))
                out["notes"] += [f"mosaic: {w}" for w in rep.get("warnings") or []]
            elif st == "edited":
                rec = _load().get(copy)
                why = "was changed after prose made it" if rec else "wasn't made by prose"
                newer = bool(rec) and signature(source) != rec.get("source_sig")
                out["notes"].append(f"{os.path.basename(copy)} {why}, so prose left it as it is"
                                    + (f" ({doc_name} has changed since)." if newer else "."))
                if not os.path.isfile(shown_copy(source, key, original)):   # (a figure placed from the document draws the copy itself)
                    out["notes"].append(f"{os.path.basename(pdf)} isn't there: export it from mosaic, and its figures will show it.")
                    needs = {k: False for k in needs}
        for f in figs:
            shown = shown_copy(source, key, f.get("original"))
            show_copy = needs.get(f.get("id")) and os.path.isfile(shown)
            out["figures"].append({"id": f.get("id"), "show": shown if show_copy else original, "journalCopy": shown if show_copy else "",
                                   **({"pdf": pdf} if show_copy and os.path.isfile(pdf) else {})})
    if loose:
        out["notes"].append(f"{loose} figure{'s aren’t' if loose != 1 else ' isn’t'} from a mosaic document (no {constants.MOSAIC_EXT} or {constants.MOSAIC_LEGACY_EXTS[0]} beside "
                            f"{'their files' if loose != 1 else 'its file'}), so {'their' if loose != 1 else 'its'} labels stay as they are.")
    return out
