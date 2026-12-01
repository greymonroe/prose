"""Inline code (`text` typed in backticks) and inline equations ($x^2$ typed, or ⌃=) in every
export: Typst's raw text in its monospaced font and its maths (the pages, PDF), LaTeX's \\texttt
and \\( \\), Word's Verbatim Char character style and an equation in the line (OMML)."""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prose import journals, pandoc_io  # noqa: E402

DOC = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [
    {"t": "Para", "c": [{"t": "Str", "c": "Run"}, {"t": "Space"}, {"t": "Code", "c": [["", [], []], "samtools sort -o x_1.bam"]},
                        {"t": "Space"}, {"t": "Str", "c": "with"}, {"t": "Space"},
                        {"t": "Math", "c": [{"t": "InlineMath"}, "x^2 + \\alpha"]}, {"t": "Str", "c": "."}]}]}


def test_inline_code_and_equations_in_typst_latex_and_word(tmp_path):
    import typst
    src = pandoc_io.json_to_typst(DOC, "nature", journals.typst_variables("nature", False, {}, None, None), cwd=str(tmp_path))
    line = next(x for x in src.splitlines() if "samtools" in x)
    assert "`samtools sort -o x_1.bam`" in line and "$x^2 + alpha$" in line
    path = tmp_path / "check.typ"
    path.write_text(src, encoding="utf-8")
    assert typst.compile(str(path), root=str(tmp_path), format="pdf")[:4] == b"%PDF"
    tex = pandoc_io.json_to_latex(DOC, "genetics", {}, cwd=str(tmp_path))
    assert "\\texttt{samtools\\ sort\\ -o\\ x\\_1.bam}" in tex and "\\(x^2 + \\alpha\\)" in tex
    out = str(tmp_path / "a.docx")
    pandoc_io.json_to_docx(DOC, out, "nature", cwd=str(tmp_path))
    with zipfile.ZipFile(out) as z:
        doc = z.read("word/document.xml").decode()
    at = doc.index("samtools")
    assert '<w:rStyle w:val="VerbatimChar" />' in doc[at - 200:at], "Word's character style for code"
    assert "<m:oMath>" in doc and "<m:oMathPara>" not in doc, "an equation in the line, not one of its own"
