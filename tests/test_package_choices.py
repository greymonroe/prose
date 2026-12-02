"""The Submission Package's choices (File ▸ Submission Package ▸ Customise): supplementary figures
as files of their own for any journal, from the document's own supplement or its linked file, the
Supplementary Information keeping them too or only their legends; each supplementary table also as a
spreadsheet; the dialog's list of files the same as what's written (package_preview); what was chosen
in place of the journal's rules in the Read me; the journal's author pages."""
import json
import os
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(os.path.dirname(sys.executable), "node")
sys.path.insert(0, ROOT)

from prose import journals, pandoc_io, xlsx  # noqa: E402

SUPP = """::: supplement
# Population structure

Admixture [@smith2020], as @sfig-bbbbbb shows.

![First supplementary. More words.](assets/11111111.pdf){#sfig-aaaaaa page="1" width="60mm" height="40mm"}

![Second supplementary.](assets/22222222.png){#sfig-bbbbbb width="40mm" height="20mm"}

::: {#stbl-cccccc}
| A | B |
|---|---|
| 1 | 2 |

: All samples.
:::
:::
"""
MAIN = """---
title: "Leaf area"
---

# Results

Trees die [@smith2020], as @fig-main01 shows, and @sfig-aaaaaa too.

![Main figure.](assets/22222222.png){#fig-main01 width="40mm" height="20mm"}

# References

"""
REFS = [{"id": "smith2020", "type": "article-journal", "title": "Leaves of sunflower trees", "author": [{"family": "Smith", "given": "A"}],
         "issued": {"date-parts": [[2020]]}, "container-title": "J"}]


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import typst
    from PIL import Image
    w = prose.workspace.Workspace()
    src = tmp_path / "f.typ"
    src.write_text('#set page(width: 60mm, height: 40mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))[#align(center + horizon)[Figure text]]')
    open(os.path.join(w.assets, "11111111.pdf"), "wb").write(typst.compile(str(src), format="pdf"))
    Image.new("RGB", (472, 236), (90, 140, 200)).save(os.path.join(w.assets, "22222222.png"), dpi=(300, 300))
    yield w
    w.close()


def part(md, key, which):
    """One part of a document as the app exports it for a journal (editor/tools/supplement-json.mjs)."""
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "supplement-json.mjs")],
                         input=json.dumps({"pandoc": pandoc_io.md_to_json(md), "supplement": journals.journal(key)["supplement"], "part": which, "submission": True}),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def plan(**kw):
    return {"stage": "first", "formats": ["pdf"], "review_copy": True, "figures": "embedded", "figure_format": "pdf", "dpi": 600,
            "naming": "Fig{n}", "tables": "text", "journal": "Genome Research", "supplement_title": "Supplemental Material",
            "supplement_formats": ["pdf", "docx"], "supplement_files": "one", **kw}


SPLIT = [{"id": "sfig-aaaaaa", "label": "Supplemental Fig. S1", "name": "Fig S1"}, {"id": "sfig-bbbbbb", "label": "Supplemental Fig. S2", "name": "Fig S2"}]


def word_text(path):
    body = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    return body, "".join(__import__("re").findall(r"<w:t[^>]*>([^<]*)</w:t>", body))


def make(ws, tmp_path, variants, p, name="pkg"):
    from prose import exporting
    folder = str(tmp_path / name)
    res = exporting.submission_package(ws, variants, {"journal": "genome_research", "cites": True}, REFS, folder, p)
    # (the dialog's list, from the same plan, is what's written)
    assert [f["name"] for f in exporting.package_preview(p, exporting.package_inventory(variants))] == res["files"]
    return folder, res


@pytest.mark.parametrize("linked", [False, True])
def test_supplementary_figures_as_files_too(ws, tmp_path, linked):
    """A journal with no rule for them (Genome Research): its supplementary figures also as files of their
    own, the Supplemental Material keeping them; from the document's own supplement, or its linked file
    (a document of the supplement alone, as its own file is)."""
    main = part(MAIN + SUPP, "genome_research", "main")
    si = part('---\ntitle: "Leaf area"\n---\n\n' + SUPP if linked else MAIN + SUPP, "genome_research", "supplement")
    folder, res = make(ws, tmp_path, {"clean": main["pandoc"], "supplement": si["pandoc"]},
                       plan(supplement_figures="too", supplement_figure_files=SPLIT))
    assert res["files"] == ["Manuscript.pdf", "Supplemental Material.pdf", "Supplemental Material.docx", "Fig S1.pdf", "Fig S2.tif", "Read me.txt"]
    body, text = word_text(os.path.join(folder, "Supplemental Material.docx"))
    assert body.count("<w:drawing") == 2, "the figures still in it"
    readme = open(os.path.join(folder, "Read me.txt"), encoding="utf-8").read()
    assert "Fig S1.pdf: Supplemental Fig. S1 (also in the Supplemental Material)" in readme
    assert "Supplemental Material.pdf: the supplemental material: its figures (also files of their own), tables, notes" in readme


