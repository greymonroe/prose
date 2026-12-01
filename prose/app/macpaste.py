"""The Mac's clipboard for pasting (editor/src/paste.js): the HTML Word or a browser put there
(WebKit hands a page a cleaned copy, without Word's picture files), and pictures on their own: a
figure file copied in Finder, a PDF (mosaic, PowerPoint, Preview), a PNG or TIFF (screenshots,
other apps).

It's read when Paste is chosen (Edit ▸ Paste, ⌘V, the right-click menu: capture(), on the main
thread), as part of that paste, and kept while the clipboard stays the same, so the editor's
request a moment later gets that copy."""
from __future__ import annotations

_snap: dict = {}
PICTURE_TYPES = (("com.adobe.pdf", ".pdf"), ("public.png", ".png"), ("public.tiff", ".tiff"), ("public.jpeg", ".jpg"))
FIGURE_FILES = (".pdf", ".png", ".jpg", ".jpeg", ".svg", ".tif", ".tiff", ".gif", ".webp", ".bmp", ".heic", ".heif")


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _read(pasteboard=None) -> dict:
    """What the clipboard holds (on the main thread): {"count", "html", "files", "picture"}."""
    import AppKit
    pb = pasteboard or AppKit.NSPasteboard.generalPasteboard()
    types = [str(t) for t in (pb.types() or [])]
    snap = {"count": int(pb.changeCount()), "html": None, "files": [], "picture": None}
    if "public.html" in types:
        data = pb.dataForType_("public.html")
        if data is not None and data.length():
            snap["html"] = _decode(bytes(data))
    urls = pb.readObjectsForClasses_options_([AppKit.NSURL], {AppKit.NSPasteboardURLReadingFileURLsOnlyKey: True}) or []
    snap["files"] = [str(u.path()) for u in urls if u.path()]
    if not snap["html"] and not snap["files"]:
        for uti, ext in PICTURE_TYPES:
            if uti not in types:
                continue
            data = pb.dataForType_(uti)
            if data is None or not data.length():
                continue
            size = None
            if ext in (".png", ".tiff"):
                rep = AppKit.NSBitmapImageRep.imageRepWithData_(data)
                if rep is not None and rep.size().width > 0:
                    size = (float(rep.size().width), float(rep.size().height))   # points
            snap["picture"] = {"data": bytes(data), "ext": ext, "size_pt": size}
            break
    return snap


def capture() -> None:
    """Keep the clipboard as it is now (on the main thread, as Paste is chosen)."""
    try:
        snap = _read()
    except Exception:  # noqa: BLE001 (the paste goes ahead with WebKit's copy)
        return
    _snap.clear()
    _snap.update(snap)


def current() -> dict:
    """The clipboard as captured when Paste was chosen, if it hasn't changed since; else read now."""
    from .mactitle import on_main
    import AppKit
    count = on_main(lambda: int(AppKit.NSPasteboard.generalPasteboard().changeCount()))
    if _snap.get("count") == count:
        return dict(_snap)
    return on_main(_read)
