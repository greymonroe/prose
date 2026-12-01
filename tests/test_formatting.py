"""The highlighter, font colour and All Caps in every export: Word's own highlights, colours and
capitals on the runs themselves (so Word's highlighter can take them off); the pages (Typst); LaTeX
(xcolor loaded by the template only then); and back from Word, a Google Docs shading taken as the
nearest highlight."""
import json
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(os.path.dirname(sys.executable), "node")

DOC = """---
title: "Leaves"
---

# Results

Trees [die]{highlight="green" color="C00000"} [fast]{caps="true"} and [[slowly]{highlight="yellow"}]{font="Arial"}.
"""


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    w = prose.workspace.Workspace()
    yield w
    w.close()


def editor_json(md=DOC):
    from prose import pandoc_io
    pd = pandoc_io.md_to_json(md)
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)["pandoc"]


def runs(xml):
    """Each run's properties and text."""
    out = []
    for m in re.finditer(r"<w:r>(?:<w:rPr>(.*?)</w:rPr>)?(.*?)</w:r>", xml, re.S):
        text = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(2)))
        if text.strip():
            out.append((text.strip(), m.group(1) or ""))
    return out


def test_word_gets_its_own_highlights_colours_and_capitals(ws, tmp_path):
    from prose import exporting
    path = str(tmp_path / "a.docx")
    exporting.export_docx(ws, editor_json(), {"journal": "nature", "cites": True}, [], path)
    with zipfile.ZipFile(path) as z:
        doc = z.read("word/document.xml").decode()
        styles = z.read("word/styles.xml").decode()
    got = dict(runs(doc))
    assert '<w:color w:val="C00000"/>' in got["die"] and '<w:highlight w:val="green"/>' in got["die"]
    assert "rStyle" not in got["die"], "on the run itself, no style for it"
    assert "<w:caps/>" in got["fast"]
    # Text in Arial and highlighted: the font from its style, the highlight on the run
    assert '<w:highlight w:val="yellow"/>' in got["slowly"] and "w:rStyle" in got["slowly"]
    sid = re.search(r'<w:rStyle w:val="([^"]+)"', got["slowly"]).group(1)
    style = re.search(rf'<w:style\b[^>]*w:styleId="{sid}".*?</w:style>', styles, re.S).group(0)
    assert 'w:ascii="Arial"' in style and "highlight" not in style.split("<w:rPr>")[1]
    # Word's order for a run's properties: caps, color, highlight
    order = exporting.RUN_PROPS_ORDER
    for _, rpr in runs(doc):
        names = re.findall(r"<w:(\w+)\b", rpr)
        assert names == sorted(names, key=lambda n: order.index(n) if n in order else len(order)), rpr


def test_back_from_word_and_google_docs_shading(ws, tmp_path):
    from prose import exporting, pandoc_io, wordimport
    path = str(tmp_path / "a.docx")
    exporting.export_docx(ws, editor_json(), {"journal": "nature", "cites": True}, [], path)
    # Google Docs gives a highlight as shading: its pale yellow on "Trees"
    with zipfile.ZipFile(path) as z:
        files = {i.filename: z.read(i.filename) for i in z.infolist()}
    xml = files["word/document.xml"].decode()
    xml = re.sub(r"<w:r>((?:<w:rPr>.*?</w:rPr>)?)(<w:t[^>]*>Trees</w:t>)",
                 r'<w:r><w:rPr><w:shd w:val="clear" w:color="auto" w:fill="FFF2CC"/></w:rPr>\2', xml, count=1)
    files["word/document.xml"] = xml.encode()
    gd = str(tmp_path / "gdocs.docx")
    with zipfile.ZipFile(gd, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    marked = str(tmp_path / "marked.docx")
    assert wordimport.mark_looks(gd, marked) == 4
    pd = pandoc_io.docx_to_json(marked, str(tmp_path / "media"))
    wordimport.looks_from_marks(pd)
    spans = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("t") == "Span" and node["c"][0][2]:
                spans.append((json.dumps(node["c"][1]), dict(node["c"][0][2])))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(pd)
    found = {re.search(r'"c": "(\w+)"', text).group(1): kv for text, kv in spans}
    assert found["Trees"] == {"highlight": "yellow"}
    assert found["die"] == {"highlight": "green", "color": "C00000"}
    assert found["fast"] == {"caps": "true"}
    assert found["slowly"] == {"highlight": "yellow"}
    assert "" not in json.dumps(pd), "no marks left"


def test_pages_and_latex(ws, tmp_path):
    from prose import exporting, pandoc_io
    typ = pandoc_io.json_to_typst(editor_json(), "nature", {})
    assert '#highlight(fill: rgb("#00FF00"))[#text(fill: rgb("#C00000"))[die]]' in typ.replace("\n", "")
    assert "FAST" in typ
    out = tmp_path / "cell.zip"
    result = exporting.export_latex(ws, editor_json(), {"journal": "cell", "cites": True}, [], str(out))
    tex = " ".join(zipfile.ZipFile(out).read("manuscript/manuscript.tex").decode().split())
    assert "\\usepackage{xcolor}" in tex
    assert "{\\setlength{\\fboxsep}{0.5pt}\\colorbox[HTML]{00FF00}{\\strut{}\\textcolor[HTML]{C00000}{die}}}" in tex
    assert "FAST" in tex
    assert result["pdf"], result["log"][-1500:]
    # Without colour, no xcolor from prose
    plain = tmp_path / "plain.zip"
    exporting.export_latex(ws, editor_json(DOC.replace('{highlight="green" color="C00000"}', "").replace('{highlight="yellow"}', "")),
                           {"journal": "cell", "cites": True}, [], str(plain), build_pdf=False)
    assert "xcolor" not in zipfile.ZipFile(plain).read("manuscript/manuscript.tex").decode()
