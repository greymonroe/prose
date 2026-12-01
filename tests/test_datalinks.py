"""Tables and numbers linked to the files R writes (datalinks.py): read from CSV, TSV, Excel or JSON,
read again when R writes the file again, found from the document's folder when the project moved;
and table notes in the exports (under the table, smaller; Word's "Table Note" style)."""
import json
import os
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(os.path.dirname(sys.executable), "node")
sys.path.insert(0, ROOT)

from prose import datalinks, journals, pandoc_io, xlsx  # noqa: E402


def test_read_tables(tmp_path):
    csv_path = tmp_path / "table_1.csv"
    csv_path.write_text('Tree,Height (m),Shoots,\nSFL1,4.2,31,\n"SFL2, nursery",3.8,12,\n', encoding="utf-8")
    got = datalinks.read_table(str(csv_path))
    assert got["rows"] == [["Tree", "Height (m)", "Shoots"], ["SFL1", "4.2", "31"], ["SFL2, nursery", "3.8", "12"]], "the empty column at the right goes"
    assert got["stamp"] and got["name"] == "table_1.csv" and got["sheets"] == []
    tsv = tmp_path / "t.tsv"
    tsv.write_text("A\tB\n1\t2\n", encoding="utf-8")
    assert datalinks.read_table(str(tsv))["rows"] == [["A", "B"], ["1", "2"]]
    semi = tmp_path / "t.txt"
    semi.write_text("A;B\n1,5;2\n", encoding="utf-8")
    assert datalinks.read_table(str(semi))["rows"] == [["A", "B"], ["1,5", "2"]], "a European CSV, sniffed"
    book = tmp_path / "t.xlsx"
    xlsx.write(str(book), [["Tree", "Height"], ["SFL1", "4.2"]], sheet="Heights", header=True)
    got = datalinks.read_table(str(book), "Heights")
    assert got["rows"] == [["Tree", "Height"], ["SFL1", "4.2"]] and got["sheets"] == ["Heights"]
    try:
        datalinks.read_table(str(tmp_path / "t.docx"))
        raise AssertionError("not a table")
    except ValueError:
        pass


def test_read_values(tmp_path):
    a = tmp_path / "values.csv"
    a.write_text("NAME,VALUE\nn_trees,48\np_chr1,3.2e-05\n", encoding="utf-8")
    assert datalinks.read_values(str(a))["values"] == {"n_trees": "48", "p_chr1": "3.2e-05"}
    b = tmp_path / "plain.tsv"
    b.write_text("n_trees\t48\n", encoding="utf-8")
    assert datalinks.read_values(str(b))["values"] == {"n_trees": "48"}, "no header row"
    c = tmp_path / "values.json"
    c.write_text(json.dumps({"n_trees": [48], "mean_height": 4.25, "ok": True}), encoding="utf-8")
    assert datalinks.read_values(str(c))["values"] == {"n_trees": "48", "mean_height": "4.25", "ok": "TRUE"}, "jsonlite's [48] unboxed"


def test_check_changed_missing_and_moved(tmp_path):
    proj = tmp_path / "project"
    (proj / "Results").mkdir(parents=True)
    t = proj / "Results" / "table_1.csv"
    t.write_text("A,B\n1,2\n", encoding="utf-8")
    doc = proj / "Paper.prose"
    rel = datalinks.relative(str(t), str(doc))
    assert rel == "Results/table_1.csv"
    link = {"kind": "table", "path": str(t), "rel": rel, "sheet": None, "stamp": datalinks.stamp(str(t))}
    assert datalinks.check([link], str(proj)) == [], "unchanged"
    time.sleep(0.01)
    t.write_text("A,B\n1,3\n", encoding="utf-8")
    got = datalinks.check([link], str(proj))
    assert got[0]["rows"] == [["A", "B"], ["1", "3"]] and got[0]["stamp"] != link["stamp"]
    # The project folder moved (or opened on another computer): found from the document's folder
    moved = tmp_path / "elsewhere"
    os.rename(proj, moved)
    got = datalinks.check([link], str(moved))
    assert got[0]["moved"] and got[0]["path"] == str(moved / "Results" / "table_1.csv") and got[0]["old_path"] == str(t)
    assert datalinks.check([link], None)[0]["missing"]


def editor_export(md, table_notes=None):
    pd = pandoc_io.md_to_json(md)
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "supplement-json.mjs")],
                         input=json.dumps({"pandoc": pd, "supplement": journals.journal("nature")["supplement"], "part": None, "tableNotes": table_notes}),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)["pandoc"]


DOC = """
# Results

Heights are in @tbl-aaaaaa.

::: {#tbl-aaaaaa}
| Tree | Height [x]{.tnote-ref note="tn-h"} |
|---|---|
| SFL1 [x]{.tnote-ref note="tn-u"} | 4.2 |

: Heights.

::: table-notes
::: {#tn-u .table-note}
The seed lot.
:::

::: {#tn-g .table-note}
Values are means.
:::

::: {#tn-h .table-note}
Metres.
:::
:::
:::
"""


def test_table_notes_on_the_pages(tmp_path):
    import typst as t
    pd = editor_export(DOC)
    src = pandoc_io.json_to_typst(pd, "nature", journals.typst_variables("nature", False, {}, None, None), cwd=str(tmp_path))
    notes = src[src.index("#set text(size: 0.85em)"):]
    assert notes.index("Values are means.") < notes.index("Metres.") < notes.index("The seed lot."), "general first, then a, b"
    assert "#super[a]Metres." in notes.replace("\n", "") or "#super[a]" in notes
    path = tmp_path / "check.typ"
    path.write_text(src, encoding="utf-8")
    assert t.compile(str(path), root=str(tmp_path), format="pdf")[:4] == b"%PDF"


def test_table_notes_in_latex_and_word(tmp_path):
    pd = editor_export(DOC, {"marks": ["*", "\u2020", "\u2021"], "italic": False})
    tex = pandoc_io.json_to_latex(pd, "science", {}, cwd=str(tmp_path))
    assert "{\\footnotesize\\raggedright" in tex
    assert "{\\textsuperscript{*}}Metres." in tex and "{\\textsuperscript{\u2020}}The seed lot." in tex, "Science's symbols"
    out = str(tmp_path / "a.docx")
    pandoc_io.json_to_docx(pd, out, "nature", cwd=str(tmp_path))
    from prose import exporting
    exporting.word_alignment(out, False)
    with zipfile.ZipFile(out) as z:
        doc = z.read("word/document.xml").decode()
        styles = z.read("word/styles.xml").decode()
    assert doc.count('<w:pStyle w:val="TableNote"') == 3
    style = styles[styles.index('w:styleId="TableNote"'):]
    style = style[:style.index("</w:style>")]
    assert '<w:sz w:val="18"/>' in style, "9 pt"
