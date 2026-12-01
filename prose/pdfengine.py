"""PDFium itself (the PDF library that draws figures and pages, and reads their text), run in a
process of its own: main() is the PDF helper prose/pdf.py starts (with the same Python) and talks
to (serve(), at the end). prose itself only calls prose/pdf.py, which sends each request here, so a PDF
that makes PDFium crash or hang takes the helper down, not prose (prose/pdf.py starts a new one).
The functions below are also usable in-process (prose/pdf.py falls back to them when no helper can
be started, and the tests call them directly).

PDFium can't be used from two threads at once, and pypdfium2's pages and documents are freed by
Python's garbage collector when they're not closed by hand, on whichever thread happens to be
running when it collects: that thread then calls into PDFium while another is drawing, and prose
crashed (13 of 15 crash reports on 15 Nov 2026). So:

- Everything PDFium does in prose goes through this module, under one lock (LOCK), and every page,
  text page and document opened here is closed here, in `finally`, pages before their document.
- What comes out is plain data (numbers, text, pictures as PIL images or PNG bytes); no PDFium
  object leaves, except inside `open_pdf()`'s `with` block (the lock held throughout).
- A guard for strays: should a PDFium object ever be left to the collector, the collector's close
  runs only on a thread that holds the lock; any other thread puts it on a list, and the next
  holder closes it as it lets go. The collector never waits for the lock.

`tests/test_pdfium_threads.py` checks all of this, and that nothing else in prose imports pypdfium2
(`tests/test_pdf_helper.py` checks the helper). A PDF that can't be read raises PdfError (a
ValueError: the local server answers "not found").
"""
from __future__ import annotations

import collections
import importlib
import io
import os
import pickle
import sys
import threading
import time
from contextlib import contextmanager

import pypdfium2 as pdfium
import pypdfium2.internal as pdfium_i
import pypdfium2.raw as raw   # noqa: F401 (for open_pdf's users: annotation constants and calls)
from pypdfium2.internal import bases as _bases

MM_PER_PT = 25.4 / 72

# (kept on pypdfium2's own module, so a reload of this one keeps the same lock and list)
LOCK: threading.RLock = getattr(_bases, "_prose_lock", None) or threading.RLock()
_STRAYS: collections.deque = getattr(_bases, "_prose_strays", None) or collections.deque()
_bases._prose_lock, _bases._prose_strays = LOCK, _STRAYS
STATS = getattr(_bases, "_prose_stats", None) or {"queued": 0, "closed_late": 0, "left": 0}
_bases._prose_stats = STATS


from .pdf import PdfError, read_message, write_message  # noqa: E402,F401 (prose.pdf: no PDFium of its own)


class Kept:
    """A document the helper keeps open between requests (the typeset pages, sent once as bytes):
    passed where a path or bytes would be, and not closed after the request (serve() closes it)."""

    def __init__(self, doc):
        self.doc = doc


def held() -> bool:
    """Whether this thread holds the PDFium lock."""
    return LOCK._is_owned()


# 1. The guard for strays ----------------------------------------------------------------------

def _close_stray(info, owner) -> None:
    """A close the collector asked for on a thread without the lock, done now by a lock holder.
    Like pypdfium2's own close, but forgiving: a page whose document has already gone is left
    (closing it would touch freed memory; it's a small leak instead of a crash)."""
    if not _bases.LIBRARY_AVAILABLE:
        return
    parent = owner.parent
    tracker = _bases.ObjectTracker[owner.type]
    if parent is not None:
        if parent._tree_closed():
            tracker.discard(owner.wref)
            STATS["left"] += 1
            return
        if info.tracked:
            parent._kids.discard(owner.wref)
    info.close_func(owner.raw, *info.args, **info.kwargs)
    tracker.discard(owner.wref)
    STATS["closed_late"] += 1


def _drain() -> None:
    """Close what the collector left for a lock holder (the caller holds the lock)."""
    while _STRAYS:
        try:
            info, owner = _STRAYS.popleft()
        except IndexError:
            return
        try:
            _close_stray(info, owner)
        except Exception:   # noqa: BLE001 (one bad handle mustn't stop the rest, or the caller)
            pass


def _guarded_close(info, owner) -> None:
    """pypdfium2's finalizer, run only by a thread holding the lock; never waits for it."""
    if LOCK.acquire(blocking=False):
        try:
            _drain()
            _ORIGINAL_CLOSE(info, owner)
        finally:
            LOCK.release()
    else:
        _STRAYS.append((info, owner))
        STATS["queued"] += 1


