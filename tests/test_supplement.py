"""The Supplementary Information in the exports: after the main text on the pages under its own
title; its items numbered and named in each journal's way (Nature's Extended Data, PLOS's S1 Fig);
its references numbered as the journal numbers them (its own list, on from the main text's, or in
the main text's); a file of its own beside an export; and in the Submission Package, its files as
the journal takes them (PLOS's one by one, long tables as spreadsheets, Nature's SIGuide)."""
import json
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(os.path.dirname(sys.executable), "node")
sys.path.insert(0, ROOT)

from prose import journals, pandoc_io, xlsx  # noqa: E402

DOC = """---
title: "Leaf area"
---

# Results

Trees die [@smith2020], as @fig-main01 shows, and @sfig-aaaaaa too; see @stbl-cccccc and @sdata-dddddd.

![Main figure.](assets/22222222.png){#fig-main01 width="40mm" height="20mm"}

# References

::: supplement
# Population structure

Admixture [@jones2021; @smith2020].

![First supplementary. More words.](assets/22222222.png){#sfig-aaaaaa width="40mm" height="20mm"}

![Second supplementary.](assets/22222222.png){#sfig-bbbbbb width="40mm" height="20mm"}

::: {#stbl-cccccc}
| A | B |
|---|---|
| 1 | 2 |
| 3 | 4 |

: All samples.
:::

::: {#sdata-dddddd .data-file asset="33333333.csv" name="variants.csv" bytes="12"}
All variants.
:::
:::
"""
REFS = [{"id": "smith2020", "type": "article-journal", "title": "Leaves of sunflower trees", "author": [{"family": "Smith", "given": "A"}],
         "issued": {"date-parts": [[2020]]}, "container-title": "J"},
        {"id": "jones2021", "type": "article-journal", "title": "Leaf area in nurseries", "author": [{"family": "Jones", "given": "B"}],
         "issued": {"date-parts": [[2021]]}, "container-title": "K"}]


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    from PIL import Image
    w = prose.workspace.Workspace()
    Image.new("RGB", (472, 236), (90, 140, 200)).save(os.path.join(w.assets, "22222222.png"), dpi=(300, 300))
    with open(os.path.join(w.assets, "33333333.csv"), "w") as fh:
        fh.write("chrom,pos\n1,10\n")
    yield w
    w.close()


def part(key, which, submission=False):
    """One part of DOC as the app exports it for a journal (editor/tools/supplement-json.mjs)."""
    pd = pandoc_io.md_to_json(DOC)
    spec = journals.journal(key)["supplement"]
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "supplement-json.mjs")],
                         input=json.dumps({"pandoc": pd, "supplement": spec, "part": which, "submission": submission}),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def typst(ws, key, which, refs=True):
    got = part(key, which)
    path = os.path.join(ws.dir, "refs.json")
    with open(path, "w") as fh:
        json.dump(REFS, fh)
    j = journals.journal(key)
    src = pandoc_io.json_to_typst(got["pandoc"], key, journals.typst_variables(key, False, {}, None, None),
                                  path if refs else None, j["csl"] if refs else None, cwd=ws.dir)
    return src, got


def compiles(ws, src):
    import typst as t
    path = os.path.join(ws.dir, "check.typ")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    return t.compile(path, root=ws.dir, format="pdf")


def test_pages_nature_extended_data(ws):
    src, _ = typst(ws, "nature", None)
    assert "#pagebreak()" in src and "Supplementary Information" in src
    assert 'kind: "efig", supplement: [Extended Data Fig.], numbering: _ => "1"' in src, "Nature: its figures are Extended Data"
    assert "Extended Data Fig.~1" in src, "the main text names it so"
    assert "Supplementary Table~1" in src and "Supplementary Data~1" in src
    assert "Supplementary Note~1: Population" in src, "a note labelled"
    assert compiles(ws, src)[:4] == b"%PDF"


def test_plos_names_and_its_list_in_the_manuscript(ws):
    src, _ = typst(ws, "plos_genetics", None)
    assert 'kind: "sfig", supplement: none, numbering: _ => "S1 Fig"' in src
    assert 'kind: "stbl", supplement: none, numbering: _ => "S1 Table"' in src
    assert "S1~Fig" in src and "S1~Table" in src and "S1~Data" in src, "PLOS's words after the number"
    compiles(ws, src)
    main = part("plos_genetics", "main")["pandoc"]
    text = pandoc_io.run(["-f", "json", "-t", "plain"], json.dumps(main)).decode()
    assert "Supporting information" in text and "S1 Fig. First supplementary. More words." in text
    assert "S1 Text. Population structure" in text


def test_references_continue_from_the_main_texts_in_nature(ws):
    src, _ = typst(ws, "nature", "supplement")
    assert "ref-jones2021" in src, "its own reference listed"
    assert "ref-smith2020" not in src, "the main text's isn't (it's in the manuscript's list)"
    assert "prose-hidden-cites" not in src and "[main]" not in src
    compiles(ws, src)


