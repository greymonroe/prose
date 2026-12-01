"""A journal's structure on its pages: a part it doesn't use (marked prose-unused by the editor) left
out with everything under it, and a heading it doesn't print (prose-headless: Nature's opening)
left out while its text stays. Figures in a part left out aren't counted."""
import io
import os
import re

import pytest

DOC = """---
title: "Structure"
---

# Short summary {.prose-unused}

Two sentences for a general reader.

## Its own subheading

More of the summary.

![A graphical abstract.](assets/11111111.pdf){#fig-ga page="1" width="40mm"}

# Introduction {.prose-headless}

The opening text.

# Results

As @fig-one shows.

![The first figure.](assets/11111111.pdf){#fig-one page="1" width="40mm"}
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
    src = tmp_path / "f.typ"
    src.write_text('#set page(width: 40mm, height: 20mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))')
    open(os.path.join(w.assets, "11111111.pdf"), "wb").write(typst.compile(str(src), format="pdf"))
    yield w
    w.close()


def test_left_out_of_the_pages(ws):
    import pypdfium2 as pdfium
    import typst

    from prose import pandoc_io
    from prose.render import Renderer
    r = Renderer(ws)
    res = r.render(pandoc_io.md_to_json(DOC), [], {"journal": "nature"}, [])
    assert "error" not in res, res.get("error")
    main = os.path.join(ws.dir, "main.typ") if os.path.exists(os.path.join(ws.dir, "main.typ")) else r.main
    d = pdfium.PdfDocument(io.BytesIO(typst.compile(main, root=ws.dir, format="pdf")))
    text = re.sub(r"\s+", " ", " ".join(d[i].get_textpage().get_text_range() for i in range(len(d))).replace(" ", " "))
    assert "Short summary" not in text and "Two sentences" not in text and "More of the summary" not in text
    assert "Introduction" not in text and "The opening text." in text
    assert "Results" in text
    # (the figure in the part left out isn't counted: the first one shown is Fig. 1)
    assert "As Fig. 1 shows." in text and "Fig. 1 | The first figure." in text and "graphical abstract" not in text


def test_the_reference_list_under_its_heading(ws):
    """Where the journal's order puts References (before its statements, as in Nature), the list is
    under that heading, not at the end."""
    import pypdfium2 as pdfium
    import typst

    from prose import pandoc_io
    from prose.render import Renderer
    doc = "---\ntitle: \"Refs\"\n---\n\n# Results\n\nTrees die [@smith2020].\n\n# References\n\n# Data availability\n\nIn a repository.\n"
    refs = [{"id": "smith2020", "type": "article-journal", "title": "Leaves of sunflower trees", "author": [{"family": "Smith", "given": "A"}],
             "issued": {"date-parts": [[2020]]}, "container-title": "J"}]
    r = Renderer(ws)
    res = r.render(pandoc_io.md_to_json(doc), [], {"journal": "nature", "cites": True}, refs)
    assert "error" not in res, res.get("error")
    main = os.path.join(ws.dir, "main.typ") if os.path.exists(os.path.join(ws.dir, "main.typ")) else r.main
    d = pdfium.PdfDocument(io.BytesIO(typst.compile(main, root=ws.dir, format="pdf")))
    text = re.sub(r"\s+", " ", " ".join(d[i].get_textpage().get_text_range() for i in range(len(d))))
    assert text.index("References") < text.index("Smith") < text.index("Data availability"), text