_ORIGINAL_CLOSE = getattr(_bases, "_prose_original_close", None) or _bases._close_template
_bases._prose_original_close = _ORIGINAL_CLOSE
if _bases._close_template is not _guarded_close:
    _bases._close_template = _guarded_close   # (looked up each time a pdfium object is made)


@contextmanager
def _held():
    """The lock, with the strays closed on the way in and out."""
    with LOCK:
        _drain()
        try:
            yield
        finally:
            _drain()


# 2. Documents and pages, always closed --------------------------------------------------------

def _source(src):
    if isinstance(src, (bytes, bytearray, memoryview)):
        return bytes(src)
    return os.fspath(src)


def _name(src) -> str:
    return "the pages" if isinstance(src, (bytes, bytearray, memoryview, Kept)) else f"“{os.path.basename(os.fspath(src))}”"


def _open(src):
    """A document (the caller holds the lock and closes it)."""
    try:
        return pdfium.PdfDocument(_source(src))
    except FileNotFoundError:
        raise
    except Exception as exc:   # noqa: BLE001 (PdfiumError and the like: not a PDF prose can read)
        raise PdfError(f"{_name(src)} couldn't be read as a PDF ({exc})") from None


def _close(*objs) -> None:
    """Close pdfium objects in the order given (pages and text pages before their document)."""
    for o in objs:
        if o is not None:
            try:
                o.close()
            except Exception:   # noqa: BLE001
                pass


def _page(doc, page: int):
    """Page `page` (1 = the first) of an open document."""
    n = len(doc)
    if not 1 <= page <= n:
        raise PdfError(f"there's no page {page} (the PDF has {n})")
    try:
        return doc[page - 1]
    except Exception as exc:   # noqa: BLE001
        raise PdfError(f"page {page} couldn't be read ({exc})") from None


@contextmanager
def _document(src):
    if isinstance(src, Kept):
        with _held():
            yield src.doc
        return
    with _held():
        doc = _open(src)
        try:
            yield doc
        finally:
            _close(doc)


# 3. What prose asks of a PDF -------------------------------------------------------------------

def page_count(src) -> int:
    """How many pages a PDF (a path or its bytes) has."""
    with _document(src) as doc:
        return len(doc)


def sizes(src) -> list[tuple[float, float]]:
    """Every page's (width, height) in points (no page is loaded to find them)."""
    with _document(src) as doc:
        return [tuple(doc.get_page_size(i)) for i in range(len(doc))]


def page_size(src, page: int = 1) -> tuple[float, float]:
    """A page's (width, height) in points; a page past the end is taken as the last."""
    with _document(src) as doc:
        n = len(doc)
        if n == 0:
            raise PdfError(f"{_name(src)} has no pages")
        return tuple(doc.get_page_size(min(max(page, 1), n) - 1))


def render_pil(src, page: int = 1, scale: float = 1.0, crop: tuple = (0, 0, 0, 0), forms: bool = False,
               annots: bool = True):
    """A picture of a page (a PIL image, RGB on white): `scale` pixels per point; `crop` points off
    (left, bottom, right, top); `annots`: with its annotations (notes, highlights) drawn."""
    with _document(src) as doc:
        pg = _page(doc, page)
        try:
            # (the bitmap's pixels are Python's own memory, not PDFium's: the picture may keep them)
            im = pg.render(scale=scale, crop=tuple(crop), may_draw_forms=forms, draw_annots=annots).to_pil()
        finally:
            _close(pg)
    return im


def render_raw(src, page: int = 1, scale: float = 1.0, crop: tuple = (0, 0, 0, 0), forms: bool = False,
               annots: bool = True) -> tuple:
    """render_pil as PDFium's own pixels, for the helper to send back: (PIL mode, (width, height),
    pixel bytes, PDFium's byte order as a PIL raw mode, bytes per row). prose/pdf.py makes the
    picture from them (on its own thread, so pictures are made several at a time)."""
    with _document(src) as doc:
        pg = _page(doc, page)
        bm = None
        try:
            bm = pg.render(scale=scale, crop=tuple(crop), may_draw_forms=forms, draw_annots=annots)
            # (the pixels themselves, not a copy: sent to prose as they are; Python's memory, kept by the view)
            pixels = pickle.PickleBuffer(memoryview(bm.buffer).cast("B"))
            out = (pdfium_i.BitmapTypeToStrReverse[bm.format], (bm.width, bm.height), pixels, bm.mode, bm.stride)
        finally:
            _close(bm, pg)
    return out


