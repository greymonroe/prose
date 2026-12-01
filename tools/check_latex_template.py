"""Check a journal's LaTeX template: export the sample paper (editor/tests/fixtures/sample.md, with
a test figure and two references) as that journal's LaTeX package, compile it with Tectonic, and
save page pictures to look at.

Usage: python tools/check_latex_template.py <journal key> [out folder]
Prints "PDF: True" when the package compiles.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
key = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix=f"prose-latex-{key}-")
os.makedirs(out, exist_ok=True)
os.environ.setdefault("PROSE_CACHE", os.path.join(out, "cache"))

import typst  # noqa: E402

from prose import exporting, pandoc_io  # noqa: E402
from prose.workspace import Workspace  # noqa: E402

# 1. The sample paper through the editor's converter (as the app sends it)
md = open(os.path.join(ROOT, "editor", "tests", "fixtures", "sample.md")).read()
pd = pandoc_io.md_to_json(md)
node = os.path.join(os.path.dirname(sys.executable), "node")
data = json.loads(subprocess.run([node, os.path.join(ROOT, "editor", "tools", "render-json.mjs")], input=json.dumps(pd),
                                 capture_output=True, text=True, check=True).stdout)
doc = data["pandoc"]
doc["blocks"] = [b for b in doc["blocks"] if not (b.get("t") == "RawBlock" and b["c"][0] == "typst")]

# 2. Its figure and references
ws = Workspace()
src = os.path.join(out, "fig.typ")
open(src, "w").write('#set page(width: 180mm, height: 120mm, margin: 0pt)\n#rect(width: 100%, height: 100%, fill: luma(220))[Test figure]')
open(os.path.join(ws.assets, "0123abcd.pdf"), "wb").write(typst.compile(src, format="pdf"))
refs = [{"id": "smith2020", "type": "article-journal", "title": "A made-up paper", "author": [{"family": "Smith", "given": "Alice"}],
         "issued": {"date-parts": [[2020]]}, "container-title": "Journal of Examples", "volume": "12", "page": "34-56", "DOI": "10.1234/x"},
        {"id": "jones2019", "type": "book", "title": "A made-up book", "author": [{"family": "Jones", "given": "Bob"}],
         "issued": {"date-parts": [[2019]]}, "publisher": "Example Press"}]

# 3. Export, compile, and picture the first pages
for submission in (False, True):
    zpath = os.path.join(out, f"{key}{'-submission' if submission else ''}.zip")
    res = exporting.export_latex(ws, doc, {"journal": key, "cites": True, "submission": submission}, refs, zpath)
    print(f"{'submission' if submission else 'standard'}: PDF: {res['pdf']}")
    if not res["pdf"]:
        print(res["log"][-3000:])
        continue
    folder = os.path.join(out, "submission" if submission else "standard")
    shutil.rmtree(folder, ignore_errors=True)
    zipfile.ZipFile(zpath).extractall(folder)
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(os.path.join(folder, "manuscript", "manuscript.pdf"))
    for i in range(min(len(pdf), 4)):
        pdf[i].render(scale=1.0).to_pil().save(os.path.join(out, f"{'sub' if submission else 'std'}-page{i + 1}.png"))
    print(f"  pages: {len(pdf)}; pictures in {out}")
ws.close()
