"""Making a journal of your own easily (prose/journalcreate.py): started from its reference style,
set up from its author guidelines (a saved page; no network), and its Word layout measured from its
publisher's class."""
import importlib.util
import json
import os

import pytest

from prose import exporting, journalcreate, journals, myjournals, pandoc_io
from prose.tools import tool
from test_myjournals import package

NATURE_CSL = open(os.path.join(pandoc_io.TEMPLATES, "csl", "nature.csl"), encoding="utf-8").read()
SIZES = {"depth_mm": 234, "types": [{"name": "Single column", "width_mm": 84}, {"name": "Double column", "width_mm": 174}]}
GUIDE = """<html><body><nav class="menu">Home</nav><h1>Instructions for authors</h1>
<h2>Research articles</h2><p>Research articles should not exceed 6,000 words. The abstract should be no more than 200 words.
Titles should be no more than 120 characters (including spaces). Please supply 3-6 keywords.</p>
<h2>Reviews</h2><p>Reviews can be up to 9,000 words, with up to 150 references.</p>
<h2>Figures</h2><p>Figures should be 85 mm (single column) or 175 mm (double column) wide, and no more than 235 mm high.
Photographs should be at least 300 dpi. Figures should be supplied as TIFF or EPS files.</p>
<h2>Statements</h2><p>A Data Availability Statement is required for all papers. Authors must declare any competing interests.</p>
</body></html>"""


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(myjournals, "_get", lambda url: None)   # (no network)
    monkeypatch.setattr(myjournals, "fetch_csl", lambda name: NATURE_CSL)   # (the style that would be downloaded on Save)
    journals.refresh_user()
    yield tmp_path / "home"
    monkeypatch.delenv("PROSE_HOME")
    journals.refresh_user()


def entry_from(draft, **more):
    """What the Add a Journal form sends back for a draft (app.js myJournalForm: read)."""
    return {"name": draft["name"], "manuscript": draft["manuscript"], "journal": draft["journal"], **SIZES, **more}


def test_found_by_name_or_issn_in_the_list_prose_carries():
    got = journalcreate.find_styles("1614-2942")
    assert got[0]["title"] == "Tree Genetics & Genomes" and got[0]["citations"] == "author and year" and got[0]["publisher"] == "Springer"
    assert journalcreate.find_styles("plant cell")[0]["title"] == "The Plant Cell"
    assert journalcreate.find_styles("") == []


def test_a_journal_started_from_its_reference_style_keeps_what_the_style_said(home):
    draft = journalcreate.start_from_style("the-plant-cell")
    assert draft["name"] == "The Plant Cell" and draft["manuscript"]["csl"] == {"name": "the-plant-cell"} and "id" not in draft
    with pytest.raises(ValueError):
        journalcreate.start_from_style("no-such-style-at-all")
    got = myjournals.save(entry_from({**draft, "name": "Plant Cell (mine)"}))
    j = myjournals.journal_of(got["entry"])
    assert j["name"] == "Plant Cell (mine)" and j["id"] == "plant_cell_mine"
    assert j["issn"] == {"print": "1040-4651", "online": "1531-298X"} and j["references"]["citations"] == "author-date"
    assert j["guidelines"].startswith("https://academic.oup.com/plcell")
    assert j["verified"]["status"] == "unverified" and j["sources"][0]["url"].endswith("/the-plant-cell")
    assert j["figures"]["types"][1]["width_mm"] == 174.0, "the form's sizes go into the file"
    assert journals.refresh_user()[got["key"]]["figure_depth_mm"] == 234.0


def test_guidelines_read_from_a_saved_page_and_the_kept_values_go_into_the_journal(home, tmp_path):
    page = tmp_path / "guide.html"
    page.write_text(GUIDE, encoding="utf-8")
    got = journalcreate.read_guidelines(str(page))
    by = {p["field"]: p for p in got["proposals"]}
    assert by["limits.main_text_words"]["value"] == 6000, "the research article's, not the review's"
    assert by["limits.abstract_words"]["value"] == 200 and by["limits.title_chars"]["value"] == 120
    assert [t["width_mm"] for t in by["figures.types"]["value"]] == [85.0, 175.0] and by["figures.depth_mm"]["value"] == 235.0
    assert by["limits.abstract_words"]["evidence"] == "The abstract should be no more than 200 words."
    # The person skips the title and changes the abstract to 250
    kept = [{**p, "value": 250} if p["field"] == "limits.abstract_words" else p for p in got["proposals"] if p["field"] != "limits.title_chars"]
    draft = journalcreate.apply_guidelines({"name": "Orchard Science"}, kept, got["source"])
    assert draft["name"] == "Orchard Science" and draft["depth_mm"] == 235.0 and draft["types"][0]["width_mm"] == 85.0
    j = draft["journal"]
    assert j["limits"]["limits"] == {"main_text_words": 6000, "abstract_words": 250, "keywords": 6}
    assert j["structure"]["keywords"] == {"min": 3, "max": 6}
    assert j["evidence"]["guidelines_read"]["fields"][0]["sentence"]
    saved = myjournals.save({"name": draft["name"], "manuscript": draft["manuscript"], "journal": j, "depth_mm": draft["depth_mm"],
                             "types": draft["types"]})
    pub = journals.refresh_user()[saved["key"]]
    assert pub["word_limits"]["limits"]["main_text_words"] == 6000 and pub["figure_widths_mm"] == {"single column": 85.0, "double column": 175.0}
    kinds = [s[0] for s in pub["structure"]["back"]]
    assert "data_availability" in kinds and "competing_interests" in kinds