def test_references_join_the_main_texts_list_in_science(ws):
    main, _ = typst(ws, "science", "main")
    assert "ref-jones2021" in main, "the supplement's own reference at the end of the manuscript's list"
    si, _ = typst(ws, "science", "supplement")
    assert "ref-jones2021" not in si and "ref-smith2020" not in si, "no list of its own"
    assert "This PDF file includes:" in si and "Supplementary Materials for" in si


def test_references_own_list_elsewhere(ws):
    si, _ = typst(ws, "genetics", "supplement")
    assert "ref-jones2021" in si and "ref-smith2020" in si


def test_xlsx_round_trip(tmp_path):
    path = str(tmp_path / "t.xlsx")
    xlsx.write(path, [["Sample", "Depth"], ["SFL-1", "31.5"], ["A & <B>", "007"]], sheet="Table S1")
    assert xlsx.sheets(path) == ["Table S1"]
    assert xlsx.read(path) == [["Sample", "Depth"], ["SFL-1", "31.5"], ["A & <B>", "007"]]
    with zipfile.ZipFile(path) as z:
        assert "xl/worksheets/sheet1.xml" in z.namelist()


def test_export_beside_it(ws, tmp_path):
    from prose import exporting
    got = part("nature", "supplement")
    out = str(tmp_path / "Paper.pdf")
    path = exporting.export_supplement(ws, "pdf", got["pandoc"], {"journal": "nature"}, REFS, out)
    assert path == str(tmp_path / "Paper – Supplementary Information.pdf") and os.path.getsize(path) > 1000


def test_package_plos_files_one_by_one(ws, tmp_path):
    from prose import exporting
    main = part("plos_genetics", "main")
    si = part("plos_genetics", "supplement", submission=True)
    plan = {"stage": "first", "formats": ["pdf"], "journal": "PLOS Genetics", "figures": "embedded", "review_copy": True,
            "supplement_title": "Supporting information", "supplement_files": "each", "supplement_items": si["items"],
            "large_tables": si["large"], "data_files": si["data"], "figure_format": "pdf"}
    folder = str(tmp_path / "pkg")
    os.makedirs(folder)
    res = exporting.submission_package(ws, {"clean": main["pandoc"], "supplement": si["pandoc"], "notes": si["notes"]},
                                       {"journal": "plos_genetics"}, REFS, folder, plan)
    names = set(res["files"])
    assert {"S1_Fig.tif", "S2_Fig.tif", "S1_Table.xlsx", "S1_Text.pdf", "S1_Data.csv"} <= names, names
    assert "Supporting information.pdf" not in names, "no combined file: each its own"
    assert xlsx.read(os.path.join(folder, "S1_Table.xlsx"))[1] == ["1", "2"]


def test_package_nature_extended_data_and_guide(ws, tmp_path):
    from prose import exporting
    main = part("nature", "main")
    si = part("nature", "supplement", submission=True)
    clean = main["pandoc"]
    clean["blocks"] += si["extended"]["legends"]["blocks"]
    plan = {"stage": "first", "formats": ["pdf"], "journal": "Nature", "figures": "embedded", "review_copy": True,
            "supplement_title": "Supplementary Information", "supplement_files": "one", "data_files": si["data"], "guide": True,
            "figure_format": "pdf"}
    folder = str(tmp_path / "pkg")
    os.makedirs(folder)
    res = exporting.submission_package(ws, {"clean": clean, "supplement": si["pandoc"], "extended": si["extended"]["figures"]},
                                       {"journal": "nature"}, REFS, folder, plan)
    names = set(res["files"])
    assert {"Supplementary Information.pdf", "Extended Data Fig1.tif", "Extended Data Fig2.tif", "Supplementary Data 1.csv", "SIGuide.docx"} <= names, names
    text = pandoc_io.run(["-f", "json", "-t", "plain"], json.dumps(clean)).decode()
    assert "Extended Data Fig. 1 | First supplementary." in text, "the legends in the manuscript"


def test_data_file_legends_in_the_legend_style(ws, tmp_path):
    """A data file's legend is a legend: the Legend style's size and font on the pages and in the PDF
    (the document's own here), and Word's Image Caption style, as the figures' legends."""
    got = part("nature", "supplement")
    v = journals.typst_variables("nature", False, {"caption": {"size": 7, "font": "Georgia"}}, None, None)
    src = pandoc_io.json_to_typst(got["pandoc"], "nature", v, cwd=ws.dir)
    data = next(line for line in src.splitlines() if "Supplementary Data" in line and "All variants" in line)
    assert data.startswith('#block(above: 1.4em, below: 1.4em, breakable: false)[#set text(size: 7pt);#set text(font: ("Georgia"'), data
    assert compiles(ws, src)[:4] == b"%PDF"
    out = str(tmp_path / "si.docx")
    pandoc_io.json_to_docx(got["pandoc"], out, "nature", cwd=ws.dir)
    body = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    para = next(p for p in re.findall(r"<w:p\b[^>]*>.*?</w:p>", body, re.S) if "All variants" in p)
    assert re.search(r'<w:pStyle w:val="ImageCaption" ?/>', para)
