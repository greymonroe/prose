"""PDFium from many threads (prose/pdfengine.py, the PDF helper's side of prose/pdf.py, also used in
prose when no helper can start): every page, text page and document is closed by a thread holding
PDFium's lock, nothing is left for Python's garbage collector, a stray the collector finds on another
thread waits for the lock's next holder, and nothing else in prose imports pypdfium2.
The soak (tests/pdfium_soak.py) runs the real thing for 30 s in a process of its own: it crashed
prose's code as it was before prose/pdf.py (fix-plan-base) within seconds, every run. Since Stage 3
it runs through prose/pdf.py and the helper (tests/test_pdf_helper.py checks the helper itself)."""
import gc
import logging
import os
import re
import subprocess
import sys
import threading

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PYTHON = sys.executable


def test_only_prose_pdf_imports_pypdfium2():
    """`grep -rn pypdfium2 prose/` finds imports in prose/pdfengine.py only, the PDF helper's side of
    prose/pdf.py (a library list and a comment may name it)."""
    found = []
    pattern = re.compile(r"^\s*(import\s+pypdfium2|from\s+pypdfium2)", re.M)
    for folder, _dirs, names in os.walk(os.path.join(ROOT, "prose")):
        for name in names:
            if name.endswith(".py"):
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as fh:
                    if pattern.search(fh.read()):
                        found.append(os.path.relpath(path, ROOT).replace(os.sep, "/"))
    # (two exceptions that never run in prose's own process: the Word-layout measuring, run as a process
    # of its own (journalcreate.measure_layout: python -m prose.layoutmeasure), and labapp's guideline
    # reader, whose PDF reading prose replaces with the helper's (journalcreate._pdf_pages))
    assert sorted(found) == ["prose/_labapp/guidelines.py", "prose/layoutmeasure.py", "prose/pdfengine.py"], found


def figure(tmp_path, pages=2):
    """A small PDF of some pages, with words and numbers down the left margin."""
    import typst
    src = tmp_path / "fig.typ"
    body = "\n".join(f'#place(dx: -12mm, dy: {k * 8}mm)[{k + 1}]' for k in range(6))
    src.write_text('#set page(width: 120mm, height: 90mm, margin: 15mm)\n'
                   + "\n#pagebreak()\n".join(f"{body}\nAneuploidy and trisomy, page {p + 1}." for p in range(pages)))
    out = tmp_path / "fig.pdf"
    out.write_bytes(typst.compile(str(src), format="pdf"))
    return str(out)


@pytest.fixture()
def spies(monkeypatch):
    """Every close of a page, text page or document, with whether its thread held the lock."""
    import pypdfium2.raw as raw

    from prose import pdfengine as pdf
    calls = []
    for name in ("FPDF_ClosePage", "FPDFText_ClosePage", "FPDF_CloseDocument"):
        real = getattr(raw, name)

        def spy(*args, _real=real, _name=name):
            calls.append((_name, threading.current_thread().name, pdf.held()))
            return _real(*args)
        monkeypatch.setattr(raw, name, spy)
    return calls


def tracked():
    from pypdfium2.internal import bases
    return {t: set(s) for t, s in bases.ObjectTracker.items() if s}


def left_open(before) -> dict:
    """What's open now that wasn't before (earlier tests' strays may close meanwhile)."""
    return {t: s - before.get(t, set()) for t, s in tracked().items() if s - before.get(t, set())}


