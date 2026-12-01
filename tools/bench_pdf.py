"""Page-render timing for prose.pdf (fix plan Stage 3: before/after the PDF helper).

    python tools/bench_pdf.py <prose folder to time> <scratch folder>

Builds the soak's 8-page document (each page a figure PDF that embeds a PDF), then times:
- page: pdf.render_png(document bytes, page, scale=2) for every page, one at a time (what the
  editor asks for when a page scrolls into view, before the PNG cache has it)
- page4: the same 8 pages asked for by 4 threads at once
- preview: pdf.render_png(figure path, 1, scale=150/72) (a figure preview)
- layout: pdf.sizes + pdf.text_bounded on the document bytes (after each typeset)
"""
import os
import statistics
import sys
import threading
import time

tree, folder = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
sys.path.insert(0, os.path.join(tree, "tests"))
os.makedirs(folder, exist_ok=True)
os.environ.setdefault("PROSE_CACHE", os.path.join(folder, "cache"))
os.environ.setdefault("PROSE_HOME", os.path.join(folder, "home"))
import pdfium_soak  # noqa: E402
from prose import pdf  # noqa: E402

print("prose.pdf from", pdf.__file__)
doc, figure, _inner = pdfium_soak.build(folder)
doc = bytes(doc)
n = pdf.page_count(doc)


def ms(f, *a, **k):
    t = time.perf_counter()
    f(*a, **k)
    return (time.perf_counter() - t) * 1000


# warm up (since Stage 3 the first call starts the PDF helper)
t0 = time.perf_counter()
pdf.render_png(doc, 1, scale=2.0)
print(f"first call (incl. start-up): {(time.perf_counter() - t0) * 1000:.0f} ms")

page = [ms(pdf.render_png, doc, i, scale=2.0) for _ in range(5) for i in range(1, n + 1)]
preview = [ms(pdf.render_png, figure, 1, scale=150 / 72) for _ in range(20)]
layout = [ms(lambda: (pdf.sizes(doc), pdf.text_bounded(doc, {p: (50, 50, 550, 790) for p in range(2, n + 1)}))) for _ in range(10)]


def four():
    pages = list(range(1, n + 1)) * 2
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not pages:
                    return
                p = pages.pop()
            pdf.render_png(doc, p, scale=2.0)
    ts = [threading.Thread(target=work) for _ in range(4)]
    t = time.perf_counter()
    for x in ts:
        x.start()
    for x in ts:
        x.join()
    return (time.perf_counter() - t) * 1000 / (2 * n)


page4 = [four() for _ in range(5)]


def show(name, xs):
    print(f"{name:8s} median {statistics.median(xs):7.1f} ms   mean {statistics.mean(xs):7.1f}   p90 {sorted(xs)[int(len(xs) * 0.9) - 1]:7.1f}   n={len(xs)}")


show("page", page)
show("page4", page4)
show("preview", preview)
show("layout", layout)
