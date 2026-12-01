"""The PDFium soak (run by tests/test_pdfium_threads.py in a process of its own, as a crash takes
the process down): pages of figures that embed PDFs (nested Form XObjects, as figures from R and
mosaic do) laid out, drawn and measured from four threads at once, while two more threads make
cyclic garbage, so Python's collector runs on threads that aren't using PDFium.

    python tests/pdfium_soak.py SECONDS FOLDER

Exits 0 when nothing went wrong; a crash inside PDFium ends it with a signal (a negative code)."""
from __future__ import annotations

import gc
import os
import random
import sys
import threading
import time
import traceback


def build(folder: str) -> tuple[bytes, str, str]:
    """(the 8-page document's PDF, the figure PDF it embeds, the inner PDF that figure embeds)."""
    import typst
    inner = os.path.join(folder, "inner.typ")
    with open(inner, "w", encoding="utf-8") as fh:
        fh.write('#set page(width: 90mm, height: 60mm, margin: 4mm)\n'
                 '#for i in range(12) { place(top + left, dx: i * 6mm, dy: i * 3mm, circle(radius: 3mm, fill: luma(40 + i * 15))) }\n'
                 '#text(size: 7pt)[Inner panel: allele frequency against position, chromosome 1.]\n')
    with open(os.path.join(folder, "inner.pdf"), "wb") as fh:
        fh.write(typst.compile(inner, format="pdf"))
    fig = os.path.join(folder, "figure.typ")
    with open(fig, "w", encoding="utf-8") as fh:
        fh.write('#set page(width: 180mm, height: 140mm, margin: 6mm)\n'
                 '#grid(columns: 2, gutter: 4mm, image("inner.pdf", width: 80mm), image("inner.pdf", width: 80mm),'
                 ' image("inner.pdf", width: 80mm), [#text(size: 6pt)[a, b, c: three panels of one figure.]])\n')
    with open(os.path.join(folder, "figure.pdf"), "wb") as fh:
        fh.write(typst.compile(fig, format="pdf", root=folder))
    main = os.path.join(folder, "main.typ")
    words = " ".join(["Aneuploidy and polyploidy in sunflower seedlings, measured by depth."] * 12)
    with open(main, "w", encoding="utf-8") as fh:
        fh.write('#set page(width: 210mm, height: 297mm, margin: 20mm)\n')
        for i in range(8):
            fh.write(f'{words}\n\n#figure(image("figure.pdf", width: 150mm), caption: [Figure {i + 1}.])\n\n'
                     '#pagebreak(weak: true)\n')
    return typst.compile(main, format="pdf", root=folder), os.path.join(folder, "figure.pdf"), os.path.join(folder, "inner.pdf")


def main() -> int:
    seconds, folder = float(sys.argv[1]), sys.argv[2]
    os.makedirs(folder, exist_ok=True)
    os.environ.setdefault("PROSE_CACHE", os.path.join(folder, "cache"))
    os.environ.setdefault("PROSE_HOME", os.path.join(folder, "home"))
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from prose import workspace
    from prose.journals import journal
    from prose.render import Renderer

    pdf, figure, inner = build(folder)
    ws = workspace.Workspace()
    name = ws.add_figure(figure)["asset"]
    asset = ws.asset_path(name)
    renderer = Renderer(ws)
    j = journal("nature")
    blocks = [{"id": "b1", "text": "Aneuploidy and polyploidy in sunflower seedlings, measured by depth. " * 40}]
    markers = [{"id": "b1", "page": 1, "y": 80.0}]
    renderer.pdf = pdf
    renderer._layout(pdf, markers, blocks, j)
    n = len(renderer.sizes)
    errors: list[str] = []
    counts: dict[str, int] = {}
    stop = time.monotonic() + seconds

    def loop(fn):
        def run():
            rnd = random.Random(id(fn))
            try:
                while time.monotonic() < stop:
                    fn(rnd)
                    counts[fn.__name__] = counts.get(fn.__name__, 0) + 1
            except Exception:   # noqa: BLE001 (any error is the soak failing)
                errors.append(traceback.format_exc())
        return run

    def layout(rnd):
        renderer._layout(pdf, markers, blocks, j)

    def page_png(rnd):
        with renderer.lock:
            renderer.pngs.clear()
        renderer.page_png(renderer.rev, rnd.randrange(n), rnd.choice((0.3, 0.5, 0.7)))

    def preview(rnd):
        scale = rnd.choice((0.2, 0.25, 0.3, 0.35))
        out, _ = ws.preview(name, 1, scale)
        try:
            os.remove(out)
        except OSError:
            pass

    def measure(rnd):
        workspace.measure(rnd.choice((asset, inner)))
        if rnd.random() < 0.3:   # (the 2400 dpi bands of a whole figure take a while)
            workspace.content_rows(rnd.choice((asset, inner)))

    def churn(rnd):
        for _ in range(100):
            a: list = []
            a.append(a)
            b = {"self": None}
            b["self"] = b
        gc.collect(rnd.choice((0, 0, 1, 2)))
        time.sleep(0.0005)

    threads = [threading.Thread(target=loop(f), daemon=True) for f in (layout, page_png, preview, measure, churn, churn)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(seconds + 120)
    if any(t.is_alive() for t in threads):
        print("SOAK a thread never finished (a hang)", flush=True)
        return 3
    if errors:
        print("SOAK errors:\n" + "\n".join(errors[:3]), flush=True)
        return 1
    print(f"SOAK ok {seconds:g} s, {n} pages, rounds {counts}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