def render_png(src, page: int = 1, scale: float = 1.0, crop: tuple = (0, 0, 0, 0), dpi: float | None = None,
               compress_level: int = 1) -> bytes:
    """render_pil as PNG bytes (made after the lock is let go)."""
    im = render_pil(src, page, scale, crop)
    buf = io.BytesIO()
    im.save(buf, "PNG", compress_level=compress_level, **({"dpi": (dpi, dpi)} if dpi else {}))
    return buf.getvalue()


def text_bounded(src, boxes: dict[int, tuple[float, float, float, float]]) -> dict[int, str]:
    """The text inside a box on each of some pages: {page (1 = first): (left, bottom, right, top)}
    in points from the page's bottom left -> {page: text}."""
    out: dict[int, str] = {}
    with _document(src) as doc:
        for p, (left, bottom, right, top) in boxes.items():
            pg = _page(doc, p)
            tp = None
            try:
                tp = pg.get_textpage()
                out[p] = tp.get_text_bounded(left=left, bottom=bottom, right=right, top=top)
            finally:
                _close(tp, pg)
    return out


def _numbers_down_margin(tp, left_pt: float, height: float, right_pt: float | None = None) -> list[tuple[int, float]]:
    out, cur, box = [], "", None
    for i in range(tp.count_chars()):
        ch = tp.get_text_range(i, 1)
        l, b, r, t = tp.get_charbox(i)
        if ch.isdigit() and (r < left_pt - 1 if right_pt is None else l > right_pt + 1):
            if cur and box and abs((b + t) / 2 - (box[0] + box[1]) / 2) < 2 and l - box[2] < 4:
                cur += ch
                box = (min(box[0], b), max(box[1], t), r)
            else:
                if cur:
                    out.append((int(cur), height - (box[0] + box[1]) / 2))
                cur, box = ch, (b, t, r)
        elif cur:
            out.append((int(cur), height - (box[0] + box[1]) / 2))
            cur, box = "", None
    if cur:
        out.append((int(cur), height - (box[0] + box[1]) / 2))
    return out


def margin_numbers(src, pages, left_pt: float, right_pt: float | None = None) -> dict[int, list[tuple[int, float]]]:
    """The line numbers down each page's left margin (left of left_pt), or with right_pt its right
    margin (right of right_pt: a two-column page's right-hand column): {page (1 = first): [(number,
    height of its middle from the top, points)]}."""
    out: dict[int, list] = {}
    with _document(src) as doc:
        for p in pages:
            pg = _page(doc, p)
            tp = None
            try:
                tp = pg.get_textpage()
                out[p] = _numbers_down_margin(tp, left_pt, pg.get_size()[1], right_pt)
            finally:
                _close(tp, pg)
    return out


def chars(src, page: int = 1) -> list[tuple]:
    """Every character of a page with its font, as tools/measure_journal_layout.py reads them:
    [(character, font name (no subset prefix), size in points, weight, x and y of its origin from the
    page's top left)]."""
    import ctypes
    out: list[tuple] = []
    with _document(src) as doc:
        pg = _page(doc, page)
        tp = None
        try:
            h = pg.get_size()[1]
            tp = pg.get_textpage()
            buf, flags = ctypes.create_string_buffer(256), ctypes.c_int()
            for k in range(tp.count_chars()):
                u = raw.FPDFText_GetUnicode(tp.raw, k)
                if u in (0, 0xFFFE, 0xFFFF):
                    continue
                ox, oy = ctypes.c_double(), ctypes.c_double()
                raw.FPDFText_GetCharOrigin(tp.raw, k, ox, oy)
                n = raw.FPDFText_GetFontInfo(tp.raw, k, buf, 256, ctypes.byref(flags))
                font = buf.raw[:max(0, n - 1)].decode("latin-1") if n else ""
                out.append((chr(u), font.split("+")[-1], round(raw.FPDFText_GetFontSize(tp.raw, k), 2),
                            raw.FPDFText_GetFontWeight(tp.raw, k), ox.value, h - oy.value))
        finally:
            _close(tp, pg)
    return out


def metadata(src) -> dict:
    """The PDF's Info entries (Title, Subject, Author…), as text."""
    with _document(src) as doc:
        return {k: str(v) for k, v in doc.get_metadata_dict().items()}


# 4. Several things at once, under the lock: Review ▸ Annotated PDF… (pdfnotes.py) ---------------

