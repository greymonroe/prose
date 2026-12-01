"""The one door to PDFium (the PDF library that draws figures and pages, and reads their text).

PDFium runs in a process of its own, the PDF helper (prose/pdfengine.py's main(), started on first
use with the same Python as prose, and kept running), so a PDF that makes PDFium crash or hang can't take prose down with it:
- each request (a page's picture, page sizes, the words in a box…) goes to the helper and its
  answer comes back as plain data (numbers, text, pixels), one request at a time;
- if the helper stops while answering (it crashed, or was killed), a new one is started and the
  request asked once more; if that one stops too, the PDF is set aside for this session and the
  request fails with PdfError, as an unreadable PDF does (the page or figure shows as missing);
- a request that takes longer than PROSE_PDF_TIMEOUT seconds (60) stops the helper the same way;
- pictures are made from the helper's pixels on the asking thread, so several are made at once.

If no helper can be started at all, PDFium runs inside prose as before Stage 3 (prose/pdfengine.py,
under its lock); PROSE_PDF_INPROCESS=1 asks for that. Nothing in prose but prose/pdfengine.py
imports pypdfium2 (tests/test_pdfium_threads.py checks it; tests/test_pdf_helper.py checks the
helper). A PDF that can't be read raises PdfError (a ValueError: the local server answers "not
found"); a missing file, FileNotFoundError.
"""
from __future__ import annotations

import atexit
import collections
import hashlib
import io
import itertools
import os
import pickle
import queue
import struct
import subprocess
import sys
import threading

MM_PER_PT = 25.4 / 72
TIMEOUT = float(os.environ.get("PROSE_PDF_TIMEOUT") or 60)   # seconds for one request
START_TIMEOUT = 30.0   # seconds for a new helper to say it's ready
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # (the folder prose is in)


class PdfError(ValueError):
    """A PDF prose can't read (damaged, not a PDF, locked with a password), or a page it doesn't have,
    or one that stopped the PDF helper."""


class HelperStopped(Exception):
    """The helper stopped (or was stopped) while answering."""


class StartFailed(HelperStopped):
    """No helper could be started."""


class Hung(Exception):
    """The helper didn't answer in time (it has been stopped)."""


class HelperFailed(PdfError):
    """A PDF that stopped the helper twice, or hung it: set aside for this session."""


def _log(msg: str) -> None:
    print(f"PDF helper: {msg}", file=sys.stderr, flush=True)


def _name(src) -> str:
    return "the pages" if isinstance(src, (bytes, bytearray, memoryview)) else f"“{os.path.basename(os.fspath(src))}”"


# 1. Messages between prose and the helper ---------------------------------------------------------
#
# 12 bytes (the pickle's length, how many pixel buffers follow), the pickle (protocol 5), then each
# buffer as 8 bytes of length and its bytes: a page's pixels go from PDFium's bitmap to the pipe, and
# from the pipe into the picture's memory, without being copied on the way.

def _read_exactly(fh, n: int):
    buf = bytearray(n)
    view, got = memoryview(buf), 0
    while got < n:
        k = fh.readinto(view[got:])
        if not k:
            return None
        got += k
    return buf


def read_message(fh):
    """One message from a pipe, or None when the other end has gone."""
    head = _read_exactly(fh, 12)
    if head is None:
        return None
    n, nbufs = struct.unpack(">QI", head)
    body = _read_exactly(fh, n)
    bufs = []
    for _ in range(nbufs):
        size = _read_exactly(fh, 8)
        data = _read_exactly(fh, struct.unpack(">Q", size)[0]) if size is not None else None
        if data is None:
            return None
        bufs.append(data)
    if body is None:
        return None
    return pickle.loads(body, buffers=bufs)


def write_message(fh, msg) -> None:
    bufs: list = []
    body = pickle.dumps(msg, protocol=5, buffer_callback=bufs.append)
    fh.write(struct.pack(">QI", len(body), len(bufs)))
    fh.write(body)
    for b in bufs:
        raw = b.raw()
        fh.write(struct.pack(">Q", raw.nbytes))
        fh.write(raw)
    fh.flush()


