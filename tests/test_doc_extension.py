"""prose's documents are .pwf ("prose writing file"); older .prose documents open everywhere a document
opens and Save keeps them under their own names, as Word keeps a .doc a .doc until Save As. Figures
from mosaic are found beside their mosaic document whether it's .mff or an older .mosaic."""
import os
import subprocess
import time

import pytest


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
    return prose.app.api.Api()


def payload(text: str) -> dict:
    doc = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [{"t": "Para", "c": [{"t": "Str", "c": text}]}]}
    return {"pandoc": doc, "review": {"comments": {}}, "references": [], "settings": {"journal": "nature"}, "assets": [],
            "words": 1, "suggestedName": "Grafting paper"}


def test_one_new_extension_and_the_older_one():
    from prose import constants
    assert constants.DOC_EXT == ".pwf" and constants.LEGACY_DOC_EXTS == (".prose",)
    assert constants.DOC_EXTS == (".pwf", ".prose")
    assert constants.is_document("/a/Paper.pwf") and constants.is_document("/a/Paper.PROSE") and not constants.is_document("a.docx")
    assert constants.doc_stem("Paper v2.prose") == "Paper v2" and constants.doc_stem("Paper.docx") == "Paper.docx"
    assert constants.with_doc_ext("/a/Paper") == "/a/Paper.pwf" and constants.with_doc_ext("/a/Paper.prose") == "/a/Paper.prose"
    assert constants.MOSAIC_EXT == ".mff" and constants.MOSAIC_EXTS == (".mff", ".mosaic", ".figasm")


def test_a_new_document_saves_as_pwf_and_save_as_offers_pwf(api, tmp_path, monkeypatch):
    asked = []

    def save_box(name, types):
        asked.append((name, types))
        return str(tmp_path / "Grafting paper")   # (typed without an ending)
    monkeypatch.setattr(api, "_dialog_save", save_box)
    ws = api.new_document()["docId"]
    res = api.save_document(ws, payload("New."))
    assert res["path"] == str(tmp_path / "Grafting paper.pwf") and os.path.isfile(res["path"])
    assert asked[0][0] == "Grafting paper.pwf" and asked[0][1] == ("prose documents (*.pwf)",)
    # A copy of a version, and a document made from this one (its supplement): .pwf
    assert api.write_linked_document(ws, None, "S", payload("Supp."), str(tmp_path / "Grafting paper – SI"))["path"] \
        == str(tmp_path / "Grafting paper – SI.pwf")
    assert api.hello()["docExt"] == ".pwf" and api.hello()["docExts"] == [".pwf", ".prose"] \
        and api.hello()["mosaicExts"] == [".mff", ".mosaic", ".figasm"]


def test_an_older_document_opens_and_saves_under_its_own_name(api, tmp_path, monkeypatch):
    old = str(tmp_path / "Old paper.prose")
    ws = api.new_document()["docId"]
    api.save_document(ws, payload("Old."), old)
    opened = api.open_document(old)
    assert opened["path"] == old and opened["name"] == "Old paper"
    res = api.save_document(opened["docId"], {**payload("Changed."), "settings": {"journal": "nature", **opened["settings"]}},
                            old, expected=opened["stamp"])
    assert res["path"] == old and sorted(n for n in os.listdir(tmp_path) if "paper" in n) == ["Old paper.prose"]
    assert api.prefs_get()["recent"][0] == old
    # Rename keeps .prose (typed with it too); Save As offers .pwf, and a .prose typed there stays
    assert api.rename_document(old, "Older paper") == {"path": str(tmp_path / "Older paper.prose"), "name": "Older paper"}
    old = str(tmp_path / "Older paper.prose")
    assert api.rename_document(old, "Older paper.prose")["path"] == old
    asked = []
    monkeypatch.setattr(api, "_dialog_save", lambda name, types: asked.append(name) or str(tmp_path / "Kept old.prose"))
    res = api.save_document(opened["docId"], {**payload("As."), "suggestedName": "Older paper"}, old, save_as=True)
    assert asked == ["Older paper.pwf"] and res["path"] == str(tmp_path / "Kept old.prose")
    assert os.path.isfile(old)   # (the file saved as another stays as it was)


def test_open_offers_both_extensions(api, monkeypatch):
    seen = []
    monkeypatch.setattr(api, "_dialog_open", lambda types: seen.append(types) or None)
    api.choose_file("document")
    api.choose_file("other")
    api.open_document()
    assert "*.pwf;*.prose;*.docx" in seen[0][0]
    assert seen[1] == seen[2] == ("prose documents (*.pwf;*.prose)",)


