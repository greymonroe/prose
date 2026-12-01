"""A PDF of several pages placed one page or several at a time (each a figure of its own, its own
size), and the reference list as each journal's style gives it (numbered in the order cited, or
alphabetical), for the editor's list under References and the References pane."""
import os

import pytest


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import prose.app.api
    importlib.reload(prose.app.api)
    a = prose.app.api.Api()
    yield a


def test_pages_of_a_pdf(api, tmp_path):
    import typst
    src = tmp_path / "figs.typ"
    src.write_text("\n".join(f'#page(width: 180mm, height: {h}mm, margin: 0pt)[#rect(width: 100%, height: 50%, fill: luma(200))]'
                             for h in (100, 120, 80)))
    pdf = tmp_path / "main_figures.pdf"
    pdf.write_bytes(typst.compile(str(src), format="pdf"))
    doc_id = api.new_document()["docId"]
    info = api.add_figure(doc_id, str(pdf))
    assert info["pages"] == 3
    got = api.figure_pages(doc_id, info["asset"], [3, 2])
    assert got["count"] == 3
    assert [(p["page"], p["height"]) for p in got["pages"]] == [(3, 80.0), (2, 120.0)]
    assert all(p["crop_bottom"] > 0 for p in got["pages"]), "each cropped to its drawing"


def test_reference_list_for_the_editor(api):
    refs = [{"id": "smith2020", "type": "article-journal", "title": "Leaves of sunflower trees", "author": [{"family": "Smith", "given": "Ann"}],
             "issued": {"date-parts": [[2020]]}, "container-title": "Plant J", "volume": "12", "page": "1-9"},
            {"id": "jones2019", "type": "book", "title": "Fields", "author": [{"family": "Jones", "given": "Bob"}],
             "issued": {"date-parts": [[2019]]}, "publisher": "Press"},
            {"id": "adams2018", "type": "book", "title": "Uncited", "author": [{"family": "Adams", "given": "Cy"}], "issued": {"date-parts": [[2018]]}}]
    nature = api.bibliography(["smith2020", "jones2019"], refs, "nature")
    assert [e["id"] for e in nature] == ["smith2020", "jones2019"], "numbered as cited"
    assert nature[0]["html"].startswith('<div class="csl-left-margin">1.')
    genetics = api.bibliography(["smith2020", "jones2019", "missing"], refs, "genetics")
    assert [e["id"] for e in genetics] == ["jones2019", "smith2020"], "alphabetical; a key with no reference left out"
    assert "Jones B. 2019" in genetics[0]["html"]
    assert api.bibliography([], refs, "nature") == []


def test_svg_tiff_and_other_pictures(api, tmp_path):
    """Pictures prose doesn't place as they are: an SVG becomes a vector PDF of its size, a TIFF a PNG
    of its printed size; re-exported, the figure follows (and isn't taken as changed when it isn't)."""
    from PIL import Image
    doc_id = api.new_document()["docId"]
    svg = tmp_path / "plot.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="50mm" viewBox="0 0 120 50">'
                   '<rect x="5" y="5" width="110" height="40" fill="#cfe0f0"/></svg>')
    info = api.add_figure(doc_id, str(svg))
    assert info["asset"].endswith(".pdf") and (round(info["width"]), round(info["height"])) == (120, 50)
    assert info["crop_top"] > 4 and info["crop_bottom"] > 4, "cropped to the drawing like any PDF"
    tif = tmp_path / "photo.tif"
    Image.new("RGB", (600, 300), (90, 140, 200)).save(tif, dpi=(300, 300))
    t = api.add_figure(doc_id, str(tif))
    assert t["asset"].endswith(".png") and (round(t["width"], 1), round(t["height"], 1)) == (50.8, 25.4)
    figs = [{"id": "a", "asset": info["asset"], "original": str(svg), "page": 1}, {"id": "b", "asset": t["asset"], "original": str(tif), "page": 1}]
    assert api.check_figures(doc_id, figs) == [], "unchanged files aren't updates"
    svg.write_text(svg.read_text().replace("#cfe0f0", "#f0d0c0"))
    ups = api.check_figures(doc_id, figs)
    assert [u["id"] for u in ups] == ["a"] and ups[0]["asset"].endswith(".pdf")
    with pytest.raises(ValueError, match="EPS"):
        api.add_figure(doc_id, str(tmp_path / "old.eps"))


def test_citations_as_author_and_year_while_writing(api):
    """View ▸ Citations While Writing ▸ Author–Year: a journal that numbers its citations reads APA's
    author and year in the editor (its pages and exports keep the numbers); an author–year journal
    reads its own style there anyway."""
    refs = [{"id": "smith2020", "type": "article-journal", "title": "Leaves", "author": [{"family": "Smith", "given": "Ann"}, {"family": "Lee", "given": "Bo"}],
             "issued": {"date-parts": [[2020]]}, "container-title": "Plant J"},
            {"id": "jones2019", "type": "book", "title": "Fields", "author": [{"family": "Jones", "given": "Cy"}, {"family": "Kim", "given": "D"}, {"family": "Ng", "given": "E"}],
             "issued": {"date-parts": [[2019]]}, "publisher": "Press"}]
    cites = [["smith2020"], ["jones2019", "smith2020"]]
    assert api.citation_texts(cites, refs, "nature") == ["(Smith &amp; Lee, 2020)", "(Jones et al., 2019; Smith &amp; Lee, 2020)"]
    assert api.citation_texts(cites, refs, "genetics") == ["(Smith and Lee 2020)", "(Jones et al. 2019; Smith and Lee 2020)"]
    # The list as the text reads: APA's (alphabetical) while writing, Nature's (numbered as cited) otherwise
    assert [e["id"] for e in api.bibliography(["smith2020", "jones2019"], refs, "nature", True)] == ["jones2019", "smith2020"]
    assert [e["id"] for e in api.bibliography(["smith2020", "jones2019"], refs, "nature")] == ["smith2020", "jones2019"]
