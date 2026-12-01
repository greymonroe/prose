"""Numbered headings (1, 1.1, 1.1.1): on the pages (Typst), in Word (the numbers as text) and in
the journal LaTeX (as prose's pages show them, whatever the journal's class would do); back matter and headings set
not to be numbered stay unnumbered; and the journal's own way when the document doesn't say."""
import re
import zipfile

from prose import journals, pandoc_io


def doc():
    """Introduction, 1.1 Background, Methods; a heading set unnumbered; and back matter."""
    def h(level, word, classes=()):
        return {"t": "Header", "c": [level, ["", list(classes), []], [{"t": "Str", "c": word}]]}
    para = {"t": "Para", "c": [{"t": "Str", "c": "Text."}]}
    return {"pandoc-api-version": [1, 23, 1], "meta": {},
            "blocks": [h(1, "Introduction"), para, h(2, "Background"), para, h(1, "Methods"), para,
                       h(1, "Extra", ["unnumbered"]), para, h(1, "Acknowledgements"), para, h(1, "References"), para]}


def test_journal_default_and_the_documents_own_choice():
    assert journals.heading_numbering({"journal": "nature"}) == (False, None)
    assert journals.heading_numbering({"journal": "mbe"}) == (True, None)
    assert journals.heading_numbering({"journal": "nature", "numberedHeadings": True}) == (True, True)
    assert journals.heading_numbering({"journal": "mbe", "numberedHeadings": False}) == (False, False)
    assert journals.public()["mbe"]["numbered_headings"] is True


def test_typst_numbers_headings_but_not_back_matter():
    on = pandoc_io.json_to_typst(doc(), "nature", {}, numbering="on")
    assert '#set heading(numbering: "1.1.1")' in on
    for name in ("Extra", "Acknowledgements", "References"):
        assert re.search(r"#heading\(level: 1, numbering: none\)\[" + name, on), name
    assert re.search(r"^= Introduction", on, re.M) and re.search(r"^== Background", on, re.M)
    off = pandoc_io.json_to_typst(doc(), "nature", {}, numbering="off")
    assert "#set heading(numbering: none)" in off


def test_word_carries_the_numbers_as_text(tmp_path):
    out = tmp_path / "n.docx"
    pandoc_io.json_to_docx(doc(), str(out), "nature", numbering="on")
    xml = zipfile.ZipFile(out).read("word/document.xml").decode()
    texts = re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)
    for num, name in (("1", "Introduction"), ("1.1", "Background"), ("2", "Methods")):
        assert texts[texts.index(name) - 1] == num, (name, texts)
    for name in ("Extra", "Acknowledgements", "References"):
        assert re.fullmatch(r"\d[\d.]*", texts[texts.index(name) - 1]) is None, name
    out2 = tmp_path / "plain.docx"
    pandoc_io.json_to_docx(doc(), str(out2), "nature", numbering="off")
    texts2 = re.findall(r"<w:t[^>]*>([^<]*)</w:t>", zipfile.ZipFile(out2).read("word/document.xml").decode())
    assert texts2[texts2.index("Introduction") - 1] != "1"


def test_latex_numbered_whatever_the_class_would_do():
    on = pandoc_io.json_to_latex(doc(), "nature", {"bibstem": "references"}, numbering="on")
    body = on[on.index("\\begin{document}"):]
    assert "\\setcounter{secnumdepth}{3}" in body
    assert "\\section{Introduction}" in body and "\\subsection{Background}" in body
    assert "\\section*{Acknowledgements}" in body and "\\section*{Extra}" in body
    off = pandoc_io.json_to_latex(doc(), "nature", {"bibstem": "references"}, numbering="off")
    assert "\\section*{Introduction}" in off and "\\setcounter{secnumdepth}{3}" not in off[off.index("\\begin{document}"):]