@pytest.mark.parametrize("ext", [".pwf", ".prose"])
def test_each_extension_comes_from_the_finder_and_another_prose(api, tmp_path, ext):
    from prose.app import singleinstance
    path = str(tmp_path / f"sent{ext}")
    assert api._system_open([path]) == [] and api.launch_documents() == [path]
    got = []
    srv = singleinstance.listen(got.extend)   # (Windows and Linux: a prose started with it hands it over)
    try:
        assert srv is not None and singleinstance.hand_over([path]) is True
        for _ in range(100):
            if got:
                break
            time.sleep(0.02)
        assert got == [path]
    finally:
        singleinstance.release(srv)


def test_a_figures_mosaic_document_is_found_by_any_extension(tmp_path, monkeypatch):
    from prose import constants, journalfigs
    monkeypatch.setattr(constants, "SETTINGS_DIR", str(tmp_path / "settings"))
    for ext in (".mff", ".mosaic", ".figasm"):
        folder = tmp_path / ext[1:]
        folder.mkdir()
        (folder / "fig.pdf").write_bytes(b"%PDF")
        (folder / f"fig{ext}").write_bytes(b"zip")
        assert journalfigs.source_of(str(folder / "fig.pdf")) == str(folder / f"fig{ext}")
        assert journalfigs.copy_paths(str(folder / f"fig{ext}"), "cell") == (str(folder / f"fig_cell{ext}"), str(folder / "fig_cell.pdf"))
    both = tmp_path / "both"
    both.mkdir()
    for name in ("fig.pdf", "fig.mosaic", "fig.mff"):
        (both / name).write_bytes(b"x")
    assert journalfigs.source_of(str(both / "fig.pdf")) == str(both / "fig.mff")   # (the .mff first)


MAKE = r'''
import sys
from mosaic import docfile, model
doc = model.new_document("fig")
doc["pages"][0]["alt"] = "A described page."
doc["pages"][0]["preset"] = {"journal": "Nature", "type": "Double column"}
lab = model.text_item("a", 10, 10, size=8.0, bold=True, font="Helvetica")
lab["panel_label"] = True
doc["pages"][0]["items"] = [lab]
docfile.save(doc, sys.argv[1])
'''


def mosaic_knows_mff(mosaic: str) -> bool:
    from prose import journalfigs
    out = subprocess.run([mosaic, "export", "--help"], capture_output=True, text=True, env=journalfigs._env(), timeout=60).stdout
    return ".mff" in out


@pytest.mark.parametrize("ext", [".mff", ".mosaic"])
def test_figures_from_mosaic_documents_of_either_extension(tmp_path, monkeypatch, ext):
    """Alt text (`mosaic info`) and the journal's copy (`mosaic export --journal --copy`) for a figure
    whose document is .mff or an older .mosaic: the copy named like its document."""
    from prose import constants, figalt, journalfigs, tools
    mosaic = journalfigs.find_mosaic()
    if not mosaic:
        pytest.skip("mosaic's command line (with --journal) isn't installed")
    if ext == ".mff" and not mosaic_knows_mff(mosaic):
        pytest.skip("this mosaic is older than .mff (set PROSE_MOSAIC to a newer one)")
    monkeypatch.setattr(constants, "SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MOSAIC_HOME", str(tmp_path / "mosaic-home"))
    src = tmp_path / f"main_figures_v1{ext}"
    env = journalfigs._env()
    subprocess.run([tools.env_python(mosaic), "-c", MAKE, str(src)], check=True, capture_output=True, env=env, timeout=120)
    subprocess.run([mosaic, "export", str(src), "-f", "pdf"], check=True, capture_output=True, env=env, timeout=300)
    pdf = str(tmp_path / "main_figures_v1.pdf")
    assert journalfigs.source_of(pdf) == str(src)
    assert figalt.alt_texts(pdf).get(1) == "A described page."
    got = journalfigs.prepare([{"id": "f1", "original": pdf, "page": 1, "journalCopy": ""}], "cell", "Cell")
    assert got["made"] == ["main_figures_v1_cell.pdf"], got
    assert (tmp_path / f"main_figures_v1_cell{ext}").is_file()
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("main_figures_v1")) == \
        sorted([f"main_figures_v1{ext}", "main_figures_v1.pdf", f"main_figures_v1_cell{ext}", "main_figures_v1_cell.pdf"])
    assert journalfigs.state(str(src), "cell", pdf) == "current"
