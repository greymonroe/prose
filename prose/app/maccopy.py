"""The Mac's clipboard after prose copies (editor/src/copyword.js): the HTML other apps read
(public.html) made prose's own, without the colours WebKit writes into it.

WebKit keeps a page's copy two ways: as the page wrote it, for pages (com.apple.WebKit.custom-
pasteboard-data, which prose's own paste reads), and "cleaned" for other apps, with every style it
works out written in, the text's colour too (black; white in a dark window). Word takes that colour
as chosen, so text pasted into Word's dark page was black on black. Only the HTML for other apps is
replaced, on the same clipboard item, so prose's own copy, the plain text and the clipboard's
change count stay as they are; nothing is done unless the clipboard still holds this copy."""
from __future__ import annotations

import time

CUSTOM = "com.apple.WebKit.custom-pasteboard-data"
HTML_TYPES = ("public.html",)   # ("Apple HTML pasteboard type", its old name, follows it)


def _same_text(a: str | None, b: str) -> bool:
    norm = lambda s: " ".join((s or "").split())   # noqa: E731  (no-break spaces too)
    return norm(a) == norm(b)


def _replace(pb, html: str, text: str) -> bool:
    """On the main thread: whether the clipboard holds this copy (WebKit's, with this plain text), its
    HTML for other apps now prose's."""
    import AppKit
    types = [str(t) for t in (pb.types() or [])]
    if CUSTOM not in types or "public.html" not in types or not _same_text(pb.stringForType_("public.utf8-plain-text"), text):
        return False
    data = html.encode("utf-8")
    pb.addTypes_owner_(list(HTML_TYPES), None)
    for t in HTML_TYPES:
        pb.setData_forType_(AppKit.NSData.dataWithBytes_length_(data, len(data)), t)
    return True


def fix_copy(html: str, text: str, pasteboard=None, wait: float = 1.0, run=None) -> bool:
    """Put prose's HTML (for Word: copyword.js) where other apps read the copy whose plain text is
    text: once WebKit has written that copy (waiting up to `wait` seconds for it), and again a moment
    later, in case WebKit wrote it only then. Whether it was done. run: how the main thread runs it
    (on_main; the tests run it where they are)."""
    import AppKit
    if run is None:
        from .._labapp.mac import on_main as run
    end = time.monotonic() + wait
    done = False
    while True:
        if run(lambda: _replace(pasteboard or AppKit.NSPasteboard.generalPasteboard(), html, text)):
            if done:
                return True
            done = True
            time.sleep(0.2)
            continue
        if time.monotonic() > end:
            return done
        time.sleep(0.05)
