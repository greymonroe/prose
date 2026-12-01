"""Figures placed from a file follow it: a re-export updates each figure from its own page of the file
(figures can be pages of one PDF, as a mosaic document's export is), and a figure showing a journal's
copy follows the copy's file."""
import os

import pytest


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    w = prose.workspace.Workspace()
    yield w
    w.close()


def two_pages(path, sizes):
    import typst
    src = path.with_suffix(".typ")
    src.write_text("\n".join(f'#page(width: {w}mm, height: {h}mm, margin: 0pt)[#rect(width: 100%, height: 100%, fill: luma(200))]'
                             for w, h in sizes))
    path.write_bytes(typst.compile(str(src), format="pdf"))


def test_each_figure_from_its_own_page(ws, tmp_path):
    pdf = tmp_path / "main_figures_v1.pdf"
    two_pages(pdf, [(180, 100), (90, 60)])
    one, two = ws.add_figure(str(pdf), 1), ws.add_figure(str(pdf), 2)
    figs = [{"id": "a", "asset": one["asset"], "original": str(pdf), "page": 1}, {"id": "b", "asset": two["asset"], "original": str(pdf), "page": 2}]
    assert ws.check_links(figs) == []
    two_pages(pdf, [(180, 110), (90, 70)])   # (exported again)
    ups = ws.check_links(figs)
    assert [(u["id"], u["page"], u["height"]) for u in ups] == [("a", 1, 110.0), ("b", 2, 70.0)]


def test_unchanged_files_not_read_again(ws, tmp_path, monkeypatch):
    """The figures are looked at every few seconds: a file whose size and time haven't changed isn't
    read again; one rewritten (even to the same size) is."""
    import prose.workspace as w
    f = tmp_path / "fig.png"
    f.write_bytes(b"a" * 1000)
    reads = []
    real = w.hashlib.sha256
    monkeypatch.setattr(w.hashlib, "sha256", lambda *a: reads.append(1) or real(*a))
    first = w.sha256_of(str(f))
    assert w.sha256_of(str(f)) == first and len(reads) == 1, "the second look reads nothing"
    f.write_bytes(b"b" * 1000)
    st = os.stat(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert w.sha256_of(str(f)) != first and len(reads) == 2


def test_crashed_work_folders_swept_running_ones_kept(ws, tmp_path):
    """A working folder a prose left when it crashed (its lock free) goes; one a running prose holds
    (this one, or another's) stays; one from before the locks goes once it's a day old."""
    import subprocess
    import sys
    import time

    import prose.workspace as w
    root = os.path.dirname(ws.dir)
    crashed = os.path.join(root, "crashed1")
    os.makedirs(os.path.join(crashed, "assets"))
    open(os.path.join(crashed, "owner.lock"), "w").close()
    old = os.path.join(root, "before-locks")
    os.makedirs(old)
    os.utime(old, (time.time() - 3 * 86400,) * 2)
    young = os.path.join(root, "being-made")
    os.makedirs(young)
    # (another prose, running: it holds its own folder's lock)
    other = os.path.join(root, "other-running")
    os.makedirs(other)
    code = ("import os, sys, time; sys.path.insert(0, sys.argv[2]); from prose.oslock import try_lock; "
            "fd = os.open(os.path.join(sys.argv[1], 'owner.lock'), os.O_RDWR | os.O_CREAT); assert try_lock(fd); print('held', flush=True); time.sleep(30)")
    proc = subprocess.Popen([sys.executable, "-c", code, other, os.path.dirname(os.path.dirname(w.__file__))], stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "held"
        assert w.sweep() == 2
        assert sorted(os.listdir(root)) == sorted([os.path.basename(ws.dir), "being-made", "other-running"])
    finally:
        proc.kill()
        proc.wait()
    assert w.sweep() == 1 and not os.path.exists(other), "once that prose has stopped"
    assert os.path.isdir(ws.assets), "this prose's own kept"
