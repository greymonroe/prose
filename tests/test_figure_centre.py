"""A figure wider than the text (180 mm on A4 with 25 mm margins) centred on the page, over both
margins alike: 15 to 195 mm. prose moved it half its overhang to the left after Typst had centred
it already, so it hung 20 mm over the left margin and not at all over the right (15 Nov 2026).
Narrower figures stay centred; the editor centres both already (app.css)."""
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def extent(typst_src, tmp_path):
    """Where the black on the page runs, left to right, in millimetres (below the top 25 mm)."""
    import pypdfium2 as pdfium
    import typst
    src = tmp_path / "t.typ"
    src.write_text(typst_src)
    im = pdfium.PdfDocument(typst.compile(str(src), root=str(tmp_path), format="pdf"))[0].render(scale=4 / (72 / 25.4)).to_pil().convert("L")
    px = im.width / 210
    box = im.crop((0, int(25 * px), im.width, int(150 * px))).point(lambda v: 255 if v < 128 else 0).getbbox()
    return round(box[0] / px, 1), round(box[2] / px, 1)


@pytest.mark.parametrize("template", ["screen.typ", "ucdavis_dissertation/screen.typ", "cover_letter/screen.typ"])
def test_wide_figures_centred_on_the_page(tmp_path, template):
    import typst
    art = tmp_path / "art.typ"
    art.write_text('#set page(width: 180mm, height: 60mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: black)')
    (tmp_path / "block.pdf").write_bytes(typst.compile(str(art), format="pdf"))
    text = open(os.path.join(ROOT, "prose", "templates", template), encoding="utf-8").read()
    fn = re.search(r"^#let truesize\(.*?^\}\)$", text, re.S | re.M).group(0) + '\n#set page(paper: "a4", margin: 25mm)\n'
    cases = {
        "a figure": '#figure(truesize("block.pdf", width: W, page: 1), caption: [A caption.])',
        "a figure floated to the top": '#figure(placement: top, truesize("block.pdf", width: W, page: 1), caption: [A caption.])',
        "a figure in justified text": '#set par(justify: true)\n#figure(truesize("block.pdf", width: W, page: 1), caption: [A caption.])',
        "in left-aligned text": '#set align(left)\n#truesize("block.pdf", width: W, page: 1)',
    }
    for name, body in cases.items():
        assert extent(fn + body.replace("W", "180mm"), tmp_path) == (15.0, 195.0), name
        if name.startswith("a figure"):
            assert extent(fn + body.replace("W", "120mm"), tmp_path) == (45.0, 165.0), name
