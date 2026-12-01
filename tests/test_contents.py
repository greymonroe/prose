"""Table of Contents, List of Figures, List of Tables: each export writes its own, which fills
itself in: Typst's outline, LaTeX's \\tableofcontents and lists, Word's TOC field (shown filled in
before Word updates it, numbered headings with their numbers)."""
import re
import zipfile

from prose import pandoc_io


def doc():
    def h(level, word, classes=()):
        return {"t": "Header", "c": [level, ["", list(classes), []], [{"t": "Str", "c": word}]]}

    def toc(kind):
        return {"t": "Div", "c": [["", ["toc"], [["kind", kind]]], []]}
    para = {"t": "Para", "c": [{"t": "Str", "c": "Text."}]}
    return {"pandoc-api-version": [1, 23, 1], "meta": {},
            "blocks": [toc("contents"), toc("figures"), toc("tables"), h(1, "Introduction"), para, h(2, "Background"), para,
                       h(1, "Methods"), para, h(1, "References"), para]}


def test_typst_outlines():
    src = pandoc_io.json_to_typst(doc(), "nature", {})
    assert "#outline(title: [Contents], depth: 3)" in src
    assert "#outline(title: [List of Figures], target: figure.where(kind: image))" in src
    assert "#outline(title: [List of Tables], target: figure.where(kind: table))" in src


def test_latex_lists():
    tex = pandoc_io.json_to_latex(doc(), "nature", {"bibstem": "references"})
    body = tex[tex.index("\\begin{document}"):]
    assert "\\tableofcontents" in body and "\\listoffigures" in body and "\\listoftables" in body


def test_word_toc_fields_filled_in(tmp_path):
    out = tmp_path / "toc.docx"
    pandoc_io.json_to_docx(doc(), str(out), "nature", numbering="on")
    xml = zipfile.ZipFile(out).read("word/document.xml").decode()
    instr = re.findall(r"<w:instrText[^>]*>([^<]*)</w:instrText>", xml)
    assert any('TOC \\o "1-3" \\h \\z \\u' in i for i in instr), instr
    assert any('\\t "Image Caption,1"' in i for i in instr) and any('\\t "Table Caption,1"' in i for i in instr)
    assert xml.count('w:fldCharType="begin" w:dirty="true"') == 3
    # Filled in before Word updates it: the headings, numbered as the document numbers them
    assert '<w:pStyle w:val="TOC1"/></w:pPr><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/>' in xml
    for text in ("1 Introduction", "1.1 Background", "2 Methods", ">References<"):
        assert text in xml, text
    assert "Update this field (right-click it) to fill it in." in xml   # (no figures or tables yet)
