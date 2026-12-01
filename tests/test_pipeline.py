"""The Python side end to end: the sample paper through the editor's converter, Typst (with page
starts), PDF, Word and the LaTeX package, and a .prose file saved and opened again."""
import json
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "editor", "tests", "fixtures", "sample.md")
NODE = os.path.join(os.path.dirname(sys.executable), "node")


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    w = prose.workspace.Workspace()
    # The sample's figure: a 180 x 120 mm PDF made with Typst
    import typst
    src = tmp_path / "fig.typ"
    src.write_text('#set page(width: 180mm, height: 120mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))[A test figure]')
    (tmp_path / "fig.pdf").write_bytes(typst.compile(str(src), format="pdf"))
    import shutil
    shutil.copyfile(tmp_path / "fig.pdf", os.path.join(w.assets, "0123abcd.pdf"))
    yield w
    w.close()


def render_json():
    from prose import pandoc_io
    pd = pandoc_io.md_to_json(open(SAMPLE).read())
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def test_render_pages_and_page_starts(ws):
    from prose.render import Renderer
    data = render_json()
    r = Renderer(ws)
    res = r.render(data["pandoc"], data["blocks"], {"journal": "nature", "cites": False}, [])
    assert "error" not in res, res.get("error")
    assert len(res["pages"]) >= 3, "the page break and landscape page make at least three pages"
    assert any(p["w"] > p["h"] for p in res["pages"]), "one landscape page"
    assert len(res["starts"]) == len(res["pages"])
    png = r.page_png(res["rev"], 0, 1.0)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    # A second render after a small edit is fast (Typst keeps its caches)
    res2 = r.render(data["pandoc"], data["blocks"], {"journal": "nature", "cites": False}, [])
    assert res2["ms"]["typst"] < 1000


def test_exports(ws, tmp_path):
    from prose import exporting
    from prose.render import Renderer
    data = render_json()
    ws.renderer = Renderer(ws)
    refs = [{"id": "smith2020", "type": "article-journal", "title": "A made-up paper", "author": [{"family": "Smith", "given": "A."}],
             "issued": {"date-parts": [[2020]]}, "container-title": "Journal of Examples"},
            {"id": "jones2019", "type": "book", "title": "A made-up book", "author": [{"family": "Jones", "given": "B."}],
             "issued": {"date-parts": [[2019]]}, "publisher": "Example Press"}]
    settings = {"journal": "nature", "cites": True}
    pdf = tmp_path / "out.pdf"
    exporting.export_pdf(ws, data["pandoc"], settings, refs, str(pdf))
    assert pdf.read_bytes()[:5] == b"%PDF-"
    docx = tmp_path / "out.docx"
    exporting.export_docx(ws, data["pandoc"], settings, refs, str(docx))
    xml = zipfile.ZipFile(docx).read("word/document.xml").decode()
    assert "Fig. 1 |" in xml, "Word captions are numbered"
    assert 'w:orient="landscape"' in xml, "the landscape page is a landscape section"
    assert "<m:oMath" in xml, "equations are Word equations"
    pkg = tmp_path / "latex.zip"
    result = exporting.export_latex(ws, data["pandoc"], settings, refs, str(pkg))
    names = zipfile.ZipFile(pkg).namelist()
    assert "manuscript/manuscript.tex" in names and "manuscript/sn-jnl.cls" in names
    assert "manuscript/figures/fig1.pdf" in names and "manuscript/references.bib" in names
    assert result["pdf"], "the LaTeX package compiles: " + result["log"][-1500:]


def test_docfile_round_trip(ws, tmp_path):
    from prose import docfile, pandoc_io
    md = open(SAMPLE).read()
    path = tmp_path / "paper.prose"
    review = {"comments": {"1": {"thread": [{"author": "Test", "date": "2026-11-13", "text": "A comment"}], "resolved": False}}}
    docfile.save(str(path), md, review, [{"id": "smith2020", "title": "x"}], {"journal": "nature"}, ws.assets, ["0123abcd.pdf"])
    out_assets = tmp_path / "assets2"
    got = docfile.load(str(path), str(out_assets))
    assert got["markdown"] == md
    assert got["review"] == review
    assert got["settings"]["journal"] == "nature" and got["settings"]["format"] == 1
    assert (out_assets / "0123abcd.pdf").exists()


