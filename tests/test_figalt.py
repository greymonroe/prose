"""Alt text from a figure's file: a mosaic PDF's Subject (one page; a line per page, in order or by
"Page N"), the mosaic document beside it (`mosaic info --json`, when the PDF has all its pages), an
SVG's <desc>; read again only when the file changes."""
import json
import os
import stat
import sys

import pikepdf
import pytest

from prose import figalt, journalfigs


def pdf(path, pages, subject=None):
    p = pikepdf.new()
    for _ in range(pages):
        p.add_blank_page(page_size=(200, 100))
    if subject is not None:
        p.docinfo[pikepdf.Name.Subject] = pikepdf.String(subject)
    p.save(path)
    return str(path)


def test_from_the_pdfs_subject(tmp_path, monkeypatch):
    monkeypatch.setattr(journalfigs, "find_mosaic", lambda: None)
    one = pdf(tmp_path / "fig1.pdf", 1, "Roots of six trees, a to f.")
    assert figalt.alt_texts(one) == {1: "Roots of six trees, a to f."}
    every = pdf(tmp_path / "all.pdf", 2, "Figure 1: Roots.\nFigure 2: Leaves: two kinds.")
    assert figalt.alt_texts(every) == {1: "Roots.", 2: "Leaves: two kinds."}, "every page described: in order"
    some = pdf(tmp_path / "some.pdf", 3, "Page 3: Shoots.")
    assert figalt.alt_texts(some) == {3: "Shoots."}, "by a page's own name"
    named = pdf(tmp_path / "named.pdf", 3, "Roots: one.\nLeaves: two.")
    assert figalt.alt_texts(named) == {}, "named pages, not all described: can't be matched up"
    assert figalt.alt_texts(pdf(tmp_path / "none.pdf", 1)) == {}


def test_from_the_svg(tmp_path):
    svg = tmp_path / "fig.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" role="img" width="10" height="10"><title>Figure 1</title>'
                   '<desc>Six panels of root growth.</desc><rect width="10" height="10"/></svg>')
    assert figalt.alt_texts(str(svg)) == {1: "Six panels of root growth."}


@pytest.mark.skipif(sys.platform == "win32", reason="a shell script stands in for mosaic")
def test_from_the_mosaic_document_beside_it(tmp_path, monkeypatch):
    out = pdf(tmp_path / "main_figures_v1.pdf", 2, "Figure 1: From the PDF.")
    (tmp_path / "main_figures_v1.mosaic").write_text("{}")
    info = {"title": "Figures", "pages": [{"number": 1, "name": "Figure 1", "alt": "Roots, from mosaic."},
                                          {"number": 2, "name": "Figure 2", "alt": ""}]}
    fake = tmp_path / "mosaic"
    fake.write_text(f"#!/bin/sh\ncat <<'END'\n{json.dumps(info)}\nEND\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(journalfigs, "find_mosaic", lambda: str(fake))
    assert figalt.alt_texts(out) == {1: "Roots, from mosaic."}
    # (the PDF of only some of its pages: not matched by number, so the PDF's own Subject)
    info["pages"].append({"number": 3, "name": "Figure 3", "alt": "Extra."})
    fake.write_text(f"#!/bin/sh\ncat <<'END'\n{json.dumps(info)}\nEND\n")
    os.utime(tmp_path / "main_figures_v1.mosaic", ns=(1, 2_000_000_000))
    assert figalt.alt_texts(out) == {}, "two pages in the PDF, three in mosaic; and the Subject names one of two"


def test_the_api_gives_each_figure_its_pages_text(tmp_path, monkeypatch):
    monkeypatch.setattr(journalfigs, "find_mosaic", lambda: None)
    from prose.app.api import Api
    two = pdf(tmp_path / "two.pdf", 2, "Page 1: First.\nPage 2: Second.")
    got = Api().figure_alts([{"id": "fig-a", "original": two, "page": 2}, {"id": "fig-b", "original": two, "page": 1},
                             {"id": "fig-c", "original": str(tmp_path / "gone.pdf"), "page": 1}])
    assert got == [{"id": "fig-a", "alt": "Second."}, {"id": "fig-b", "alt": "First."}]
