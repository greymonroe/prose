"""PLOS writes a supplementary figure's word after its number, so a lettered panel reads "S2B Fig"
and a list "S2B and S2C Fig" (fix plan 2026-11-16, figrefs2): the editor keeps the number linked and
the letters and the word as text after it, and the pages (Typst), LaTeX and Word print it so; Nature
prints the same figure's panels "Supplementary Fig. 2b,c"."""
import json
import os
import re
import subprocess
import sys
import zipfile

from prose import journals, pandoc_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_URL = __import__("pathlib").Path(ROOT).as_uri()   # (what an import names: a path only works as one off Windows)
NODE = os.path.join(os.path.dirname(sys.executable), "node")

# One main figure and two supplementary ones; the paragraph as the editor writes it in each journal
SCRIPT = r'''
const S = process.argv[1] + "/editor/src/";
const { schema } = await import(S + "schema.js");
const { docToPandoc } = await import(S + "pandoc.js");
const N = schema.nodes, t = (x) => schema.text(x);
const fig = (id) => N.figure.create({ id, asset: "a.pdf", width: 89, height: 50 }, N.figcaption.create(null, t("A figure.")));
const x = (target, form) => N.xref.create({ target, form });
const para = { plos: [t("Leaves ("), x("sfig-b", "plural"), t("B and "), x("sfig-b", "number"), t("C Fig).")],
  nature: [t("Leaves ("), x("sfig-b", "label"), t("b,c).")] }[process.argv[2]];
const doc = N.doc.create(null, [N.title.create(null, t("T")), N.paragraph.create(null, para), fig("fig-a"), N.supplement.create(null, [fig("sfig-a"), fig("sfig-b")])]);
console.log(JSON.stringify(docToPandoc(doc, {}, { supp: JSON.parse(process.argv[3]) })));
'''


def editor_json(which, journal):
    out = subprocess.run([NODE, "--input-type=module", "-e", SCRIPT, ROOT_URL, which, json.dumps(journals.supplement_spec(journal))],
                         capture_output=True, text=True, encoding="utf-8", check=True, cwd=os.path.join(ROOT, "editor")).stdout
    return json.loads(out)


def printed(d, journal, tmp_path):
    """The paragraph as the pages, LaTeX and Word print it"""
    typ = pandoc_io.json_to_typst(d, journal, {})
    tex = pandoc_io.json_to_latex(d, journal, {})
    out = tmp_path / f"{journal}.docx"
    pandoc_io.json_to_docx(d, str(out), journal)
    word = re.sub(r"<[^>]+>", "", zipfile.ZipFile(out).read("word/document.xml").decode())
    return [re.search(r"Leaves \([^)]*\)", s.replace("~", " ").replace(" ", " ")).group(0) for s in (typ, tex, word)]


def test_plos_letters_before_its_word_nature_after_its_words(tmp_path):
    assert printed(editor_json("plos", "plos_genetics"), "plos_genetics", tmp_path) == ["Leaves (S2B and S2C Fig)"] * 3
    assert printed(editor_json("nature", "nature"), "nature", tmp_path) == ["Leaves (Supplementary Fig. 2b,c)"] * 3