class Handle:
    """An open PDF, inside open_pdf()'s `with` block only. Pages and text pages are opened through
    it, and all of them are closed (newest first) before the document when the block ends."""

    def __init__(self, doc):
        self.doc = doc
        self._kids: list = []

    def __len__(self) -> int:
        return len(self.doc)

    def page(self, index: int):
        """Page `index` (0 = the first)."""
        pg = _page(self.doc, index + 1)
        self._kids.append(pg)
        return pg

    def textpage(self, page):
        tp = page.get_textpage()
        self._kids.append(tp)
        return tp

    def save(self, path: str) -> None:
        self.doc.save(path)

    def _close_all(self) -> None:
        while self._kids:
            _close(self._kids.pop())


@contextmanager
def open_pdf(src):
    """`with open_pdf(path) as h:` a PDF to read several things from (annotations, their text), with
    the lock held throughout; nothing opened through `h` may be kept past the block."""
    with _held():
        doc = _open(src)
        h = Handle(doc)
        try:
            yield h
        finally:
            h._close_all()
            _close(doc)


# 5. The PDF helper: main(), started and spoken to by prose/pdf.py ------------
#
# Each message is 8 bytes of length, then a pickle. prose/pdf.py sends (id, function, args, kwargs);
# a document sent as bytes comes as ("prose-doc", key, bytes or None) in place of its first argument
# and is kept open (the last few) so each page of the typeset document isn't sent or read again.
# The answer is ("ok", id, result), ("err", id, kind, message), or ("need", id, key) when a kept
# document has been let go and prose/pdf.py should send its bytes again. One request at a time.

CALLS = {"page_count", "sizes", "page_size", "render_raw", "text_bounded", "margin_numbers", "metadata",
         "chars", "ping", "pid"}
ELSEWHERE = {"prose.pdfnotes:scan", "prose.pdfnotes:annotate_for_selftest"}   # (they use open_pdf here)
KEEP = 4   # documents kept open


def ping(*_args) -> str:
    return "pong"


def pid() -> int:
    return os.getpid()


def _kind(exc: BaseException) -> str:
    for k in (PdfError, FileNotFoundError, ValueError, OSError):
        if isinstance(exc, k):
            return k.__name__
    return "Error"


def _function(name: str):
    if name in CALLS:
        return globals()[name]
    if name in ELSEWHERE:
        module, func = name.split(":")
        return getattr(importlib.import_module(module), func)
    raise ValueError(f"the PDF helper has no {name!r}")


def serve(inp, out) -> None:
    """Answer requests until prose closes the pipe (or quits: the pipe closes with it)."""
    kept: collections.OrderedDict = collections.OrderedDict()
    # (for tests/test_pdf_helper.py: a pause before each answer, and a crash, as a PDF that makes
    # PDFium fault would cause (an exit, so the Mac writes no crash report), on a request for a file whose name holds this text)
    delay = float(os.environ.get("PROSE_PDF_TEST_DELAY") or 0)
    crash_on = os.environ.get("PROSE_PDF_TEST_CRASH") or None
    write_message(out, ("hello", os.getpid()))
    while True:
        msg = read_message(inp)
        if msg is None:
            break
        rid, name, args, kwargs = msg
        try:
            args = list(args)
            if args and isinstance(args[0], tuple) and len(args[0]) == 3 and args[0][0] == "prose-doc":
                _tag, key, data = args[0]
                if key in kept:
                    kept.move_to_end(key)
                elif data is None:
                    write_message(out, ("need", rid, key))
                    continue
                else:
                    with _held():
                        kept[key] = Kept(_open(data))
                    while len(kept) > KEEP:
                        _key, old = kept.popitem(last=False)
                        with _held():
                            _close(old.doc)
                args[0] = kept[key]
            if delay:
                time.sleep(delay)
            if crash_on and args and isinstance(args[0], str) and crash_on in args[0]:
                os._exit(70)   # (gone mid-request, without a crash report)
            result = _function(name)(*args, **kwargs)
            reply = ("ok", rid, result)
        except Exception as exc:   # noqa: BLE001 (every failure goes back to prose as its answer)
            reply = ("err", rid, _kind(exc), str(exc) or type(exc).__name__)
        write_message(out, reply)
    with _held():
        for k in kept.values():
            _close(k.doc)


def main() -> int:
    # (the pipes to prose kept to themselves: anything printed goes to the log, not into an answer)
    inp = os.fdopen(os.dup(0), "rb")
    out = os.fdopen(os.dup(1), "wb")
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    import faulthandler
    faulthandler.enable()   # (a crash inside PDFium leaves its trace in prose's log)
    try:
        serve(inp, out)
    except (BrokenPipeError, KeyboardInterrupt):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
