"""Figures cropped to their drawing: measured tight, then cropped the same way in the Typst pages,
the journal LaTeX package (trim and clip) and Word (a cropped PNG at the shown size). And crops by
hand, on all four sides, the same way."""
import io
import os
import re
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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


def figure_with_space(tmp_path):
    """A 180 x 170 mm page whose drawing runs from 8 mm to 108.5 mm down."""
    import typst
    src = tmp_path / "f.typ"
    src.write_text('#set page(width: 180mm, height: 170mm, margin: 0pt)\n'
                   '#place(top + left, dy: 8mm, rect(width: 180mm, height: 100.5mm, fill: luma(200), stroke: none))')
    pdf = tmp_path / "f.pdf"
    pdf.write_bytes(typst.compile(str(src), format="pdf"))
    return str(pdf)


def doc_with(info, crop=None):
    """A document with one figure: cropped to its drawing, or by hand (crop: top, bottom, left, right mm)."""
    if crop is None:
        kv = [["crop-top", f"{info['crop_top']}mm"], ["crop-bottom", f"{info['crop_bottom']}mm"], ["autocrop", "true"]]
    else:
        kv = [[f"crop-{k}", f"{v}mm"] for k, v in zip(("top", "bottom", "left", "right"), crop) if v]
    img = {"t": "Image", "c": [["", [], [["page", "1"], ["width", f"{info['width']}mm"], ["height", f"{info['height']}mm"], *kv]],
                               [{"t": "Str", "c": "Cropped"}], [f"assets/{info['asset']}", ""]]}
    fig = {"t": "Figure", "c": [["fig-a", [], []], [None, [{"t": "Plain", "c": [{"t": "Str", "c": "Cropped"}]}]],
                                [{"t": "Plain", "c": [img]}]]}
    return {"pandoc-api-version": [1, 23, 1], "meta": {"title": {"t": "MetaInlines", "c": [{"t": "Str", "c": "Crop"}]}},
            "blocks": [{"t": "Para", "c": [{"t": "Str", "c": "Text."}]}, fig]}


PAD = 0.5 * 25.4 / 72   # (0.5 pt kept around a drawing, in mm: workspace.CROP_PAD_PT)


def test_measured_tight(ws, tmp_path):
    """Measured tight to the ink (content_rows), then cropped with 0.5 pt of room kept (crop_rows)."""
    from prose import workspace
    path = figure_with_space(tmp_path)
    rows = workspace.content_rows(path)
    assert abs(rows["top"] - 8.0) <= 0.02 and abs(rows["bottom"] - 61.5) <= 0.02
    assert rows["top"] <= 8.0 and rows["bottom"] <= 61.5, "never cuts into the drawing"
    info = ws.add_figure(path)
    assert abs(info["crop_top"] - (8.0 - PAD)) <= 0.02 and abs(info["crop_bottom"] - (61.5 - PAD)) <= 0.02


def test_cropped_everywhere(ws, tmp_path):
    from prose import exporting
    from prose.render import Renderer
    info = ws.add_figure(figure_with_space(tmp_path))
    doc = doc_with(info)
    ws.renderer = Renderer(ws)
    res = ws.renderer.render(doc, [], {"journal": "nature"}, [])
    assert "error" not in res, res.get("error")
    # Typst: the figure is clipped to its drawing (the page's text sits right below it)
    src = ws.renderer.last_source
    assert f"crop-top: {info['crop_top']}mm" in src and f"crop-bottom: {info['crop_bottom']}mm" in src
    # LaTeX: trimmed and clipped, and the package compiles
    out = tmp_path / "crop.zip"
    result = exporting.export_latex(ws, doc, {"journal": "nature"}, [], str(out))
    tex = zipfile.ZipFile(out).read("manuscript/manuscript.tex").decode()
    assert re.search(r"trim=0 61\.3\d*mm 0 7\.8\d*mm,clip", tex), tex[tex.find("includegraphics"):][:120]
    assert result["pdf"], result["log"][-1500:]
    # Word: a PNG of just the drawing, shown 180 x 100.5 mm
    docx = tmp_path / "crop.docx"
    exporting.export_docx(ws, doc, {"journal": "nature"}, [], str(docx))
    z = zipfile.ZipFile(docx)
    media = [n for n in z.namelist() if n.startswith("word/media/")]
    from PIL import Image
    im = Image.open(io.BytesIO(z.read(media[0])))
    assert abs(im.height / im.width - (100.5 + 2 * PAD) / 180) < 0.01
    ext = re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', z.read("word/document.xml").decode())
    assert abs(int(ext.group(2)) / 36000 - (100.5 + 2 * PAD)) < 0.5