# Equations: what the Equation dialog makes reaches the pages (Typst), LaTeX and Word as maths, not as
# raw TeX. The second line is what MathLive wrote before prose mapped its own commands
# (\differentialD, \exponentialE, \degree, \doubleprime): documents saved then still come out right.
EQUATIONS_MD = r"""# Equations

Typed: $h = \text{per tree}$, $\operatorname{ch}(x)$, $a\times b$, $a\div b$, $a\cdot b$, $a\:b$.

Saved before: $\int f\,\differentialD x$, $\exponentialE^{x}$, $30\degree$, $x^2\degree$, $f^{\doubleprime}$, $\mleft(x\mright)$.
"""
RAW_TEX = re.compile(r"\\\$|\\\\")   # (in Typst, maths pandoc couldn't read: \$\\frac…\$)
MATHLIVE_ONLY = ("differentialD", "exponentialE", "degree", "doubleprime", "mleft", "mright", "placeholder")


def through_editor(markdown: str) -> dict:
    """Markdown -> pandoc JSON -> the editor's document -> the pandoc JSON prose sends to pandoc."""
    from prose import pandoc_io
    pd = pandoc_io.md_to_json(markdown)
    out = subprocess.run([NODE, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)["pandoc"]


def omml_texts(docx_path) -> list[str]:
    xml = zipfile.ZipFile(docx_path).read("word/document.xml").decode()
    maths = re.findall(r"<m:oMath>.*?</m:oMath>", xml, re.S)
    return ["".join(re.findall(r"<m:t[^>]*>([^<]*)</m:t>", m)) for m in maths]


def test_equations_reach_typst_latex_and_word(ws, tmp_path):
    from prose import pandoc_io
    from prose.render import Renderer
    pd = through_editor(EQUATIONS_MD)
    sent = json.dumps(pd)
    assert not any(name in sent for name in MATHLIVE_ONLY), "MathLive's own commands are mapped before pandoc"
    # The pages (Typst): every equation converted (pandoc writes one it can't read as \$\\…\$, raw)
    body = pandoc_io.run(["-f", "json", "-t", "typst"], sent).decode()
    assert not RAW_TEX.search(body), body
    for part in ['upright("per tree")', '"ch"', "a times b", "a div b", "a dot.op b", "a med b", "upright(d) x", "upright(e)^x", "30^compose", "f''", "(x)"]:
        assert part in body, (part, body)
    res = Renderer(ws).render(pd, [], {"journal": "nature", "cites": False}, [])
    assert "error" not in res, res.get("error")
    # LaTeX: the TeX itself, standard
    tex = pandoc_io.json_to_latex(pd, "nature", {})
    for part in [r"\text{per tree}", r"\operatorname{ch}", r"a\times b", r"a\div b", r"a\cdot b", r"a\:b", r"\mathrm{d}x", r"\mathrm{e}^{x}",
                 r"30^{\circ}", r"x^2{}^{\circ}", "f''", r"\left(x\right)"]:
        assert part in tex, part
    assert not any("\\" + name in tex for name in MATHLIVE_ONLY)
    # Word: Word equations (OMML), with no TeX left in them
    docx = tmp_path / "eq.docx"
    pandoc_io.json_to_docx(pd, str(docx), "nature")
    texts = omml_texts(docx)
    assert len(texts) == 12, texts
    assert not any("\\" in t for t in texts), texts
    joined = " | ".join(texts)
    for part in ["per tree", "ch", "×", "÷", "⋅", "d", "e", "∘", "″"]:
        assert part in joined, (part, joined)


def test_every_equation_palette_button_converts():
    """Each symbol and structure in the Equation dialog's gallery (its boxes filled in) is maths in
    Typst and in Word, not raw TeX."""
    from prose import pandoc_io
    script = "import('./editor/src/mathtex.js').then((m) => console.log(JSON.stringify(m.MATH_PALETTE.flatMap((t) => t.items.map((i) => i.tex)))))"
    texes = json.loads(subprocess.run([NODE, "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert len(texes) > 100
    filled = []
    for t in texes:
        t = {"^": "x^{2}", "_": "x_{i}"}.get(t, t)
        filled.append(t.replace("#?", "{x}").replace("#0", "{x}").replace("#@", "y"))
    md = "# Palette\n\n" + "\n\n".join(f"${t}$" for t in filled) + "\n"
    pd = through_editor(md)
    body = pandoc_io.run(["-f", "json", "-t", "typst"], json.dumps(pd)).decode()
    bad = [line for line in body.splitlines() if RAW_TEX.search(line)]
    assert not bad, bad
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "palette.docx")
        pandoc_io.run(["-f", "json", "-t", "docx", "-o", out], json.dumps(pd))
        texts = omml_texts(out)
    assert len(texts) == len(filled)
    assert not [t for t in texts if "\\" in t], [t for t in texts if "\\" in t]
