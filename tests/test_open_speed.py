"""Opening a document quickly: what's on the way to
the text and the pages is counted, not timed, so these hold on a busy computer too.

- A PDF figure's pictures are kept between documents and sessions (workspace.PreviewCache): opening
  a document again draws none of its figures again (they were the PDF helper's slowest work on open).
- The PDF helper is started once, in the background, as prose starts (pdf.warm), and the pages'
  first request uses that helper rather than starting another.
- The launch's moments for the log line (launchclock.py): given once, in order.
- The editor asks for the Finder's documents before it makes a blank document (app.js start).
"""
import os
import re
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def figure(folder, name="fig", pages=2):
    import typst
    src = folder / f"{name}.typ"
    src.write_text('#set page(width: 120mm, height: 90mm, margin: 15mm)\n'
                   + "\n#pagebreak()\n".join(f"Figure page {p + 1}." for p in range(pages)))
    out = folder / f"{name}.pdf"
    out.write_bytes(typst.compile(str(src), format="pdf"))
    return str(out)


@pytest.fixture()
def counted(monkeypatch, tmp_path):
    """The preview cache in a folder of the test's own, and every page drawn counted."""
    from prose import pdf, workspace
    cache = workspace.PreviewCache(str(tmp_path / "previews"))
    monkeypatch.setattr(workspace, "preview_cache", cache)
    drawn = []
    real = pdf.render_png

    def render_png(src, page, scale=2.0):
        drawn.append((os.path.basename(src), page, scale))
        return real(src, page, scale=scale)
    monkeypatch.setattr(pdf, "render_png", render_png)
    return cache, drawn


def test_a_figure_is_drawn_once_for_every_document_that_shows_it(tmp_path, counted):
    from prose.workspace import Workspace
    cache, drawn = counted
    src = figure(tmp_path, pages=2)
    one, two = Workspace(), Workspace()
    try:
        name = one.add_figure(src)["asset"]
        assert two.add_figure(src)["asset"] == name   # (named by its content: the same in both)
        a, kind = one.preview(name, 1, 2)
        assert kind == "image/png" and open(a, "rb").read(8) == b"\x89PNG\r\n\x1a\n"
        assert len(drawn) == 1
        # The same figure in another document (the document opened again): not drawn again
        b, _ = two.preview(name, 1, 2)
        assert b == a and len(drawn) == 1
        one.close()   # (closing a document leaves its figures' pictures for the next)
        assert os.path.isfile(a) and two.preview(name, 1, 2)[0] == a and len(drawn) == 1
        # Another page or size is a picture of its own
        two.preview(name, 2, 2)
        two.preview(name, 1, 1)
        assert len(drawn) == 3
    finally:
        one.close()
        two.close()


def test_a_changed_figure_is_drawn_again(tmp_path, counted):
    """The picture's name has the figure's content and size in it: another figure is another picture."""
    from prose.workspace import Workspace
    cache, drawn = counted
    ws = Workspace()
    try:
        a = ws.add_figure(figure(tmp_path, "a", pages=1))["asset"]
        b = ws.add_figure(figure(tmp_path, "b", pages=3))["asset"]
        assert ws.preview(a, 1, 2)[0] != ws.preview(b, 1, 2)[0]
        assert len(drawn) == 2
    finally:
        ws.close()


def test_the_least_recently_used_pictures_go_past_the_limit(tmp_path):
    from prose.workspace import PreviewCache
    folder = tmp_path / "previews"
    folder.mkdir()
    cache = PreviewCache(str(folder))
    cache.MAX_MB, cache.KEEP_MB = 0.003, 0.002   # (3 kB; down to 2)
    for i in range(5):
        p = folder / f"x{i}.png"
        p.write_bytes(b"0" * 1000)
        os.utime(p, (time.time() - 100 + i, time.time() - 100 + i))
    (folder / "x0.png").touch()   # (just used: kept)
    assert cache.trim(str(folder)) == 3
    assert sorted(os.listdir(folder)) == ["x0.png", "x4.png"]
    assert cache.trim(str(folder)) == 0   # (under the limit: nothing goes)


def test_the_pdf_helper_starts_once_in_the_background(monkeypatch, tmp_path):
    """pdf.warm starts the helper as prose starts; the first pages' request uses it, so only one
    helper process is ever started."""
    from prose import pdf
    monkeypatch.setattr(pdf, "HELPER", pdf.Helper())
    monkeypatch.setattr(pdf, "_INPROCESS", False)
    started = []
    real = subprocess.Popen

    def popen(args, *a, **k):
        if "prose.pdfengine" in " ".join(map(str, args)):
            started.append(args)
        return real(args, *a, **k)
    monkeypatch.setattr(pdf.subprocess, "Popen", popen)
    try:
        t = pdf.warm()
        t.join(30)
        assert pdf.HELPER.proc is not None and len(started) == 1
        assert pdf.page_count(figure(tmp_path, pages=2)) == 2
        assert len(started) == 1
        pdf.warm().join(30)   # (again: the helper running is left as it is)
        assert len(started) == 1
    finally:
        pdf.HELPER.close()
        pdf.HELPER.stop()


def test_the_launch_moments_are_given_once_and_in_order():
    """launchclock.take(): the process's start (the system's, on a Mac), prose's own start and the
    first window's, in epoch ms; for the first window's editor only."""
    code = ("import sys, time; sys.path.insert(0, sys.argv[1]); time.sleep(0.2)\n"
            "from prose import launchclock as c; c.mark('main'); time.sleep(0.05); c.mark('window')\n"
            "a = c.take(); b = c.take(); now = round(time.time() * 1000)\n"   # (rounded to the ms, as the moments are)
            "print(a['process'] <= a['main'] <= a['window'] <= now, b is None, a['main'] - a['process'] >= 150 if sys.platform == 'darwin' else True)")
    out = subprocess.run([sys.executable, "-c", code, ROOT], capture_output=True, text=True, timeout=60)
    assert out.stdout.split() == ["True", "True", "True"], out.stderr


def test_the_finders_documents_are_asked_for_before_a_blank_document_is_made():
    """app.js start(): a window prose starts with nothing of its own asks for the Finder's documents
    first and opens them, making a blank document only when there are none (a blank document made
    first was typeset, then thrown away, holding up the document's own pages). The in-app check is
    the self-test's WINDOWS line; this keeps the order from coming undone unnoticed."""
    src = open(os.path.join(ROOT, "editor", "src", "app.js"), encoding="utf-8").read()
    start = src[src.index("  async start() {"):src.index("  createState(doc) {")]
    ask = start.index('launched = await call("launch_documents")')
    opened = start.index("await this.openFromSystem(launched, true)")
    blank = start.index("await this.newDocument(true);\n      if (params.get(\"new\"))")
    assert ask < opened < blank
    assert re.search(r"else if \(launched\.length\) \{\s*await this\.openFromSystem\(launched, true\);", start)