def test_every_close_holds_the_lock(tmp_path, spies, caplog):
    """Each helper closes all it opened, on a thread holding the lock, while another thread runs
    the garbage collector over and over; nothing is left open and pypdfium2 never warns."""
    from prose import pdfengine as pdf
    path = figure(tmp_path)
    with open(path, "rb") as fh:
        data = fh.read()
    gc.collect()
    before = tracked()
    stop = threading.Event()

    def collect():
        while not stop.is_set():
            junk = []
            junk.append(junk)
            gc.collect()
    collector = threading.Thread(target=collect, name="collector", daemon=True)
    collector.start()
    caplog.set_level(logging.WARNING, logger="pypdfium2")
    try:
        for _ in range(5):
            for src in (path, data):
                assert pdf.page_count(src) == 2
                assert not left_open(before)
                assert len(pdf.sizes(src)) == 2 and not left_open(before)
                assert abs(pdf.page_size(src, 1)[0] - 120 / 25.4 * 72) < 0.01 and not left_open(before)
                im = pdf.render_pil(src, 2, scale=1.0)
                assert abs(im.size[0] - 120 / 25.4 * 72) <= 1 and not left_open(before)
                assert pdf.render_png(src, 1, scale=0.5).startswith(b"\x89PNG") and not left_open(before)
                text = pdf.text_bounded(src, {1: (0, 0, 400, 400), 2: (0, 0, 400, 400)})
                assert "page 2" in text[2] and not left_open(before)
                nums = pdf.margin_numbers(src, [1], 15 / 25.4 * 72)
                assert [n for n, _ in nums[1]] == [1, 2, 3, 4, 5, 6] and not left_open(before)
                assert isinstance(pdf.metadata(src), dict) and not left_open(before)
                with pdf.open_pdf(src) as h:
                    page = h.page(1)
                    assert h.textpage(page).count_chars() > 0
                assert not left_open(before)
    finally:
        stop.set()
        collector.join()
    gc.collect()
    closes = [c for c in spies if c[0] != "FPDF_CloseDocument"]
    assert closes and len([c for c in spies if c[0] == "FPDF_CloseDocument"]) >= 90
    assert all(held for _name, _thread, held in spies), [c for c in spies if not c[2]][:5]
    assert not [r for r in caplog.records if "kids weakrefs" in r.getMessage()]


def test_a_stray_waits_for_the_lock(tmp_path, spies):
    """A page left to the collector (as code outside prose/pdfengine.py could leave one) isn't closed by
    a collector running on a thread without the lock: it waits, and the lock's next holder
    closes it, before its document."""
    import pypdfium2 as pdfium

    from prose import pdfengine as pdf
    path = figure(tmp_path)
    with pdf.LOCK:
        doc = pdfium.PdfDocument(path)
        page = doc[0]
        page.get_size()
        del page   # (pypdfium2's page refers to itself: only the collector frees it)
    holding, release = threading.Event(), threading.Event()

    def hold():
        with pdf.LOCK:
            holding.set()
            release.wait(10)
    t = threading.Thread(target=hold, name="holder")
    t.start()
    holding.wait(10)
    queued = pdf.STATS["queued"]
    gc.collect()   # (this thread doesn't hold the lock: the page waits)
    assert pdf.STATS["queued"] == queued + 1
    assert not [c for c in spies if c[0] == "FPDF_ClosePage"]
    release.set()
    t.join()
    assert pdf.page_count(path) == 2   # (the next holder closes the stray on its way in)
    assert [c[0] for c in spies][:2] == ["FPDF_ClosePage", "FPDF_CloseDocument"]
    with pdf.LOCK:
        doc.close()
    assert all(held for _n, _t, held in spies)
    assert not tracked().get(type(doc))


def test_unreadable_pdf(tmp_path):
    """A PDF prose can't read raises PdfError, a ValueError (so the local server answers "not
    found" instead of printing a trace for each request); a page past the end too."""
    from prose import pdf   # (through the PDF helper)
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.7\nnot really a PDF")
    with pytest.raises(pdf.PdfError):
        pdf.render_png(str(bad))
    assert issubclass(pdf.PdfError, ValueError)
    with pytest.raises(pdf.PdfError):
        pdf.render_pil(figure(tmp_path), 3)
    with pytest.raises(FileNotFoundError):
        pdf.page_count(str(tmp_path / "missing.pdf"))


def test_soak(tmp_path):
    """Four threads laying out, drawing and measuring pages of figures that embed PDFs, two more
    making garbage, for 30 s: no crash (it crashed the code before prose/pdf.py every time); since Stage 3 through the PDF helper."""
    env = {**os.environ, "PROSE_CACHE": str(tmp_path / "cache"), "PROSE_HOME": str(tmp_path / "home")}
    run = subprocess.run([PYTHON, os.path.join(ROOT, "tests", "pdfium_soak.py"), "30", str(tmp_path / "soak")],
                         capture_output=True, text=True, env=env, timeout=400)
    assert run.returncode == 0, (run.returncode, run.stdout[-2000:], run.stderr[-2000:])
    assert "SOAK ok" in run.stdout
