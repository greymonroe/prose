"""Code boxes in the exports: a light box in the monospaced font Typst carries (the pages, PDF),
verbatim in LaTeX (every journal's class takes it), Word's Source Code style; one with tracked
changes in it (Div.code-box) the same, its text kept exactly."""
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prose import journals, pandoc_io  # noqa: E402

CODE = "bwa mem -t 8 ref.fa r1.fq \\\n  | samtools sort -o out.bam"
DOC = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [
    {"t": "Para", "c": [{"t": "Str", "c": "Reads"}, {"t": "Space"}, {"t": "Str", "c": "were"}, {"t": "Space"}, {"t": "Str", "c": "aligned:"}]},
    {"t": "CodeBlock", "c": [["", ["bash"], []], CODE]},
    {"t": "Div", "c": [["", ["code-box"], [["lang", "R"]]], [{"t": "Para", "c": [
        {"t": "Code", "c": [["", [], []], "x <- 1"]}, {"t": "LineBreak"},
        {"t": "Span", "c": [["", ["insertion"], [["author", "Nora"]]], [{"t": "Code", "c": [["", [], []], "  y <- 2"]}]]}]}]]},
]}


def test_code_boxes_in_typst_latex_and_word(tmp_path):
    import typst
    src = pandoc_io.json_to_typst(DOC, "nature", journals.typst_variables("nature", False, {}, None, None), cwd=str(tmp_path))
    assert "```bash" in src and "samtools sort" in src and "#show raw.where(block: true)" in src
    assert "x <- 1\n  y <- 2" in src, "the tracked box's lines and spaces kept"
    path = tmp_path / "check.typ"
    path.write_text(src, encoding="utf-8")
    assert typst.compile(str(path), root=str(tmp_path), format="pdf")[:4] == b"%PDF"
    tex = pandoc_io.json_to_latex(DOC, "genetics", {}, cwd=str(tmp_path))
    assert "\\begin{verbatim}" in tex and "\\begin{Shaded}" not in tex, "verbatim: no highlighting macros wanted"
    out = str(tmp_path / "a.docx")
    pandoc_io.json_to_docx(DOC, out, "nature", cwd=str(tmp_path))
    with zipfile.ZipFile(out) as z:
        doc = z.read("word/document.xml").decode()
    assert "SourceCode" in doc and "samtools" in doc, "(highlighted: one word to a run)"