def test_guidelines_into_a_journal_you_already_have(home, tmp_path):
    draft = journalcreate.start_from_style("the-plant-cell")
    myjournals.save(entry_from(draft))
    d = journalcreate.journal_draft("the_plant_cell")
    assert d["id"] == "the_plant_cell" and d["journal"]["issn"]["print"] == "1040-4651"
    page = tmp_path / "g.txt"
    page.write_text("Abstracts have a maximum length of 250 words, and must not contain reference citations. " * 3 + "\n" + "x " * 200)
    got = journalcreate.read_guidelines(str(page))
    new = journalcreate.apply_guidelines(d, got["proposals"], got["source"])
    assert new["journal"]["limits"]["limits"]["abstract_words"] == 250 and new["journal"]["issn"]["print"] == "1040-4651"
    assert new["types"][1]["width_mm"] == 174.0, "its sizes kept"


def test_reading_says_why_not_in_words(tmp_path):
    with pytest.raises(ValueError, match="Paste"):
        journalcreate.read_guidelines("")
    with pytest.raises(ValueError, match="isn't there"):
        journalcreate.read_guidelines(str(tmp_path / "gone.html"))
    (tmp_path / "empty.html").write_text("<html><body><p>Please enable JavaScript.</p></body></html>")
    with pytest.raises(ValueError, match="save it as a PDF"):
        journalcreate.read_guidelines(str(tmp_path / "empty.html"))


def test_measuring_says_what_it_needs(home, monkeypatch):
    myjournals.save(entry_from(journalcreate.start_from_style("the-plant-cell")))
    can = journalcreate.can_measure("the_plant_cell")
    assert can["ok"] is False and "publisher's LaTeX class" in can["why"]
    assert journalcreate.can_measure("nothing_here")["ok"] is False
    assert journalcreate.summary(None) == ""


def test_measuring_without_tectonic_says_so(home, tmp_path, monkeypatch):
    monkeypatch.setattr(myjournals, "try_latex", lambda ident: {"ok": True, "log": "", "why": ""})
    myjournals.save(entry_from(journalcreate.start_from_style("the-plant-cell")), latex_source=package(tmp_path))
    import prose.tools
    monkeypatch.setattr(prose.tools, "tool", lambda name: None)
    can = journalcreate.can_measure("the_plant_cell")
    assert can["ok"] is False and "Tectonic" in can["why"] and can["class"] == "tinyjournal"


def test_the_measuring_tool_still_runs_from_the_moved_code():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("measure_tool", os.path.join(root, "tools", "measure_journal_layout.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert callable(mod.main) and mod.measure is __import__("prose.layoutmeasure", fromlist=["measure"]).measure


@pytest.mark.skipif(not tool("tectonic"), reason="Tectonic isn't installed")
def test_a_journals_word_layout_is_measured_from_its_class_and_kept(home, tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(myjournals, "try_latex", lambda ident: {"ok": True, "log": "", "why": ""})
    myjournals.save(entry_from(journalcreate.start_from_style("the-plant-cell")), latex_source=package(tmp_path))
    assert journalcreate.can_measure("the_plant_cell")["ok"] is True
    steps = []
    p = exporting.Progress(on_change=lambda f, s: steps.append(s))
    got = journalcreate.measure_layout("the_plant_cell", p)
    assert got["class"] == "tinyjournal" and got["summary"].startswith(("A4", "US Letter"))
    j = myjournals.journal_of(next(e for e in myjournals.entries() if e["id"] == "the_plant_cell"))
    lay = j["word"]["layout"]
    assert lay["page"]["width_mm"] > 200 and "Measure Word Layout" in lay["measured_from"]
    assert any("Setting the sample" in s for s in steps)
    journals.refresh_user()
    assert exporting.layout_for("my_the_plant_cell")["page"] == lay["page"], "Word export uses it"
    # Cancel stops it, and nothing is kept
    q = exporting.Progress()
    q.cancel()
    with pytest.raises(exporting.Cancelled):
        journalcreate.measure_layout("the_plant_cell", q)
    assert json.dumps(myjournals.journal_of(next(e for e in myjournals.entries() if e["id"] == "the_plant_cell"))["word"]["layout"]) == json.dumps(lay)


def test_a_saved_pdf_of_the_guidelines_is_read_through_proses_pdf_helper(tmp_path, monkeypatch):
    typst = pytest.importorskip("typst")
    src = tmp_path / "g.typ"
    src.write_text("#set page(width: 150mm, height: 120mm)\n= Instructions for authors\n"
                   + "The abstract should be no more than 180 words. " * 2 + "Research articles should not exceed 5,000 words. " * 4 + "\n")
    (tmp_path / "g.pdf").write_bytes(typst.compile(str(src), format="pdf"))
    from prose._labapp import guidelines
    monkeypatch.setattr(guidelines, "text_of_pdf", None)   # (no PDFium in prose's own process: pdf.py's helper reads it)
    real = guidelines.text_of
    monkeypatch.setattr(guidelines, "text_of", lambda data, name, pages_of=None: guidelines.text_of_pages(pages_of(data)))
    got = journalcreate.read_guidelines(str(tmp_path / "g.pdf"))
    by = {p["field"]: p["value"] for p in got["proposals"]}
    assert by["limits.abstract_words"] == 180 and by["limits.main_text_words"] == 5000
    assert real is not None
