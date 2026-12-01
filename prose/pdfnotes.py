"""An annotated PDF brought back in (Review ▸ Annotated PDF…): a co-author's notes on a PDF of the
document read with their author, date and the words they're on (and around them), for the editor to
place (editor/src/pdfnotes.js):

- sticky notes, highlights and underlines with a note, text boxes: comments (a reply, its thread's)
- strike-throughs: deletions; insertion marks with text: insertions; Acrobat's Replace Text (the two
  together): both, as tracked changes by the annotator
- handwriting: its picture, and its words where this computer can read them (macOS: Vision)
- drawings (ink, boxes, circles, lines, arrows): their picture, with the page around them

Positions come from the PDF's own text (PDFium: scan() runs in the PDF helper, prose/pdf.py, with
prose/pdfengine.py's open_pdf, and every page is closed before the handwriting is read), so any PDF
of the document will do."""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys

from .constants import CACHE_DIR

r = None   # (pypdfium2's raw calls, once _raw() has run: only in the PDF helper, which reads the PDF)


def _raw():
    global r
    if r is None:
        from .pdfengine import raw
        r = raw
    return r


def _kinds() -> dict:
    _raw()
    return {r.FPDF_ANNOT_TEXT: "note", r.FPDF_ANNOT_HIGHLIGHT: "highlight", r.FPDF_ANNOT_UNDERLINE: "highlight",
            r.FPDF_ANNOT_SQUIGGLY: "highlight", r.FPDF_ANNOT_STRIKEOUT: "strike", r.FPDF_ANNOT_CARET: "caret",
            r.FPDF_ANNOT_FREETEXT: "textbox", r.FPDF_ANNOT_INK: "ink", r.FPDF_ANNOT_SQUARE: "drawing",
            r.FPDF_ANNOT_CIRCLE: "drawing", r.FPDF_ANNOT_LINE: "drawing", r.FPDF_ANNOT_POLYGON: "drawing",
            r.FPDF_ANNOT_POLYLINE: "drawing"}


CONTEXT = 60   # characters of text either side, to tell one place with the same words from another


