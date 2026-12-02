"""Alt text from a figure's file: the description mosaic gives each page (the Page panel's
Description), which it writes into what it exports, for a figure placed from it (editor/src/figalt.js
puts it in the figure's alt text, unless you've written your own). Where it's read from, best first:

- the mosaic document beside the PDF (`mosaic info DOC --json`: each page's number and description),
  when the PDF has all of its pages (an export of only some can't be matched up by number);
- the PDF's own Subject, which mosaic fills in: a one-page figure's description, or a line
  "Page name: text" for each page described, matched to the PDF's pages when every page has one, or
  by a page's own name ("Page 3");
- an SVG's <desc> (mosaic writes role="img", <title> and <desc>);
- a mosaic document placed as a figure itself (mosaicdocs.py): `mosaic info` of it.

Each file is read again only when it changes."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading

from . import journalfigs
from .tools import HIDDEN

_cache: dict = {}
_guard = threading.Lock()


def _stat(path: str | None):
    try:
        st = os.stat(path)
        return (path, st.st_size, st.st_mtime_ns)
    except (OSError, TypeError):
        return None


def _pdf(path: str) -> tuple[int, str]:
    """A PDF's number of pages and its Subject."""
    from . import pdf
    return pdf.page_count(path), str(pdf.metadata(path).get("Subject") or "")


def from_subject(subject: str, pages: int) -> dict[int, str]:
    """Descriptions from a mosaic PDF's Subject, by page number."""
    s = (subject or "").strip()
    if not s:
        return {}
    if pages == 1:
        return {1: s}
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    pairs = [re.match(r"^(.+?):\s+(.+)$", ln) for ln in lines]
    if not all(pairs):
        return {}
    if len(pairs) == pages:   # (every page described: they're in order)
        return {i + 1: m.group(2).strip() for i, m in enumerate(pairs)}
    out = {}
    for m in pairs:
        k = re.fullmatch(r"Page (\d+)", m.group(1).strip())
        if k and 1 <= int(k.group(1)) <= pages:
            out[int(k.group(1))] = m.group(2).strip()
    return out


def from_mosaic(source: str, pages: int | None) -> dict[int, str]:
    """Descriptions from the mosaic document itself (`mosaic info --json`), by page number; none if
    mosaic isn't here, or the PDF doesn't have all the document's pages."""
    mosaic = journalfigs.find_mosaic()
    if not mosaic:
        return {}
    try:
        out = subprocess.run([mosaic, "info", source, "--json"], capture_output=True, text=True, timeout=60,
                             env=journalfigs._env(), **HIDDEN)
        info = json.loads(out.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    got = info.get("pages") or []
    if pages is not None and len(got) != pages:
        return {}
    return {int(p.get("number") or i + 1): str(p.get("alt") or "").strip() for i, p in enumerate(got) if str(p.get("alt") or "").strip()}


def from_svg(path: str) -> dict[int, str]:
    """An SVG's description (its <desc>, the first at the top)."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return {}
    for el in root:
        if str(el.tag).endswith("desc") and (el.text or "").strip():
            return {1: el.text.strip()}
    return {}


def alt_texts(path: str) -> dict[int, str]:
    """The descriptions of a figure file's pages, by page number ({} when it has none)."""
    if not path or not os.path.isfile(path):
        return {}
    ext = os.path.splitext(path)[1].lower()
    source = journalfigs.source_of(path) if ext == ".pdf" else None
    key = (_stat(path), _stat(source))
    with _guard:
        if key in _cache:
            return _cache[key]
    got: dict[int, str] = {}
    if ext == ".pdf":
        pages, subject = _pdf(path)
        if source:
            got = from_mosaic(source, pages)
        if not got:
            got = from_subject(subject, pages)
    elif ext == ".svg":
        got = from_svg(path)
    elif ext in journalfigs.MOSAIC_EXT:
        got = from_mosaic(path, None)
    with _guard:
        if len(_cache) > 500:
            _cache.clear()
        _cache[key] = got
    return got