def figure_png(tmp_path, dpi=None):
    """A 3000 x 2000 px PNG (254 x 169.33 mm at 300 dpi) with a black box from (600, 400) to
    (2400, 1600) px; with dpi=None the file doesn't say its resolution (prose takes 300)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (3000, 2000), "white")
    ImageDraw.Draw(im).rectangle((600, 400, 2399, 1599), fill="black")
    path = tmp_path / "f.png"
    im.save(path, dpi=(dpi, dpi)) if dpi else im.save(path)
    return str(path)


def test_cropped_by_hand_everywhere(ws, tmp_path):
    """10 mm off the left, 7.5 off the right, 5 off the top, 40 off the bottom of the 180 x 170 mm
    page: 162.5 x 125 mm shows, in the pages, the LaTeX package and Word."""
    from prose import exporting
    from prose.render import Renderer
    info = ws.add_figure(figure_with_space(tmp_path))
    crop = (5, 40, 10, 7.5)
    doc = doc_with(info, crop)
    ws.renderer = Renderer(ws)
    res = ws.renderer.render(doc, [], {"journal": "nature"}, [])
    assert "error" not in res, res.get("error")
    src = ws.renderer.last_source
    assert "crop-top: 5mm, crop-bottom: 40mm, crop-left: 10mm, crop-right: 7.5mm" in src
    # LaTeX: trim takes left, bottom, right, top
    out = tmp_path / "hand.zip"
    result = exporting.export_latex(ws, doc, {"journal": "nature"}, [], str(out))
    tex = zipfile.ZipFile(out).read("manuscript/manuscript.tex").decode()
    assert "trim=10mm 40mm 7.5mm 5mm,clip" in tex, tex[tex.find("includegraphics"):][:120]
    assert result["pdf"], result["log"][-1500:]
    # Word: a PNG of what shows, 162.5 x 125 mm
    docx = tmp_path / "hand.docx"
    exporting.export_docx(ws, doc, {"journal": "nature"}, [], str(docx))
    z = zipfile.ZipFile(docx)
    media = [n for n in z.namelist() if n.startswith("word/media/")]
    from PIL import Image
    im = Image.open(io.BytesIO(z.read(media[0])))
    assert abs(im.width / exporting.WORD_DPI * 25.4 - 162.5) < 0.2 and abs(im.height / exporting.WORD_DPI * 25.4 - 125) < 0.2
    ext = re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', z.read("word/document.xml").decode())
    assert abs(int(ext.group(1)) / 36000 - 162.5) < 0.5 and abs(int(ext.group(2)) / 36000 - 125) < 0.5


def test_cropped_png_in_latex(ws, tmp_path):
    """A PNG that doesn't say its resolution goes into the LaTeX package already cropped (LaTeX
    would take it as 72 dpi and trim the wrong amount), at the width that shows."""
    from prose import exporting
    info = ws.add_figure(figure_png(tmp_path))
    assert abs(info["width"] - 254) < 0.01 and abs(info["crop_top"] - (33.87 - PAD)) < 0.02
    mm = 25.4 / 300
    doc = doc_with(info, (400 * mm, 400 * mm, 600 * mm, 600 * mm))
    out = tmp_path / "png.zip"
    result = exporting.export_latex(ws, doc, {"journal": "nature"}, [], str(out))
    z = zipfile.ZipFile(out)
    tex = z.read("manuscript/manuscript.tex").decode()
    assert "trim=" not in tex and "figures/fig1.png" in tex
    assert re.search(r"width=152\.4\d*mm", tex), tex[tex.find("includegraphics"):][:120]
    from PIL import Image
    im = Image.open(io.BytesIO(z.read("manuscript/figures/fig1.png")))
    assert im.size == (1800, 1200)
    # Just the black box: nothing white was left at the edges
    assert im.convert("L").getextrema() == (0, 0)
    assert result["pdf"], result["log"][-1500:]


PX_PER_MM = 4


def _rows(pdf_bytes):
    """A PDF's first page as the grey levels down its middle column, PX_PER_MM rows to the millimetre."""
    import pypdfium2 as pdfium
    im = pdfium.PdfDocument(pdf_bytes)[0].render(scale=PX_PER_MM * 25.4 / 72).to_pil().convert("L")
    return [im.getpixel((im.width // 2, y)) for y in range(im.height)]


@pytest.mark.parametrize("template", ["screen.typ", "ucdavis_dissertation/screen.typ", "cover_letter/screen.typ"])
def test_typst_crop_shows_the_drawing(tmp_path, template):
    """What a crop shows in the typeset pages, not just what it says: the drawing (grey, 8 to
    108.5 mm down) from the crop's top edge to its bottom one. Given only a width, Typst centred the
    whole picture in the shorter box, so it showed from (top + bottom) / 2 further down: blank at
    the bottom, the top of the drawing cut off (Figure 1, 15 Nov 2026)."""
    import typst
    figure_with_space(tmp_path)
    text = open(os.path.join(ROOT, "prose", "templates", template), encoding="utf-8").read()
    fn = re.search(r"^#let truesize\(.*?^\}\)$", text, re.S | re.M).group(0)
    for top, bottom in ((8, 61.5), (0.06, 44.92), (20, 0), (0, 40)):
        src = tmp_path / "t.typ"
        src.write_text(fn + "\n#set page(width: 180mm, height: auto, margin: 0pt)\n"
                       f'#truesize("f.pdf", width: 180mm, page: 1, crop-top: {top}mm, crop-bottom: {bottom}mm)\n')
        rows = _rows(typst.compile(str(src), root=str(tmp_path), format="pdf"))
        assert abs(len(rows) / PX_PER_MM - (170 - top - bottom)) <= 0.5
        # Grey where the drawing is, white where it isn't (a millimetre's leeway at its edges)
        for y, grey in enumerate(rows):
            at = top + (y + 0.5) / PX_PER_MM   # (millimetres down the page it came from)
            if 9 < at < 107.5:
                assert grey < 230, (top, bottom, round(at, 2), grey)
            elif at < 7 or at > 109.5:
                assert grey > 245, (top, bottom, round(at, 2), grey)


def test_figure_file_crop_shows_the_drawing(ws, tmp_path):
    """A figure exported as a PDF of its own (Export ▸ Figures), cropped to its drawing: grey from top to bottom."""
    from prose import exporting
    info = ws.add_figure(figure_with_space(tmp_path))
    kv = {"page": "1", "width": f"{info['width']}mm", "height": f"{info['height']}mm",
          "crop-top": f"{info['crop_top']}mm", "crop-bottom": f"{info['crop_bottom']}mm"}
    out = tmp_path / "fig1.pdf"
    exporting.figure_file(ws, f"assets/{info['asset']}", kv, "pdf", 300, str(out))
    rows = _rows(out.read_bytes())
    assert abs(len(rows) / PX_PER_MM - 100.5) <= 0.5
    assert all(g < 230 for g in rows[PX_PER_MM:-PX_PER_MM]), rows


def test_png_copy_named_for_its_page_and_resolution(ws, tmp_path):
    """Word's and the accessible PDF's PNG copies: page 2 of a PDF isn't page 1's picture again, and
    a 600 dpi copy isn't the 300 dpi one (both were once kept under one name)."""
    import typst
    from PIL import Image
    src = tmp_path / "two.typ"
    src.write_text('#set page(width: 50mm, height: 40mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: black)\n'
                   '#pagebreak()\n#set page(width: 80mm, height: 40mm)\n#rect(width: 100%, height: 100%, fill: black)')
    pdf = tmp_path / "two.pdf"
    pdf.write_bytes(typst.compile(str(src), format="pdf"))
    name = ws.add_figure(str(pdf))["asset"]
    one, two, fine = ws.png_copy(name, 1, 300), ws.png_copy(name, 2, 300), ws.png_copy(name, 1, 600)
    assert len({one, two, fine}) == 3
    sizes = [Image.open(os.path.join(ws.assets, n)).size for n in (one, two, fine)]
    assert abs(sizes[0][0] - 50 / 25.4 * 300) <= 1 and abs(sizes[1][0] - 80 / 25.4 * 300) <= 1
    assert abs(sizes[2][0] - 50 / 25.4 * 600) <= 1


def page_pdf(tmp_path, body: str, name: str = "p") -> str:
    import typst
    src = tmp_path / f"{name}.typ"
    src.write_text("#set page(width: 100mm, height: 60mm, margin: 0pt)\n" + body)
    out = tmp_path / f"{name}.pdf"
    out.write_bytes(typst.compile(str(src), format="pdf"))
    return str(out)


def test_room_kept_and_clamped_at_the_edge(ws, tmp_path):
    """0.5 pt kept above and below the drawing, but never past the page: a drawing that touches the
    top edge keeps a crop of 0 there."""
    from prose import workspace
    edge = page_pdf(tmp_path, '#place(top + left, rect(width: 100mm, height: 20mm, fill: black))', "edge")
    rows = workspace.crop_rows(edge)
    assert rows["top"] == 0.0 and abs(rows["bottom"] - (40 - PAD)) <= 0.02
    near = page_pdf(tmp_path, '#place(top + left, dy: 0.1mm, rect(width: 100mm, height: 20mm, fill: black))', "near")
    assert workspace.crop_rows(near)["top"] == 0.0, "0.1 mm from the edge: the room is clamped there"


def test_a_pale_band_is_drawing(tmp_path):
    """A pale grey band (luma 251), a light background panel, counts as drawing: not cropped away."""
    from prose import workspace
    path = page_pdf(tmp_path, '#place(top + left, dy: 10mm, rect(width: 100mm, height: 5mm, fill: luma(251)))\n'
                              '#place(top + left, dy: 30mm, rect(width: 100mm, height: 10mm, fill: black))', "pale")
    rows = workspace.content_rows(path)
    assert abs(rows["top"] - 10) <= 0.02 and abs(rows["bottom"] - 20) <= 0.02


def test_word_png_has_white_above_and_below(ws, tmp_path):
    """Word's (and LaTeX's) PNG of a figure cropped to its drawing: white rows above and below the
    ink, none of the drawing's edge rows cut."""
    from PIL import Image
    path = page_pdf(tmp_path, '#place(top + left, dy: 10.03mm, rect(width: 100mm, height: 30.05mm, fill: black))', "word")
    info = ws.add_figure(path)
    name = ws.png_copy(info["asset"], 1, 300, info["crop_top"], info["crop_bottom"])
    im = Image.open(os.path.join(ws.assets, name)).convert("L")
    rows = [im.crop((0, y, im.width, y + 1)).getextrema()[0] for y in range(im.height)]
    ink = [y for y, v in enumerate(rows) if v < 128]
    assert ink and ink[0] >= 1 and ink[-1] <= im.height - 2, (ink[:1], ink[-1:], im.height)
    assert rows[0] > 200 and rows[-1] > 200
    # Cropped tight (no room): the crop is rounded outward to whole pixels, so the drawing's partly
    # covered edge rows stay in the picture
    import math

    from prose import workspace
    tight = workspace.content_rows(path)
    name = ws.png_copy(info["asset"], 1, 300, tight["top"], tight["bottom"])
    im = Image.open(os.path.join(ws.assets, name))
    px = 300 / 25.4
    assert im.height == math.ceil(60 * px - 1e-9) - math.floor(tight["top"] * px) - math.floor(tight["bottom"] * px)