# 2. The helper process ---------------------------------------------------------------------------

class Helper:
    """One PDF helper process, started when first needed and again after it stops."""

    def __init__(self):
        self.lock = threading.Lock()   # (one request at a time: PDFium does one thing at a time anyway)
        self.proc: subprocess.Popen | None = None
        self.replies: queue.Queue | None = None
        self.sent: set = set()   # documents this helper has been sent (by key)
        self.ids = itertools.count(1)
        self.starts = 0
        self.failed_starts = 0
        self.closing = False

    # Starting and stopping
    def _start(self) -> None:
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([ROOT] + [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p])}
        kw = {}
        if sys.platform == "win32":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.Popen([sys.executable, "-c", "import sys; from prose.pdfengine import main; sys.exit(main())"],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT,
                                    env=env, close_fds=True, **kw)
        except OSError as exc:
            raise StartFailed(f"the PDF helper couldn't be started ({exc})") from None
        replies: queue.Queue = queue.Queue()
        threading.Thread(target=_read_replies, args=(proc.stdout, replies), name="pdf-helper-replies", daemon=True).start()
        threading.Thread(target=_relay, args=(proc.stderr,), name="pdf-helper-log", daemon=True).start()
        try:
            hello = replies.get(timeout=START_TIMEOUT)
        except queue.Empty:
            hello = None
        if not (isinstance(hello, tuple) and hello[0] == "hello"):
            _kill(proc)
            raise StartFailed("the PDF helper didn't start")
        self.proc, self.replies, self.sent = proc, replies, set()
        self.starts += 1
        if self.starts > 1:
            _log(f"started again (process {proc.pid})")

    def stop(self) -> int | None:
        """Stop the helper (if it's running); its exit code (negative: the signal that ended it)."""
        proc, self.proc, self.replies, self.sent = self.proc, None, None, set()
        if proc is None:
            return None
        return _kill(proc)

    def close(self) -> None:
        """At quit: let the helper go (it leaves when its pipe closes)."""
        self.closing = True
        proc = self.proc
        if proc is not None:
            try:
                proc.stdin.close()
                proc.wait(1)
            except Exception:   # noqa: BLE001
                _kill(proc)

    @property
    def pid(self) -> int | None:
        return self.proc.pid if self.proc else None

    # One request
    def _ask(self, name: str, args: tuple, kwargs: dict):
        """Send one request to the running helper and wait for its answer (the caller holds the lock)."""
        if self.proc is None:
            self._start()
        rid = next(self.ids)
        doc = args[0] if args and isinstance(args[0], tuple) and len(args[0]) == 3 and args[0][0] == "prose-doc" else None
        if doc is not None and doc[1] in self.sent:
            args = (("prose-doc", doc[1], None),) + tuple(args[1:])   # (it has them already: send the key only)
        for _ in range(2):
            try:
                write_message(self.proc.stdin, (rid, name, args, kwargs))
            except (BrokenPipeError, OSError, ValueError) as exc:
                raise HelperStopped(str(exc)) from None
            try:
                reply = self.replies.get(timeout=TIMEOUT)
            except queue.Empty:
                code = self.stop()
                raise Hung(f"no answer in {TIMEOUT:g} s; helper stopped ({_how(code)})") from None
            if reply is None:
                raise HelperStopped("its pipe closed")
            if reply[0] == "need" and doc is not None:
                args = (doc,) + tuple(args[1:])   # (it let them go: send them again)
                continue
            break
        if doc is not None:
            self.sent.add(doc[1])
        if reply[0] == "ok":
            return reply[2]
        if reply[0] == "err":
            _kind, msg = reply[2], reply[3]
            raise {"PdfError": PdfError, "FileNotFoundError": FileNotFoundError, "ValueError": ValueError,
                   "OSError": OSError}.get(_kind, RuntimeError)(msg)
        raise HelperStopped(f"unexpected answer {reply[0]!r}")

    def call(self, name: str, args: tuple, kwargs: dict, label: str):
        """A request answered by the helper, started (again) as needed: see the module's notes."""
        with self.lock:
            if self.closing:
                raise PdfError("prose is quitting")
            for attempt in (1, 2):
                try:
                    return self._ask(name, args, kwargs)
                except StartFailed:
                    raise
                except HelperStopped as exc:
                    code = self.stop()
                    _log(f"stopped while reading {label} ({_how(code)}; {exc})" + ("; asking again" if attempt == 1 else ""))
                except Hung as exc:
                    _log(f"{label} took too long: {exc}")
                    raise HelperFailed(f"{label} took too long to read") from None
            raise HelperFailed(f"{label} stopped the PDF reader twice") from None


