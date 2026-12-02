"""Left out (Format ▸ Leave Out, ⌘/): kept in the document, never printed.

Words, a paragraph, a figure and a citation left out are in none of the outputs: not on the pages
(or the PDF, typeset from the same source), not in Word, not in the LaTeX source. The figure after
the left-out one is Fig. 1, and a reference cited only in left-out text isn't in the reference
list. The same whichever way the document comes: as the editor sends it (editor/src/leaveout.js
leaves it out first) or as it's saved (Span.leftout and Div.leftout, which prose.lua drops)."""
import json
import os
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_URL = __import__("pathlib").Path(ROOT).as_uri()   # (what an import names: a path only works as one off Windows)
NODE = os.path.join(os.path.dirname(sys.executable), "node")
sys.path.insert(0, ROOT)

from prose import exporting  # noqa: E402

# (distinctive words: each left-out one is in nothing printed)
GONE = ("Zanzibarian", "Quixotic", "Xylophone", "Zygomorphic")
KEPT = ("Kept words here", "Kept legend", "Leeward")

SCRIPT = """
import { schema } from "%(root)s/editor/src/schema.js";
import { docToPandoc } from "%(root)s/editor/src/pandoc.js";
const N = schema.nodes, M = schema.marks, LO = M.leftout.create();
const t = (s, marks = []) => schema.text(s, marks);
const fig = (id, asset, cap) => N.figure.create({ id, asset, width: 40, height: 20 }, N.figcaption.create(null, t(cap)));
const doc = N.doc.create(null, [N.title.create(null, t("Roots in shade")),
  N.heading.create({ level: 1 }, t("Introduction")),
  N.paragraph.create(null, [t("Kept words here, "), t("Zanzibarian hedgehogs", [LO]), t(" and more.")]),
  N.paragraph.create(null, t("Quixotic placeholder paragraph.", [LO])),
  N.paragraph.create(null, [t("Cited "), N.citation.create({ keys: ["lee2020"] }), t(" "),
    N.citation.create({ keys: ["smith2019"] }, null, [LO]), t(" (see "), N.xref.create({ target: "fig-b" }), t(").")]),
  fig("fig-a", "11111111.pdf", "Xylophone legend.").mark([LO]),
  fig("fig-b", "22222222.pdf", "Kept legend."),
]);
const out = {};
for (const mode of ["editor", "saved"]) out[mode] = docToPandoc(doc, {}, { leaveOut: mode === "editor" });
process.stdout.write(JSON.stringify(out));
"""

REFS = [
    {"id": "lee2020", "type": "article-journal", "title": "Leeward lichens of granite", "author": [{"family": "Lee", "given": "Ana"}],
     "issued": {"date-parts": [[2020]]}, "container-title": "Lichen Letters"},
    {"id": "smith2019", "type": "article-journal", "title": "Zygomorphic flowers of bogs", "author": [{"family": "Smith", "given": "Ben"}],
     "issued": {"date-parts": [[2019]]}, "container-title": "Bog Botany"},
]


def flat(text: str) -> str:
    return " ".join(text.replace(" ", " ").split())


def pdf_text(data: bytes) -> str:
    import pypdfium2
    doc = pypdfium2.PdfDocument(data)
    return flat(" ".join(doc[i].get_textpage().get_text_range() for i in range(len(doc))))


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
        src.write_text("#set page(width: 40mm, height: 20mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))")
        open(os.path.join(w.assets, f"{name}.pdf"), "wb").write(typst.compile(str(src), format="pdf"))
    yield w
    w.close()


def documents(tmp_path):
    path = tmp_path / "docs.mjs"
    path.write_text(SCRIPT % {"root": ROOT_URL}, encoding="utf-8")
    got = subprocess.run([NODE, str(path)], capture_output=True, text=True, encoding="utf-8")
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def assert_left_out(text: str, where: str, fig_one: bool = False):
    for w in GONE:
        assert w not in text, f"{where}: {w!r} printed\n{text[:2000]}"
    for w in KEPT:
        assert w in text, f"{where}: {w!r} missing\n{text[:2000]}"
    assert "here, and more." in text, f"{where}: the space it left\n{text[:2000]}"
    if fig_one:
        assert re.search(r"Fig(\.|ure) 1\b", text) and not re.search(r"Fig(\.|ure) 2\b", text), f"{where}: the figure after it isn't Fig. 1\n{text[:2000]}"


def test_the_saved_form_keeps_it(tmp_path):
    saved = json.dumps(documents(tmp_path)["saved"])
    for w in ("Zanzibarian", "Quixotic", "Xylophone", "smith2019"):
        assert w in saved
    assert '"leftout"' in saved


@pytest.mark.parametrize("key", ["nature", "general"])
def test_left_out_of_every_export(tmp_path, ws, key):
    from prose.render import Renderer
    import typst
    if getattr(ws, "renderer", None) is None:
        ws.renderer = Renderer(ws)
    docs = documents(tmp_path)
    for mode, pd in docs.items():
        # (the app sends the references the document without what's left out cites, app.js
        # exportReferences; all of them as saved, where it's prose.lua that drops the citation)
        refs = REFS[:1] if mode == "editor" else REFS
        # Typeset Pages, and the PDF (exporting.export_pdf typesets the same source)
        src = ws.renderer.typst_source(pd, {"journal": key, "cites": True}, refs)
        p = os.path.join(ws.dir, f"{mode}.typ")
        open(p, "w", encoding="utf-8").write(src)
        pages = pdf_text(typst.compile(p, root=ws.dir, format="pdf"))
        assert_left_out(pages, f"{key} {mode} pages", fig_one=True)
        # Word
        docx = tmp_path / f"{mode}.docx"
        exporting.export_docx(ws, pd, {"journal": key, "cites": True}, refs, str(docx))
        word = flat(re.sub(r"<[^>]+>", " ", zipfile.ZipFile(docx).read("word/document.xml").decode("utf-8")))
        word = re.sub(r"\s+([,.)])", r"\1", word)   # (Word's runs split around punctuation)
        assert_left_out(word, f"{key} {mode} Word", fig_one=True)
        # LaTeX
        out = tmp_path / f"{mode}.zip"
        exporting.export_latex(ws, pd, {"journal": key, "cites": True}, refs, str(out), build_pdf=False)
        z = zipfile.ZipFile(out)
        tex = flat("\n".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".tex")))
        bib = "\n".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".bib"))
        # (its reference list is what the source cites: smith2019 isn't, so it isn't listed)
        assert_left_out(tex + " " + ("Leeward" if "Leeward" in bib else ""), f"{key} {mode} LaTeX")
        assert "lee2020" in tex and "smith2019" not in tex, tex[-3000:]
        assert "11111111" not in " ".join(z.namelist()), "the left-out figure's file isn't packaged"
