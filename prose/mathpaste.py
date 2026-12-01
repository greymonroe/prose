"""Equations pasted from Word and web pages, as LaTeX for prose's equations: Word puts each equation's
OMML in its clipboard HTML (in a comment, with a picture of it after), a web page MathML. pandoc reads
both: OMML inside a small Word file it's handed, MathML inside HTML."""
from __future__ import annotations

import html
import html.entities
import io
import json
import re
import zipfile

from . import pandoc_io

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TYPES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="xml" ContentType="application/xml"/>'
         '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
         '</Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>')


def _xml_entities(s: str) -> str:
    """HTML's named characters (&nbsp;, &minus;) as XML's numbered ones; XML's own five kept."""
    def one(m):
        name = m.group(1)
        if name in ("lt", "gt", "amp", "quot", "apos"):
            return m.group(0)
        cp = html.entities.name2codepoint.get(name)
        return f"&#{cp};" if cp else ""
    return re.sub(r"&([A-Za-z][A-Za-z0-9]*);", one, s)


def clean_omml(raw: str) -> str | None:
    """Word's clipboard OMML as a docx's: its HTML (spans, italics, paragraph tags) taken out, each
    run's text in m:t, HTML's characters as XML's. None when there's no equation in it."""
    m = re.search(r"<m:oMathPara\b[\s\S]*?</m:oMathPara>|<m:oMath\b[\s\S]*?</m:oMath>", raw or "")
    if not m:
        return None
    s = m.group(0)
    s = re.sub(r"<!\[[^\]]*\]>|<!--[\s\S]*?-->", "", s)
    s = re.sub(r"</?(?![mw]:)[A-Za-z][^>]*>", "", s)   # (HTML's own elements: their text stays)
    s = _xml_entities(s)

    def run(rm):
        inner = rm.group(2)
        if "<m:t" in inner:
            return rm.group(0)
        props = "".join(re.findall(r"<(?:m|w):rPr\b[\s\S]*?</(?:m|w):rPr>|<(?:m|w):rPr\b[^>]*/>", inner))
        text = re.sub(r"<(?:m|w):rPr\b[\s\S]*?</(?:m|w):rPr>|<(?:m|w):rPr\b[^>]*/>", "", inner)
        text = re.sub(r"<[^>]+>", "", text)
        return f'{rm.group(1)}{props}<m:t xml:space="preserve">{text}</m:t></m:r>'
    s = re.sub(r"(<m:r\b[^>]*>)([\s\S]*?)</m:r>", run, s)
    return s


def _docx(ommls: list[str]) -> bytes:
    body = "".join(f"<w:p>{o}</w:p>" for o in ommls)
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W_NS}" xmlns:m="{M_NS}">'
           f"<w:body>{body}</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", doc)
    return buf.getvalue()


def _maths(pd: dict) -> list[list[str]]:
    """Each paragraph's equations (TeX), in order."""
    out = []

    def walk(x, into):
        if isinstance(x, dict):
            if x.get("t") == "Math":
                into.append(x["c"][1])
                return
            for v in x.values():
                walk(v, into)
        elif isinstance(x, list):
            for v in x:
                walk(v, into)
    for b in pd.get("blocks", []):
        found: list[str] = []
        walk(b, found)
        out.append(found)
    return out


def _run_docx(ommls: list[str]) -> list[str | None]:
    import os
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".docx")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(_docx(ommls))
        pd = json.loads(pandoc_io.run(["-f", "docx", "-t", "json", path]).decode("utf-8"))
    finally:
        os.remove(path)
    paras = _maths(pd)
    return [(" ".join(p) if p else None) for p in paras] if len(paras) == len(ommls) else [None] * len(ommls)


def omml_to_tex(raws: list[str]) -> list[str | None]:
    """Word's equations (the OMML in its clipboard HTML) as TeX, None for one pandoc couldn't read."""
    cleaned = [clean_omml(r) for r in raws]
    ok = [c for c in cleaned if c]
    got: list[str | None] = []
    if ok:
        try:
            got = _run_docx(ok)
        except Exception:   # noqa: BLE001 (one bad equation: each on its own)
            got = []
            for c in ok:
                try:
                    got.extend(_run_docx([c]))
                except Exception:   # noqa: BLE001
                    got.append(None)
    it = iter(got)
    return [next(it, None) if c else None for c in cleaned]


def mathml_to_tex(items: list[str]) -> list[str | None]:
    """MathML (from a web page) as TeX."""
    out: list[str | None] = []
    for x in items:
        try:
            pd = json.loads(pandoc_io.run(["-f", "html", "-t", "json"], f"<p>{x}</p>").decode("utf-8"))
            found = [m for p in _maths(pd) for m in p]
            out.append(" ".join(found) if found else None)
        except Exception:   # noqa: BLE001
            out.append(None)
    return out