def _read_replies(fh, replies: queue.Queue) -> None:
    """The helper's answers, as they come (None when it has gone)."""
    try:
        while True:
            msg = read_message(fh)
            replies.put(msg)
            if msg is None:
                return
    except Exception:   # noqa: BLE001 (a broken pipe or a torn message: the helper has gone)
        replies.put(None)


def _relay(fh) -> None:
    """What the helper prints (a warning, or the trace of a crash inside PDFium) into prose's log."""
    try:
        for line in iter(fh.readline, b""):
            _log("  " + line.decode("utf-8", "replace").rstrip())
    except Exception:   # noqa: BLE001
        pass


def _kill(proc: subprocess.Popen) -> int | None:
    try:
        if proc.poll() is None:
            proc.kill()
        return proc.wait(5)
    except Exception:   # noqa: BLE001
        return proc.returncode
    finally:
        for fh in (proc.stdin, proc.stdout, proc.stderr):
            try:
                fh.close()
            except Exception:   # noqa: BLE001
                pass


def _how(code: int | None) -> str:
    if code is None:
        return "still running"
    if code < 0:
        import signal
        try:
            return f"ended by {signal.Signals(-code).name}"
        except ValueError:
            return f"ended by signal {-code}"
    return f"exit code {code}"


HELPER = Helper()
atexit.register(HELPER.close)
_INPROCESS = os.environ.get("PROSE_PDF_INPROCESS") == "1"
_BAD: dict = {}   # PDFs that stopped the helper twice or hung it: {identity: reason}, for this session
_KEYS: collections.deque = collections.deque(maxlen=6)   # (document bytes, their key): hashed once each
_KEYS_LOCK = threading.Lock()


def _doc_key(data) -> str:
    with _KEYS_LOCK:
        for obj, key in _KEYS:
            if obj is data:
                return key
    key = hashlib.sha1(data).hexdigest()
    with _KEYS_LOCK:
        _KEYS.append((data, key))   # (kept with its bytes, so the object can't be another's meanwhile)
    return key


def _identity(src):
    """What a request's PDF is, to set it aside if it stops the helper: its bytes' key, or its path
    with its size and time (so a new copy of the file is tried afresh)."""
    if isinstance(src, (bytes, bytearray, memoryview)):
        return ("doc", _doc_key(src))
    path = os.path.abspath(os.fspath(src))
    try:
        st = os.stat(path)
        return ("file", path, st.st_size, st.st_mtime_ns)
    except OSError:
        return ("file", path)


def _call(name: str, src, *args, **kwargs):
    """`name` from prose/pdfengine.py, run by the helper (or here, if there's no helper)."""
    global _INPROCESS
    if not _INPROCESS:
        ident = _identity(src)
        if ident in _BAD:
            raise PdfError(_BAD[ident])
        if ident[0] == "doc":
            first = ("prose-doc", ident[1], bytes(src))
        else:
            first = os.path.abspath(os.fspath(src))   # (the helper works in prose's own folder)
        try:
            got = HELPER.call(name, (first,) + args, kwargs, _name(src))
            HELPER.failed_starts = 0
            return got
        except StartFailed as exc:   # (no helper could be started: twice running, PDFium runs here)
            HELPER.failed_starts += 1
            if HELPER.failed_starts < 2:
                _log(str(exc))
                raise PdfError(f"the PDF reader couldn't be started ({exc})") from None
            _log(f"{exc}; reading PDFs inside prose instead")
            _INPROCESS = True
        except HelperFailed as exc:
            _BAD[ident] = f"{exc} (set aside until it changes or prose is reopened)"
            raise
    from . import pdfengine
    return pdfengine._function(name)(src, *args, **kwargs)


