"""A General document's own look (its styles, Home ▸ Font, and its theme, Layout ▸ Theme) in its LaTeX
package: the fonts, sizes and heading colour prose's pages have, measured from the PDF Tectonic makes
of it (read as tools/measure_journal_layout.py reads PDFs, through prose/pdf.py's helper). A journal's
LaTeX, and a General document with no look of its own, are as they were."""
import importlib.util
import os
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _tool():
    spec = importlib.util.spec_from_file_location("measure_journal_layout", os.path.join(ROOT, "tools", "measure_journal_layout.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TOOL = _tool()
LOOK = {"journal": "general",
        "styles": {"normal": {"font": "Georgia", "size": 11}, "title": {"font": "Helvetica"},
                   "h1": {"font": "Helvetica", "size": 16}, "caption": {"size": 9}},
        # (the Report theme's look: a teal Heading 1, the title on the left, legends in a sans serif)
        "look": {"h1-color": "#0b6e6e", "title-align": "left", "caption-font": "Helvetica"}}


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib
    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    w = prose.workspace.Workspace()
    TOOL.figure_pdf(os.path.join(w.assets, "fig1.pdf"), 80, 60)
    TOOL.figure_pdf(os.path.join(w.assets, "fig2.pdf"), 160, 90)
    yield w
    w.close()


def export(ws, tmp_path, settings, name="out.zip", build_pdf=False):
    from prose import exporting
    out = str(tmp_path / name)
    got = exporting.export_latex(ws, TOOL.sample_manuscript(), {"cites": True, **settings}, TOOL.REFERENCES, out, build_pdf=build_pdf)
    z = zipfile.ZipFile(out)
    return got, z.read("manuscript/manuscript.tex").decode("utf-8"), z


def tectonic():
    from prose.tools import tool
    t = tool("tectonic") or os.path.join(os.path.dirname(sys.executable), "tectonic")
    return t if os.path.exists(t) else None


def find(pdf_path, text):
    """The font and size of the first characters spelling `text`, on any page."""
    from prose import pdf
    for page in range(1, pdf.page_count(pdf_path) + 1):
        chars = [c for c in pdf.chars(pdf_path, page) if c[0].strip()]
        s = "".join(c[0] for c in chars)
        i = s.find(text.replace(" ", ""))
        if i >= 0:
            return chars[i][1], chars[i][2]
    raise AssertionError(f"{text!r} not in the PDF")


def pdf_name(family):
    return family.replace(" ", "")


def test_journal_and_plain_general_latex_unchanged(ws, tmp_path):
    """A journal's LaTeX is its publisher's class whatever the document's own styles; a General
    document with no look of its own keeps LaTeX's standard article (Latin Modern)."""
    for key in ("nature", "genetics"):
        _, plain, _ = export(ws, tmp_path, {"journal": key}, f"{key}-plain.zip")
        _, own, _ = export(ws, tmp_path, {**LOOK, "journal": key}, f"{key}-own.zip")
        assert plain == own, key
        assert "fontspec" not in own
    _, general, _ = export(ws, tmp_path, {"journal": "general"}, "general.zip")
    assert "\\usepackage{lmodern}" in general and "fontspec" not in general


def test_general_look_in_the_latex(ws, tmp_path):
    from prose import latexlook
    _, tex, _ = export(ws, tmp_path, LOOK)
    normal = latexlook.resolve("Georgia")[0]
    assert "\\usepackage{fontspec}" in tex and "lmodern" not in tex
    assert f"\\setmainfont{normal}" in tex
    assert "\\color[HTML]{0B6E6E}" in tex, "Heading 1 in the theme's colour"
    assert "{\\raggedright\\prosetitlefont\\fontsize{17bp}" in tex, "the title on the left, at the pages' 17 pt"
    assert "\\captionsetup{font=prose}" in tex and "\\fontsize{9bp}" in tex


@pytest.mark.skipif(tectonic() is None, reason="needs Tectonic")
def test_general_look_compiles_with_the_pages_fonts_and_sizes(ws, tmp_path):
    """Measured from the PDF: the text, Heading 1, Heading 2, the title and the legends in the
    document's fonts at its sizes (each font as this computer has it, or its look-alike)."""
    from prose import latexlook
    got, _, z = export(ws, tmp_path, LOOK, build_pdf=True)
    assert got["pdf"], got["log"]
    path = str(tmp_path / "manuscript.pdf")
    with open(path, "wb") as fh:
        fh.write(z.read("manuscript/manuscript.pdf"))
    serif = pdf_name(latexlook.resolve("Georgia")[1])
    sans = pdf_name(latexlook.resolve("Helvetica")[1])
    times = pdf_name(latexlook.resolve("Times New Roman")[1])   # (Linux: Liberation Serif, its look-alike)
    checks = {"Paragraph 1.": (serif, 11), "Introduction": (sans, 16), "Growth of the trees": (times, 12),
              "Seasonal growth": (sans, 17), "Shoot growth over the season": (sans, 9)}
    for text, (family, size) in checks.items():
        font, pt = find(path, text)
        assert font.replace("PS", "").startswith(family) or family.lower() in font.lower(), (text, font, family)
        # (Helvetica's size reads 0.4 % small from the PDF, as LaTeX writes it)
        assert abs(pt - size) < 0.1, (text, pt, size)


def test_a_missing_font_falls_back_and_says_so():
    """A font this computer doesn't have: its look-alike if there is one, else the TeX Gyre font of its
    kind, which every LaTeX has; the export says so."""
    from prose import latexlook
    assert latexlook.resolve("Calibri", set())[1] == "TeX Gyre Heros"
    assert latexlook.resolve("Garamond", set())[1] == "TeX Gyre Termes"
    assert latexlook.resolve("Courier New", set())[1] == "TeX Gyre Cursor"
    assert latexlook.resolve("Palatino", set())[1] == "TeX Gyre Pagella"
    assert latexlook.resolve("Times New Roman", {"liberation serif"})[1] == "Liberation Serif"
    look, notes = latexlook.latex_look({**LOOK, "styles": {"normal": {"font": "Calibri"}}}, have=set())
    assert "\\setmainfont{texgyreheros}[Extension=.otf" in look
    assert any(n.startswith("Calibri isn't on this computer: the LaTeX uses TeX Gyre Heros") for n in notes)


@pytest.mark.skipif(tectonic() is None, reason="needs Tectonic")
def test_no_fonts_here_still_compiles(ws, tmp_path, monkeypatch):
    from prose import latexlook
    monkeypatch.setattr(latexlook, "_installed", {})
    got, _, z = export(ws, tmp_path, LOOK, build_pdf=True)
    assert got["pdf"], got["log"]
    assert any("Georgia isn't on this computer" in n for n in got["notes"])
    path = str(tmp_path / "gyre.pdf")
    with open(path, "wb") as fh:
        fh.write(z.read("manuscript/manuscript.pdf"))
    assert find(path, "Paragraph 1.")[0].lower().startswith("texgyretermes")


@pytest.mark.skipif(tectonic() is None, reason="needs Tectonic")
def test_a_look_latex_cant_typeset_never_fails_the_export(ws, tmp_path, monkeypatch):
    from prose import latexlook
    monkeypatch.setattr(latexlook, "latex_look", lambda settings, have=None: ("\\undefinedcommandhere", []))
    got, tex, _ = export(ws, tmp_path, LOOK, build_pdf=True)
    assert got["pdf"]
    assert "\\usepackage{lmodern}" in tex, "the standard article in the zip, as compiled"
    assert got["notes"][0].startswith("Your fonts and styles couldn't be typeset in LaTeX")