def _str(annot, key: str) -> str:
    n = r.FPDFAnnot_GetStringValue(annot, key.encode("ascii"), None, 0)
    if n <= 2:
        return ""
    buf = (ctypes.c_ushort * (n // 2))()
    r.FPDFAnnot_GetStringValue(annot, key.encode("ascii"), buf, n)
    return bytes(buf)[: n - 2].decode("utf-16-le", "replace").strip()


def _rect(annot) -> tuple[float, float, float, float]:
    fs = r.FS_RECTF()
    r.FPDFAnnot_GetRect(annot, ctypes.byref(fs))
    return min(fs.left, fs.right), min(fs.bottom, fs.top), max(fs.left, fs.right), max(fs.bottom, fs.top)


def _quads(annot) -> list[tuple[float, float, float, float]]:
    out = []
    for j in range(r.FPDFAnnot_CountAttachmentPoints(annot)):
        q = r.FS_QUADPOINTSF()
        if r.FPDFAnnot_GetAttachmentPoints(annot, j, ctypes.byref(q)):
            xs, ys = (q.x1, q.x2, q.x3, q.x4), (q.y1, q.y2, q.y3, q.y4)
            out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def _ink(annot) -> list[list[tuple[float, float]]]:
    paths = []
    for k in range(r.FPDFAnnot_GetInkListCount(annot)):
        n = r.FPDFAnnot_GetInkListPath(annot, k, None, 0)
        if n <= 0:
            continue
        pts = (r.FS_POINTF * n)()
        r.FPDFAnnot_GetInkListPath(annot, k, pts, n)
        paths.append([(p.x, p.y) for p in pts])
    return paths


def _date(s: str) -> str | None:
    """A PDF date (D:20261114103000-08'00') as ISO 8601 (2026-11-14T10:30:00-08:00)."""
    import re
    m = re.match(r"(?:D:)?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(Z|[+\-]\d{2}'?\d{2}'?)?", s or "")
    if not m:
        return None
    parts = [m.group(1), m.group(2) or "01", m.group(3) or "01", m.group(4) or "00", m.group(5) or "00", m.group(6) or "00"]
    tz = (m.group(7) or "").replace("'", "")
    if tz and tz != "Z":
        tz = f"{tz[:3]}:{tz[3:5] or '00'}"
    return "{}-{}-{}T{}:{}:{}".format(*parts) + tz


class _Page:
    def __init__(self, h, index: int):
        self.page = h.page(index)
        self.text = h.textpage(self.page)
        self.n = self.text.count_chars()
        self.height = self.page.get_height()

    def index_at(self, x: float, y: float, tol: float = 6.0) -> int:
        for t in (tol, tol * 3, tol * 8):
            i = self.text.get_index(x, y, t, t)
            if i is not None and i >= 0:
                return i
        return -1

    def around(self, a: int, b: int) -> tuple[str, str]:
        before = self.text.get_text_range(max(0, a - CONTEXT), a - max(0, a - CONTEXT)) if a > 0 else ""
        after = self.text.get_text_range(b + 1, max(0, min(CONTEXT, self.n - b - 1))) if b + 1 < self.n else ""
        return before, after

    def word_at(self, i: int) -> tuple[str, int, int]:
        """The word a character is in: (word, its first character, its last)."""
        lo = max(0, i - 40)
        s = self.text.get_text_range(lo, min(80, self.n - lo))
        k = i - lo
        if not (0 <= k < len(s)) or not (s[k].isalnum() or s[k] in "-'’"):
            return "", i, i
        a, b = k, k
        while a > 0 and (s[a - 1].isalnum() or s[a - 1] in "-'’"):
            a -= 1
        while b + 1 < len(s) and (s[b + 1].isalnum() or s[b + 1] in "-'’"):
            b += 1
        return s[a:b + 1], lo + a, lo + b

    def insertion_point(self, rect) -> tuple[str, str] | None:
        """Where an insertion mark points: the text before it and after it (None: no text there).
        At the caret's middle, before or after the character there."""
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        a = self.index_at(cx, cy)
        if a < 0:
            return None
        left, _b, right, _t = self.text.get_charbox(a)
        if cx < (left + right) / 2:
            a -= 1
        return self.around(a + 1, a)

    def marked(self, quads) -> tuple[str, int, int]:
        """The words under a highlight's or strike-through's boxes, and their first and last character."""
        parts, first, last = [], -1, -1
        for (x0, y0, x1, y1) in quads:
            h = y1 - y0
            # (a box often reaches into the lines above and below: its middle third is the line)
            parts.append(self.text.get_text_bounded(x0, y0 + h * 0.3, x1, y1 - h * 0.3).strip())
            a = self.index_at(x0 + 1, (y0 + y1) / 2, 2.0)
            b = self.index_at(x1 - 1, (y0 + y1) / 2, 2.0)
            if a >= 0 and (first < 0 or a < first):
                first = a
            if b >= 0 and b > last:
                last = b
        return " ".join(p for p in parts if p), first, last


# Handwriting: read by Vision on macOS (a small Swift program, built once into prose's cache)
OCR_SWIFT = r"""
import Foundation
import Vision
import AppKit
let url = URL(fileURLWithPath: CommandLine.arguments[1])
guard let img = NSImage(contentsOf: url), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = true
try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
for obs in (req.results ?? []) { if let top = obs.topCandidates(1).first { print("\(top.confidence)\t\(top.string)") } }
"""


def ocr_tool() -> str | None:
    """The handwriting reader (macOS only), built the first time it's needed; None elsewhere or when
    it can't be built."""
    if sys.platform != "darwin":
        return None
    exe = os.path.join(CACHE_DIR, "ocr", "prose-ocr")
    if os.path.exists(exe):
        return exe
    import shutil
    swiftc = shutil.which("swiftc")
    if not swiftc:
        return None
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    src = os.path.join(os.path.dirname(exe), "ocr.swift")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(OCR_SWIFT)
    try:
        subprocess.run([swiftc, "-O", src, "-o", exe], capture_output=True, timeout=180, check=True)
    except (subprocess.SubprocessError, OSError):
        return None
    return exe if os.path.exists(exe) else None


def read_words(png: str) -> tuple[str, float]:
    """A picture's words and how sure the reader is (0–1); ("", 0) when there's no reader."""
    exe = ocr_tool()
    if not exe:
        return "", 0.0
    try:
        out = subprocess.run([exe, png], capture_output=True, text=True, timeout=60).stdout
    except (subprocess.SubprocessError, OSError):
        return "", 0.0
    lines, conf = [], []
    for line in out.splitlines():
        c, _, s = line.partition("\t")
        if s.strip():
            lines.append(s.strip())
            try:
                conf.append(float(c))
            except ValueError:
                conf.append(0.0)
    return " ".join(lines), (sum(conf) / len(conf) if conf else 0.0)


def _ink_png(paths, rect, out: str, scale: float = 3.0) -> str:
    """Handwriting drawn on its own, black on white, for reading."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = rect
    pad = 8
    w, h = int((x1 - x0 + 2 * pad) * scale), int((y1 - y0 + 2 * pad) * scale)
    img = Image.new("L", (max(w, 8), max(h, 8)), 255)
    d = ImageDraw.Draw(img)
    for path in paths:
        pts = [((x - x0 + pad) * scale, (y1 - y + pad) * scale) for x, y in path]
        if len(pts) > 1:
            d.line(pts, fill=0, width=max(2, int(scale * 1.2)), joint="curve")
    img.save(out)
    return out


def _crop_png(page: _Page, rect, out: str, scale: float = 2.5, pad: float = 14.0) -> str:
    """The page around a drawing, with the drawing on it."""
    x0, y0, x1, y1 = rect
    img = page.page.render(scale=scale, draw_annots=True).to_pil()
    box = (int(max(0, x0 - pad) * scale), int(max(0, page.height - y1 - pad) * scale),
           int(min(page.page.get_width(), x1 + pad) * scale), int(min(page.height, page.height - y0 + pad) * scale))
    img.crop(box).convert("RGB").save(out)
    return out


def read(path: str, out_dir: str, read_handwriting: bool = True) -> dict:
    """The notes on a PDF: {"pages", "notes": [{id, kind ("comment", "delete", "insert", "replace",
    "handwriting", "drawing"), author, date, text, page, marked, before, after, replaces?, reply_to?,
    image?, words?}], "reader": the handwriting reader's name or None}."""
    os.makedirs(out_dir, exist_ok=True)
    from . import pdf
    n_pages, out, handwritten = pdf.run("prose.pdfnotes:scan", path, out_dir, read_handwriting)
    # Handwriting, read once the PDF is closed (the reader can take a while; pages wait for PDFium meanwhile)
    stem = os.path.splitext(os.path.basename(path))[0]
    reader_used = None
    for base, note in handwritten:
        clean = _ink_png(note["ink"], note["rect"], os.path.join(out_dir, f"{stem}-{note['id']}-ink.png"))
        words, conf = read_words(clean)
        if words and conf >= 0.4 and sum(ch.isalpha() for ch in words) >= 2:
            base.update(kind="handwriting", words=words, confidence=round(conf, 2))
            reader_used = "Vision (macOS)"
        try:
            os.remove(clean)
        except OSError:
            pass
    return {"pages": n_pages, "notes": group(out), "reader": reader_used or ("Vision (macOS)" if read_handwriting and sys.platform == "darwin" else None)}


def scan(path: str, out_dir: str, read_handwriting: bool = True) -> tuple:
    """read()'s PDFium part, run by the PDF helper: (pages, the notes placed in the text, [(note, its
    handwriting)] to read), plain data only; drawings' pictures are written to out_dir."""
    from .pdfengine import open_pdf
    KINDS = _kinds()
    stem = os.path.splitext(os.path.basename(path))[0]
    out, handwritten = [], []
    with open_pdf(path) as pdf:
        n_pages = len(pdf)
        raw_notes = []
        for pno in range(n_pages):
            page = _Page(pdf, pno)
            for i in range(r.FPDFPage_GetAnnotCount(page.page.raw)):
                annot = r.FPDFPage_GetAnnot(page.page.raw, i)
                if not annot:
                    continue
                try:
                    kind = KINDS.get(r.FPDFAnnot_GetSubtype(annot))
                    if not kind:
                        continue
                    note = {"id": f"p{pno + 1}a{i}", "pno": pno, "kind": kind, "author": _str(annot, "T"),
                            "date": _date(_str(annot, "M") or _str(annot, "CreationDate")), "text": _str(annot, "Contents"),
                            "rt": _str(annot, "RT"), "nm": _str(annot, "NM"), "rect": _rect(annot)}
                    irt = r.FPDFAnnot_GetLinkedAnnot(annot, b"IRT")
                    if irt:
                        note["irt_rect"] = _rect(irt)
                        note["irt_nm"] = _str(irt, "NM")
                        r.FPDFPage_CloseAnnot(irt)
                    if kind in ("highlight", "strike"):
                        note["quads"] = _quads(annot) or [note["rect"]]
                    if kind == "ink":
                        note["ink"] = _ink(annot)
                    raw_notes.append((note, page))
                finally:
                    r.FPDFPage_CloseAnnot(annot)
        # Each note's place in the text
        for note, page in raw_notes:
            x0, y0, x1, y1 = note["rect"]
            base = {"id": note["id"], "author": note["author"] or "Reviewer", "date": note["date"], "text": note["text"],
                    "page": note["pno"] + 1, "marked": "", "before": "", "after": ""}
            if note["kind"] in ("highlight", "strike"):
                marked, a, b = page.marked(note["quads"])
                before, after = page.around(a, b) if a >= 0 else ("", "")
                base.update(marked=marked, before=before, after=after)
                base["kind"] = "delete" if note["kind"] == "strike" else "comment"
            elif note["kind"] == "caret":
                # (the insertion point: at the caret's middle, before or after the character there)
                got = page.insertion_point(note["rect"])
                before, after = got if got else ("", "")
                base.update(before=before, after=after, kind="insert")
            else:
                # (a sticky note or text box: on the word at its top left, where it was put; a drawing: on
                # the word at its middle)
                drawn = note["kind"] in ("ink", "drawing")
                a = page.index_at((x0 + x1) / 2, (y0 + y1) / 2) if drawn else page.index_at(x0, y1)
                if a >= 0:
                    word, wa, wb = page.word_at(a)
                    if word:
                        before, after = page.around(wa, wb)
                        base.update(marked=word, before=before, after=after)
                base["kind"] = "comment"
                if note["kind"] in ("ink", "drawing"):
                    img = os.path.join(out_dir, f"{stem}-{note['id']}.png")
                    _crop_png(page, note["rect"], img)
                    base["image"] = os.path.basename(img)
                    base["kind"] = "drawing"
                    if note["kind"] == "ink" and read_handwriting and note.get("ink"):
                        handwritten.append((base, note))
            base["_nm"], base["_irt_nm"], base["_rt"], base["_rect"], base["_irt_rect"] = note["nm"], note.get("irt_nm"), note["rt"], note["rect"], note.get("irt_rect")
            base["_pno"] = note["pno"]
            out.append(base)
    return n_pages, out, handwritten   # (one pickle: the notes in `handwritten` are the ones in `out`)


def annotate_for_selftest(src: str, out: str) -> str:
    """For the self-test (api.selftest_annotate_pdf, run by the PDF helper): a PDF of the document
    annotated as a co-author would (a highlight with a note on "apical dominance", a strike-through
    on "very", a sticky note on "Affected", a drawing over "sandy soil")."""
    from .pdfengine import open_pdf
    _raw()
    with open_pdf(src) as pdf:
        # (the page with the words on it: a template may start with a title page)
        page = tp = None
        for k in range(len(pdf)):
            page = pdf.page(k)
            tp = pdf.textpage(page)
            if tp.search("apical dominance").get_next():
                break
        else:
            page = pdf.page(0)
            tp = pdf.textpage(page)

        def wide(s):
            return ctypes.cast(ctypes.create_string_buffer((s + "\0").encode("utf-16-le")), ctypes.POINTER(ctypes.c_ushort))

        def box(words):
            s = tp.search(words)
            got = s.get_next()
            if not got:
                raise ValueError(f"no {words!r} on the page")
            i, n = got
            bs = [tp.get_charbox(k) for k in range(i, i + n)]
            return min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)

        def make(kind, rect, contents="", quads=None, ink=None, author="Nora"):
            a = r.FPDFPage_CreateAnnot(page.raw, kind)
            x0, y0, x1, y1 = rect
            r.FPDFAnnot_SetRect(a, ctypes.byref(r.FS_RECTF(x0, y1, x1, y0)))
            for qx0, qy0, qx1, qy1 in quads or []:
                r.FPDFAnnot_AppendAttachmentPoints(a, ctypes.byref(r.FS_QUADPOINTSF(qx0, qy1, qx1, qy1, qx0, qy0, qx1, qy0)))
            for stroke in ink or []:
                pts = (r.FS_POINTF * len(stroke))(*[r.FS_POINTF(x, y) for x, y in stroke])
                r.FPDFAnnot_AddInkStroke(a, pts, len(stroke))
            r.FPDFAnnot_SetStringValue(a, b"T", wide(author))
            r.FPDFAnnot_SetStringValue(a, b"M", wide("D:20261115093000-08'00'"))
            if contents:
                r.FPDFAnnot_SetStringValue(a, b"Contents", wide(contents))
            r.FPDFPage_CloseAnnot(a)
        hb = box("apical dominance")
        make(r.FPDF_ANNOT_HIGHLIGHT, hb, "Say which hormone.", quads=[hb])
        sb = box("very ")
        make(r.FPDF_ANNOT_STRIKEOUT, sb, quads=[sb])
        ab = box("Affected")
        make(r.FPDF_ANNOT_TEXT, (ab[0], ab[3] - 18, ab[0] + 18, ab[3]), "Which trees?", author="Ann")
        yb = box("sandy soil")
        make(r.FPDF_ANNOT_INK, (yb[0], yb[1] - 12, yb[2], yb[3] + 12), ink=[[(yb[0] + k * 6, yb[1] + (k % 2) * 10) for k in range(12)]])
        pdf.save(out)
    return out

def group(out: list[dict]) -> list[dict]:
    """Notes that belong together: a reply goes under its note (reply_to), and Acrobat's Replace Text
    (an insertion mark grouped with a strike-through) becomes one replacement. Each note's _nm, _irt_nm,
    _rt, _rect, _irt_rect and _pno say how they're linked (taken out of what's returned)."""
    def find(n):
        for o in out:
            if o is n or o["_pno"] != n["_pno"]:
                continue
            if (n["_irt_nm"] and o["_nm"] == n["_irt_nm"]) or (n["_irt_rect"] and tuple(round(v, 1) for v in o["_rect"]) == tuple(round(v, 1) for v in n["_irt_rect"])):
                return o
        return None
    for n in out:
        if not (n.get("_irt_nm") or n.get("_irt_rect")):
            continue
        parent = find(n)
        if not parent:
            continue
        if n["_rt"] == "Group" and {n["kind"], parent["kind"]} == {"insert", "delete"}:
            strike, caret = (parent, n) if parent["kind"] == "delete" else (n, parent)
            strike["kind"], strike["replaces_with"] = "replace", caret["text"]
            caret["kind"] = "merged"
        elif n["kind"] == "comment":
            n["reply_to"] = parent["id"]
    return [{k: v for k, v in n.items() if not k.startswith("_")} for n in out if n["kind"] != "merged"]