def warm() -> threading.Thread | None:
    """The helper started now, in the background (prose starting): every document's pages need it,
    and a helper started only when the first pages are typeset makes them wait for it. A start that
    fails here is left for the first request to try again (and to say)."""
    if _INPROCESS:
        return None

    def start():
        with HELPER.lock:
            if HELPER.proc is None and not HELPER.closing:
                try:
                    HELPER._start()
                except Exception:   # noqa: BLE001 (the first request starts it, or says why it can't)
                    pass
    t = threading.Thread(target=start, name="pdf-helper-warm", daemon=True)
    t.start()
    return t


# 3. What prose asks of a PDF (a path or its bytes) ------------------------------------------------

def page_count(src) -> int:
    """How many pages a PDF (a path or its bytes) has."""
    return _call("page_count", src)


def sizes(src) -> list[tuple[float, float]]:
    """Every page's (width, height) in points (no page is loaded to find them)."""
    return [tuple(s) for s in _call("sizes", src)]


def page_size(src, page: int = 1) -> tuple[float, float]:
    """A page's (width, height) in points; a page past the end is taken as the last."""
    return tuple(_call("page_size", src, page))


def render_pil(src, page: int = 1, scale: float = 1.0, crop: tuple = (0, 0, 0, 0), forms: bool = False,
               annots: bool = True):
    """A picture of a page (a PIL image, RGB on white): `scale` pixels per point; `crop` points off
    (left, bottom, right, top); `annots`: with its annotations (notes, highlights) drawn."""
    from PIL import Image
    mode, size, data, raw_mode, stride = _call("render_raw", src, page, scale, tuple(crop), forms, annots)
    if isinstance(data, pickle.PickleBuffer):   # (PDFium ran here: its bitmap's memory)
        data = data.raw()
    im = Image.frombuffer(mode, size, data, "raw", raw_mode, stride, 1)
    return im.copy() if im.readonly else im   # (a picture of its own, not a view of the helper's bytes)


def render_png(src, page: int = 1, scale: float = 1.0, crop: tuple = (0, 0, 0, 0), dpi: float | None = None,
               compress_level: int = 1) -> bytes:
    """render_pil as PNG bytes (made here, several at a time, while the helper draws the next)."""
    im = render_pil(src, page, scale, crop)
    buf = io.BytesIO()
    im.save(buf, "PNG", compress_level=compress_level, **({"dpi": (dpi, dpi)} if dpi else {}))
    return buf.getvalue()


def text_bounded(src, boxes: dict[int, tuple[float, float, float, float]]) -> dict[int, str]:
    """The text inside a box on each of some pages: {page (1 = first): (left, bottom, right, top)}
    in points from the page's bottom left -> {page: text}."""
    return _call("text_bounded", src, boxes)


def margin_numbers(src, pages, left_pt: float, right_pt: float | None = None) -> dict[int, list[tuple[int, float]]]:
    """The line numbers down each page's left margin (left of left_pt), or with right_pt its right
    margin (right of right_pt: a two-column page's right-hand column): {page (1 = first): [(number,
    height of its middle from the top, points)]}."""
    return _call("margin_numbers", src, list(pages), left_pt, right_pt)


def chars(src, page: int = 1) -> list[tuple]:
    """Every character of a page with its font: [(character, font name, size in points, weight, x and
    y of its origin from the page's top left)]."""
    return [tuple(c) for c in _call("chars", src, page)]


def metadata(src) -> dict:
    """The PDF's Info entries (Title, Subject, Author…), as text."""
    return _call("metadata", src)


def run(target: str, src, *args, **kwargs):
    """Something that reads a PDF several ways at once with prose/pdfengine.py's open_pdf (the
    annotated-PDF reader: "prose.pdfnotes:scan"), run by the helper like the rest; `src` is that
    PDF's path. What it returns must be plain data."""
    return _call(target, src, *args, **kwargs)


def helper_pid() -> int | None:
    """The PDF helper's process id (None: not running, or PDFium runs inside prose)."""
    return None if _INPROCESS else HELPER.pid
