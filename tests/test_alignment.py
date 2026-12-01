"""Alignment: paragraphs aligned by hand (centred, right, left in a justified document) and the
document's own (justified, or left throughout) on the pages (Typst), in LaTeX and in Word."""
import re
import zipfile
import xml.etree.ElementTree as ET

from prose import exporting, pandoc_io


def doc():
    def para(word, align=None):
        p = {"t": "Para", "c": [{"t": "Str", "c": word}]}
        return {"t": "Div", "c": [["", ["prose-align"], [["align", align]]], [p]]} if align else p
    head = {"t": "Div", "c": [["", ["prose-align"], [["align", "right"]]], [{"t": "Header", "c": [1, ["", [], []], [{"t": "Str", "c": "Righted"}]]}]]}
    return {"pandoc-api-version": [1, 23, 1], "meta": {},
            "blocks": [para("Centred", "center"), head, para("Lefted", "left"), para("Justified", "justify"), para("Plain")]}


def test_typst():
    src = pandoc_io.json_to_typst(doc(), "nature", {})
    assert "#set par(justify: true, leading:" in src
    assert re.search(r"#\[#set par\(justify: false\)\n#set align\(center\)\n+Centred", src)
    assert re.search(r"#\[#set par\(justify: false\)\n#set align\(right\)\n+= Righted", src)
    assert re.search(r"#\[#set par\(justify: false\)\n+Lefted", src)
    ragged = pandoc_io.json_to_typst(doc(), "nature", {}, ragged=True)
    # (with a rule justifying a heading too: the templates set headings ragged)
    assert "#set par(justify: false, leading:" in ragged and re.search(r"#\[#set par\(justify: true\)\n#show heading: set par\(justify: true\)\n+Justified", ragged)


def test_latex():
    tex = pandoc_io.json_to_latex(doc(), "nature", {"bibstem": "references"})
    body = " ".join(tex[tex.index("\\begin{document}"):].split())
    assert "\\begin{center} Centred \\end{center}" in body
    # (the float barrier before every heading: figures stay in their section, test_float_sections.py)
    assert "\\begin{flushright} \\ifdefined\\FloatBarrier\\FloatBarrier\\fi \\section*{Righted}" in body
    assert "\\begin{flushleft} Lefted \\end{flushleft}" in body
    assert "\\raggedright" not in body
    ragged = " ".join(pandoc_io.json_to_latex(doc(), "nature", {"bibstem": "references"}, ragged=True).split())
    assert "\\raggedright" in ragged and "\\begin{flushleft}" not in ragged
    assert "\\begingroup\\rightskip=0pt\\parfillskip=0pt plus 1fil\\relax Justified \\par\\endgroup" in ragged


def test_word(tmp_path):
    out = str(tmp_path / "a.docx")
    pandoc_io.json_to_docx(doc(), out, "nature")
    exporting.word_alignment(out, ragged=False)
    z = zipfile.ZipFile(out)
    xml = z.read("word/document.xml").decode()
    ET.fromstring(xml)   # (still well formed)
    assert "prosealign" not in xml
    paras = re.findall(r"<w:p\b.*?</w:p>", xml, re.S)
    jc = {re.sub(r"<[^>]+>", "", p).strip(): (re.search(r'<w:jc w:val="(\w+)"/>', p) or [None, None])[1] for p in paras}
    assert jc["Centred"] == "center" and jc["Righted"] == "right" and jc["Lefted"] == "left" and jc["Justified"] == "both"
    assert jc["Plain"] is None   # (the document's own: Normal's)
    styles = z.read("word/styles.xml").decode()
    ET.fromstring(styles)
    normal = re.search(r'<w:style w:type="paragraph" w:default="1" w:styleId="Normal">.*?</w:style>', styles, re.S).group(0)
    assert '<w:jc w:val="both"/>' in normal
    h1 = re.search(r'<w:style w:type="paragraph" w:styleId="Heading1">.*?</w:style>', styles, re.S).group(0)
    assert '<w:jc w:val="left"/>' in h1
    # Left throughout
    out2 = str(tmp_path / "b.docx")
    pandoc_io.json_to_docx(doc(), out2, "nature", ragged=True)
    exporting.word_alignment(out2, ragged=True)
    styles2 = zipfile.ZipFile(out2).read("word/styles.xml").decode()
    assert '<w:jc w:val="left"/>' in re.search(r'w:styleId="Normal">.*?</w:style>', styles2, re.S).group(0)