@pytest.mark.parametrize("linked", [False, True])
def test_supplementary_figures_as_files_only_their_legends_left(ws, tmp_path, linked):
    import pypdfium2 as pdfium
    main = part(MAIN + SUPP, "genome_research", "main")
    si = part('---\ntitle: "Leaf area"\n---\n\n' + SUPP if linked else MAIN + SUPP, "genome_research", "supplement")
    folder, res = make(ws, tmp_path, {"clean": main["pandoc"], "supplement": si["pandoc"]},
                       plan(supplement_figures="legends", supplement_figure_files=SPLIT))
    assert "Fig S1.pdf" in res["files"] and "Fig S2.tif" in res["files"]
    body, text = word_text(os.path.join(folder, "Supplemental Material.docx"))
    assert "<w:drawing" not in body, "no pictures in it"
    assert "First supplementary. More words." in text and "Second supplementary." in text, "their legends where they were"
    assert text.index("Admixture") < text.index("First supplementary.") < text.index("All samples."), "in place, not at the end"
    pdf = pdfium.PdfDocument(os.path.join(folder, "Supplemental Material.pdf"))
    words = "".join(p.get_textpage().get_text_range() for p in pdf)
    assert "Second supplementary." in words and "Figure text" not in words, "the PDF: legends, no figures"
    readme = open(os.path.join(folder, "Read me.txt"), encoding="utf-8").read()
    assert "Fig S1.pdf: Supplemental Fig. S1 (its legend is in the Supplemental Material)" in readme


def test_tables_as_spreadsheets_too_changed_lines_and_names(ws, tmp_path):
    """Each supplementary table also a spreadsheet (kept in the file); what was chosen in place of the
    journal's rules listed in the Read me; a name pattern that would make one name twice numbered."""
    main = part(MAIN + SUPP, "genome_research", "main")
    si = part(MAIN + SUPP, "genome_research", "supplement")
    tables = [{"label": "Supplemental Table S1", "name": "Supplemental Table S1", "title": "All samples.", "rows": [["A", "B"], ["1", "2"]]}]
    folder, res = make(ws, tmp_path, {"clean": main["pandoc"], "supplement": si["pandoc"]},
                       plan(supplement_formats=["pdf"], table_files=tables, figures="both", naming="Figure",
                            changed=["Figures: in the manuscript and as files of their own (Genome Research asks: in the manuscript)"]))
    assert res["files"] == ["Manuscript.pdf", "Supplemental Material.pdf", "Supplemental Table S1.xlsx", "Figure1.tif", "Read me.txt"]
    assert xlsx.read(os.path.join(folder, "Supplemental Table S1.xlsx")) == [["A", "B"], ["1", "2"]]
    readme = open(os.path.join(folder, "Read me.txt"), encoding="utf-8").read()
    assert "Supplemental Table S1.xlsx: Supplemental Table S1: All samples. (a spreadsheet; also in the Supplemental Material)" in readme
    assert "Chosen in place of Genome Research’s rules (File ▸ Submission Package ▸ Customise in prose):\n- Figures: in the manuscript and as files of their own" in readme


def test_one_name_never_twice():
    from prose import exporting
    inv = {"figures": ["assets/a.pdf", "assets/b.pdf"], "extended": [], "supp_figures": {"sfig-a": "assets/c.pdf"}, "supplement": True}
    names = [f["name"] for f in exporting.package_preview(
        plan(formats=["pdf"], supplement_formats=["pdf"], figures="separate", naming="Fig S{n}", supplement_figures="too",
             supplement_figure_files=[{"id": "sfig-a", "label": "S1", "name": "fig s1"}]), inv)]
    assert names == ["Manuscript.pdf", "Supplemental Material.pdf", "fig s1.pdf", "Fig S1 (2).pdf", "Fig S2.pdf", "Read me.txt"]


def test_an_old_plan_still_makes_the_same_package():
    """A plan without the new choices (an older dialog's): today's files, in today's order."""
    from prose import exporting
    inv = {"figures": ["assets/a.pdf", "assets/b.png"], "extended": ["assets/e.pdf"], "supp_figures": {"sfig-a": "assets/c.pdf"}, "supplement": True,
           "marked": True, "marked_pdf": True, "title_page": True, "blinded": True, "legends": False, "cover_letter": True}
    p = {"stage": "revision", "formats": ["docx", "pdf"], "figures": "separate", "journal": "Nature", "supplement_title": "Supplementary Information",
         "supplement_formats": ["pdf"], "supplement_files": "one", "data_files": [{"asset": "d.csv", "label": "Supplementary Data 1", "file": "Supplementary Data 1", "name": "d.csv"}],
         "guide": True}
    assert [f["name"] for f in exporting.package_preview(p, inv)] == [
        "Manuscript.docx", "Manuscript.pdf", "Manuscript (tracked changes).docx", "Manuscript (changes shown).pdf", "Title page.docx",
        "Supplementary Information.pdf", "Supplementary Data 1.csv", "SIGuide.docx", "Extended Data Fig1.pdf", "Fig1.pdf", "Fig2.tif",
        "Cover letter.pdf", "Read me.txt"]


def test_the_journals_author_pages():
    assert journals.author_page([{"url": "https://web.archive.org/x/author-guidelines"}, {"url": "https://j.org/policies"},
                                 {"url": "https://j.org/authors/supplemental-information"}, {"url": "https://j.org/author-guidelines"}]) == "https://j.org/author-guidelines"
    assert journals.author_page([{"url": "https://www.overleaf.com/latex/templates/x"}]) is None
    assert journals.author_page(None) is None
    assert journals.journal("plos_genetics")["author_url"] == "https://journals.plos.org/plosgenetics/s/submission-guidelines"
    assert journals.journal("general")["author_url"] is None
