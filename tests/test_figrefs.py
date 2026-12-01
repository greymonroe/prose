"""References to figures in each journal's own words, wherever they're typeset: the pages (Typst),
LaTeX and Word. "Figs. 1a and 2b" (the first of several in the plural, the next its number alone),
a panel letter straight after a reference, the label spelled out at a sentence's start (Nature) or
outside parentheses (Genome Research), and a text that names figures unlike its legends (MBE's
text says Fig., its legends Figure)."""
import io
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
title: "References"
---

Trees die early. [@fig-one] shows the field, as do [[@fig-one]]{.xref-plural}a and [-@fig-two]b (see [@fig-two]).

![First figure.](assets/11111111.pdf){#fig-one page="1" width="40mm"}

![Second figure.](assets/22222222.pdf){#fig-two page="1" width="40mm"}
"""


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import typst
    w = prose.workspace.Workspace()
    for name in ("11111111", "22222222"):
        src = tmp_path / f"{name}.typ"
        src.write_text('#set page(width: 40mm, height: 20mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))')
        open(os.path.join(w.assets, f"{name}.pdf"), "wb").write(typst.compile(str(src), format="pdf"))
    yield w
    w.close()


def editor_json():
    """The document as the editor has it (its conversion both ways keeps the forms)."""
    from prose import pandoc_io
    pd = pandoc_io.md_to_json(DOC)
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)["pandoc"]


def page_text(ws, key):
    import pypdfium2 as pdfium
    import typst

    from prose.render import Renderer
    r = Renderer(ws)
    res = r.render(editor_json(), [], {"journal": key}, [])
    assert "error" not in res, res.get("error")
    main = os.path.join(ws.dir, "main.typ") if os.path.exists(os.path.join(ws.dir, "main.typ")) else r.main
    d = pdfium.PdfDocument(io.BytesIO(typst.compile(main, root=ws.dir, format="pdf")))
    text = " ".join(d[i].get_textpage().get_text_range() for i in range(len(d)))
    return re.sub(r"\s+", " ", text.replace(" ", " "))


SENTENCE = {
    # (Nature: spelled out at a sentence's start; inside parentheses, Fig.)
    "nature": "Figure 1 shows the field, as do Figs. 1a and 2b (see Fig. 2).",
    # (MBE's text: Fig., though its legends say Figure)
    "mbe": "Fig. 1 shows the field, as do Figs. 1a and 2b (see Fig. 2).",
    # (Genome Research: Figure outside parentheses, Fig. inside)
    "genome_research": "Figure 1 shows the field, as do Figures 1a and 2b (see Fig. 2).",
    # (Horticulture Research: Figs without a full stop)
    "horticulture_research": "Fig. 1 shows the field, as do Figs 1a and 2b (see Fig. 2).",
    "plos_genetics": "Fig 1 shows the field, as do Figs 1a and 2b (see Fig 2).",
}


@pytest.mark.parametrize("key", sorted(SENTENCE))
def test_the_pages(ws, key):
    text = page_text(ws, key)
    assert SENTENCE[key] in text, text
    if key == "mbe":
        assert "Figure 1 First" in text and "Figure 2 Second" in text, "MBE's legends keep their own label (no full stop, as printed)"


def test_latex(ws, tmp_path):
    from prose import exporting
    out = tmp_path / "refs.zip"
    exporting.export_latex(ws, editor_json(), {"journal": "nature"}, [], str(out), build_pdf=False)
    tex = zipfile.ZipFile(out).read("manuscript/manuscript.tex").decode()
    assert "Figure~\\ref{fig-one} shows" in tex, "spelled out at a sentence's start"
    assert "Figs.~\\ref{fig-one}a and \\ref{fig-two}b (see Fig.~\\ref{fig-two})" in tex


def test_word(ws, tmp_path):
    from prose import exporting
    out = str(tmp_path / "refs.docx")
    exporting.export_docx(ws, editor_json(), {"journal": "genome_research"}, [], out)
    xml = zipfile.ZipFile(out).read("word/document.xml").decode()
    text = re.sub(r"\s+", " ", "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml)).replace(" ", " "))
    assert SENTENCE["genome_research"] in text, text
