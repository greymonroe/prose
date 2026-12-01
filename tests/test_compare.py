"""Compare with a Word file: a document against its own Word export read back in (as a co-author's
file comes back) shows no changes, then a co-author's edits there show as just those changes."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "editor", "tests", "fixtures", "sample.md")
NODE = os.path.join(os.path.dirname(sys.executable), "node")


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import prose.app.api
    importlib.reload(prose.app.api)
    a = prose.app.api.Api()
    yield a
    for ws in list(a.workspaces.values()):
        ws.close()


def compare(original, revised, word_side, references=()):
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "compare-json.mjs")],
                         input=json.dumps({"original": original, "revised": revised, "wordSide": word_side, "references": list(references)}),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def sample_doc(api, tmp_path):
    """The sample paper as the editor has it, with its figure in a document's folder."""
    import typst

    from prose import pandoc_io
    doc_id = api.new_document()["docId"]
    ws = api.workspace(doc_id)
    src = tmp_path / "fig.typ"
    src.write_text('#set page(width: 180mm, height: 120mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))[A test figure]')
    (tmp_path / "fig.pdf").write_bytes(typst.compile(str(src), format="pdf"))
    import shutil
    shutil.copyfile(tmp_path / "fig.pdf", os.path.join(ws.assets, "0123abcd.pdf"))
    pd = pandoc_io.md_to_json(open(SAMPLE).read())
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return doc_id, ws, json.loads(out)["pandoc"]


def test_its_own_word_export_shows_no_changes_and_edits_show(api, tmp_path):
    from prose import exporting
    doc_id, ws, pd = sample_doc(api, tmp_path)
    refs = [{"id": "smith2020", "type": "article-journal", "title": "A paper", "author": [{"family": "Smith", "given": "A"}],
             "issued": {"date-parts": [[2020]]}, "container-title": "J"},
            {"id": "jones2019", "type": "book", "title": "A book", "author": [{"family": "Jones", "given": "B"}],
             "issued": {"date-parts": [[2019]]}, "publisher": "P"}]
    docx = str(tmp_path / "back.docx")
    exporting.export_docx(ws, pd, {"journal": "nature", "cites": True}, refs, docx)
    back = api._word_into(docx, api.workspace(api.new_document()["docId"]))["pandoc"]
    same = compare(pd, back, "revised", refs)
    assert same["changes"] == 0, same["list"]
    # A co-author's edit in the Word file: a word changed, a sentence added
    text = json.dumps(back)
    assert '"shape"' in text
    edited = json.loads(text.replace('"shape"', '"form"', 1))
    edited["blocks"].append({"t": "Para", "c": [{"t": "Str", "c": "Added"}, {"t": "Space"}, {"t": "Str", "c": "later."}]})
    got = compare(pd, edited, "revised", refs)
    kinds = sorted((c["kind"], c["text"]) for c in got["list"])
    assert kinds == [("deletion", "shape"), ("insertion", "Added later."), ("insertion", "form")], got["list"]


def test_compare_start_names_each_side_and_says_how_to_show_them(api, tmp_path):
    """Review ▸ Compare…: the versions handed to the editor (one window) with what each side is
    called, older and newer, and the view chosen in the dialog (tracked changes unless side by side)."""
    from prose import docfile, pandoc_io
    other = str(tmp_path / "theirs.prose")
    theirs = pandoc_io.md_to_json("Their words.")
    tmp = api.workspace(api.new_document()["docId"])
    docfile.save(other, pandoc_io.json_to_md(theirs), {"comments": {}}, [], {"journal": "nature"}, tmp.assets, [], theirs)
    doc_id = api.new_document()["docId"]
    mine = pandoc_io.md_to_json("My words.")
    job = api.compare_start(doc_id, mine, [], {"journal": "nature"}, "mine", other, True, "", True, "beside")
    assert (job["oldName"], job["newName"], job["view"]) == ("mine", "theirs", "beside")
    assert job["original"] == mine
    back = api.compare_start(doc_id, mine, [], {"journal": "nature"}, "mine", other, False, "", True)
    assert (back["oldName"], back["newName"], back["view"]) == ("theirs", "mine", "tracked")
    assert back["revised"] == mine
