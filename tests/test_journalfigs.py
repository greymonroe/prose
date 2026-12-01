"""Figures from mosaic in the journal's look: the journal's copy of a figure's mosaic document, its
panel labels as the journal draws them, made by mosaic beside it (main_figures_v1_cell.mosaic and
.pdf); the author's own files never written over; a copy made again when the author exports their
figure again, unless it was changed in mosaic since. (Needs mosaic's command line: skipped without.)"""
import os
import subprocess

import pytest

from prose import journalfigs

MOSAIC = journalfigs.find_mosaic()
pytestmark = pytest.mark.skipif(not MOSAIC, reason="mosaic's command line (with --journal) isn't installed")

MAKE = r'''
import sys
from mosaic import docfile, model
from mosaic.journals import MM
out, pages, letters = sys.argv[1], int(sys.argv[2]), sys.argv[3]
doc = model.new_document("fig")
doc["pages"] = []
for i in range(pages):
    p = model.new_page(f"Figure {i + 1}", 180 * MM, 60 * MM)
    p["preset"] = {"journal": "Nature", "type": "Double column"}
    p["items"] = [model.text_item(ch, 10 + 40 * k, 10, size=8.0, bold=True, font="Helvetica") for k, ch in enumerate(letters)]
    doc["pages"].append(p)
docfile.save(doc, out)
'''


@pytest.fixture()
def figs(tmp_path, monkeypatch):
    """main_figures_v1.mosaic (two Nature pages, labels a and b) and its PDF, as the author exported it."""
    from prose import constants
    monkeypatch.setattr(constants, "SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MOSAIC_HOME", str(tmp_path / "mosaic-home"))
    folder = tmp_path / "Figures"
    folder.mkdir()
    src = folder / "main_figures_v1.mosaic"

    def make(pages=2, letters="ab", export=True):
        py = os.path.join(os.path.dirname(MOSAIC), "python")
        subprocess.run([py, "-c", MAKE, str(src), str(pages), letters], check=True, capture_output=True)
        if export:
            subprocess.run([MOSAIC, "export", str(src), "-f", "pdf"], check=True, capture_output=True)
    make()
    return folder, src, make


def figures(folder, journal_copy=""):
    pdf = str(folder / "main_figures_v1.pdf")
    return [{"id": "fig-one", "original": pdf, "page": 1, "journalCopy": journal_copy},
            {"id": "fig-two", "original": pdf, "page": 2, "journalCopy": journal_copy}]


def test_the_copy_is_made_beside_and_the_authors_files_stay(figs):
    folder, src, _ = figs
    own = {p: open(p, "rb").read() for p in (src, folder / "main_figures_v1.pdf")}
    res = journalfigs.prepare(figures(folder), "cell", "Cell")
    copy, pdf = folder / "main_figures_v1_cell.mosaic", folder / "main_figures_v1_cell.pdf"
    assert copy.exists() and pdf.exists()
    assert res["made"] == ["main_figures_v1_cell.pdf"]
    assert [(f["id"], f["show"], f["journalCopy"]) for f in res["figures"]] == [("fig-one", str(pdf), str(pdf)), ("fig-two", str(pdf), str(pdf))]
    assert all(open(p, "rb").read() == b for p, b in own.items()), "the author's own files untouched"
    assert journalfigs.state(str(src), "cell", str(folder / "main_figures_v1.pdf")) == "current"
    # Check for Submission: the labels need Cell's copy; Nature's are the author's own
    states = journalfigs.label_states(figures(folder), "cell", "Cell")
    assert states["mosaic"] and [f["needs"] for f in states["figures"]] == [True, True]
    assert [f["needs"] for f in journalfigs.label_states(figures(folder), "nature", "Nature")["figures"]] == [False, False]


def test_already_the_journals_look_no_copy(figs):
    folder, _, _ = figs
    res = journalfigs.prepare(figures(folder), "nature", "Nature")
    assert res["made"] == [] and not (folder / "main_figures_v1_nature.mosaic").exists()
    assert {f["show"] for f in res["figures"]} == {str(folder / "main_figures_v1.pdf")}
    assert {f["journalCopy"] for f in res["figures"]} == {""}


def test_made_again_when_the_author_exports_again_unless_changed_in_mosaic(figs):
    folder, src, make = figs
    pdf = folder / "main_figures_v1_cell.pdf"
    journalfigs.prepare(figures(folder), "cell", "Cell")
    made_at = os.stat(pdf).st_mtime_ns
    # As it was: used again, not made again
    assert journalfigs.prepare(figures(folder, str(pdf)), "cell", "Cell")["made"] == []
    assert os.stat(pdf).st_mtime_ns == made_at
    assert journalfigs.stale_copies(figures(folder, str(pdf))) == []
    # The author changes the figure and exports it again: the copy is out of date, and made again
    make(letters="abc")
    assert journalfigs.stale_copies(figures(folder, str(pdf))) == ["fig-one", "fig-two"]
    assert journalfigs.prepare(figures(folder, str(pdf)), "cell", "Cell")["made"] == ["main_figures_v1_cell.pdf"]
    # A copy changed in mosaic since is left as it is, and the author told
    with open(folder / "main_figures_v1_cell.mosaic", "ab") as fh:
        fh.write(b" ")
    make(letters="abcd")
    res = journalfigs.prepare(figures(folder, str(pdf)), "cell", "Cell")
    assert res["made"] == [] and any("was changed after prose made it" in n for n in res["notes"])
    assert {f["journalCopy"] for f in res["figures"]} == {str(pdf)}, "the figures still show it"


def test_pages_that_dont_match_and_figures_not_from_mosaic(figs, tmp_path):
    folder, src, make = figs
    make(pages=1, export=False)   # (the document now one page; its PDF still two)
    loose = tmp_path / "plot.pdf"
    loose.write_bytes((folder / "main_figures_v1.pdf").read_bytes())
    res = journalfigs.prepare(figures(folder) + [{"id": "fig-r", "original": str(loose), "page": 1}], "cell", "Cell")
    assert res["made"] == [] and res["figures"] == []
    assert any("which page is which isn't certain" in n for n in res["notes"])
    assert any("1 figure isn’t from a mosaic document" in n for n in res["notes"])


def test_without_mosaic_the_figures_stay(figs, monkeypatch):
    folder, _, _ = figs
    monkeypatch.setattr(journalfigs, "find_mosaic", lambda: None)
    res = journalfigs.prepare(figures(folder), "cell", "Cell")
    assert res["figures"] == [] and "wasn't found" in res["notes"][0]
