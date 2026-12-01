"""The export panel's progress: each export moves the bar forward through named steps to the end,
and Cancel stops it part-way (during the LaTeX compile check too) without leaving a file."""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_journals import editor_json  # noqa: E402

REFS = [{"id": "smith2020", "type": "article-journal", "title": "A made-up paper", "author": [{"family": "Smith", "given": "Alice"}],
         "issued": {"date-parts": [[2020]]}, "container-title": "Journal of Examples"},
        {"id": "jones2019", "type": "book", "title": "A made-up book", "author": [{"family": "Jones", "given": "Bob"}],
         "issued": {"date-parts": [[2019]]}, "publisher": "Example Press"}]


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.app.api
    import prose.constants
    import prose.recovery
    import prose.versions
    import prose.workspace
    for m in (prose.constants, prose.workspace, prose.recovery, prose.versions, prose.app.api):
        importlib.reload(m)
    import typst
    a = prose.app.api.Api()
    doc_id = a.new_document()["docId"]
    ws = a.workspace(doc_id)
    src = tmp_path / "fig.typ"
    src.write_text('#set page(width: 180mm, height: 120mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))')
    open(os.path.join(ws.assets, "0123abcd.pdf"), "wb").write(typst.compile(str(src), format="pdf"))
    a.doc_id = doc_id
    yield a
    for w in list(a.workspaces.values()):
        w.close()


@pytest.mark.parametrize("kind", ["latex", "docx", "pdf"])
def test_progress_moves_forward_through_named_steps(api, tmp_path, kind):
    from prose import exporting
    seen = []
    progress = exporting.Progress(on_change=lambda f, step: seen.append((f, step)))
    data = editor_json()
    out = str(tmp_path / f"paper.{'zip' if kind == 'latex' else kind}")
    api._export_now(api.doc_id, kind, data["pandoc"], {"journal": "nature", "cites": True}, REFS, out, progress)
    fractions = [f for f, _ in seen]
    assert fractions == sorted(fractions), "never backwards"
    assert fractions[0] == 0.0 and fractions[-1] == 1.0
    steps = {s for _, s in seen}
    expected = {"latex": ["Copying figure 1 of 1", "Writing the LaTeX", "Checking that the LaTeX compiles: first pass", "Zipping the package"],
                "docx": ["Preparing figure 1 of 1", "Converting to Word", "Setting the journal's styles and fonts", "Saving the Word file"],
                "pdf": ["Preparing the text", "Typesetting the pages", "Saving the PDF"]}[kind]
    assert set(expected) <= steps, steps
    assert os.path.isfile(out)


def test_panel_calls_report_progress_then_the_result(api, tmp_path):
    data = editor_json()
    out = str(tmp_path / "panel.zip")
    job = api.export_start(api.doc_id, "latex", data["pandoc"], {"journal": "nature", "cites": True}, REFS, "paper", out)
    assert job["path"] == out
    shown = []
    for _ in range(600):
        st = api.export_status(job["job"])
        shown.append(st["fraction"])
        if st["done"]:
            break
        time.sleep(0.05)
    assert st["done"] and st["result"]["pdf"] is True and st["fraction"] == 1.0
    assert shown == sorted(shown) and len(set(shown)) > 3, "the bar moved, forwards only"
    assert os.path.isfile(out)


def test_cancel_during_the_compile_check_leaves_no_file(api, tmp_path):
    data = editor_json()
    out = str(tmp_path / "cancelled.zip")
    job = api.export_start(api.doc_id, "latex", data["pandoc"], {"journal": "nature", "cites": True}, REFS, "paper", out)
    for _ in range(600):
        st = api.export_status(job["job"])
        if "compiles" in st["step"] or st["done"]:
            break
        time.sleep(0.02)
    assert "compiles" in st["step"], st
    api.export_cancel(job["job"])
    for _ in range(300):
        st = api.export_status(job["job"])
        if st["done"]:
            break
        time.sleep(0.05)
    assert st["done"] and st["cancelled"] and not st["result"]
    assert not os.path.exists(out) and not os.path.exists(out + ".tmp")
