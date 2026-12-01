"""Copying from prose into Word (22 Nov 2026): the clipboard's HTML for other apps replaced by
prose's own, without the black WebKit writes into it, so Word gives the text its Automatic colour.
On a private clipboard, never the real one (prose/app/maccopy.py; the real copy in the self-test)."""
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's clipboard")

WEBKIT_HTML = ('<head><meta charset="UTF-8"></head><p data-pm-slice="1 1 []" style="caret-color: rgb(0, 0, 0); color: rgb(0, 0, 0); '
               'font-size: medium;">Hello<span class="Apple-converted-space"> </span><strong>world</strong></p>')
PROSE_HTML = '<html><head><meta charset="utf-8"></head><body><!--StartFragment--><p data-pm-slice="1 1 []">Hello <strong>world</strong></p><!--EndFragment--></body></html>'


@pytest.fixture()
def board():
    import AppKit
    pb = AppKit.NSPasteboard.pasteboardWithName_("prose-test-copy")
    yield pb
    pb.releaseGlobally()


def webkit_copy(pb, text="Hello world"):
    """What WebKit writes for prose's copy: its cleaned HTML, the plain text, and prose's own copy."""
    import AppKit
    pb.clearContents()
    put = lambda t, b: pb.setData_forType_(AppKit.NSData.dataWithBytes_length_(b, len(b)), t)   # noqa: E731
    put("public.html", WEBKIT_HTML.encode())
    pb.setString_forType_(text, "public.utf8-plain-text")
    put("com.apple.WebKit.custom-pasteboard-data", b"\x01prose's own copy")


def here(fn):
    return fn()


def html_of(pb):
    return bytes(pb.dataForType_("public.html")).decode()


def test_the_html_for_other_apps_is_proses_and_nothing_else_changes(board):
    from prose.app import maccopy
    webkit_copy(board)
    count = int(board.changeCount())
    assert maccopy.fix_copy(PROSE_HTML, "Hello world", pasteboard=board, wait=0.3, run=here) is True
    assert html_of(board) == PROSE_HTML and "color" not in html_of(board)
    assert bytes(board.dataForType_("com.apple.WebKit.custom-pasteboard-data")) == b"\x01prose's own copy"
    assert board.stringForType_("public.utf8-plain-text") == "Hello world"
    assert int(board.changeCount()) == count, "the same copy, as far as other apps can tell"


def test_another_copy_on_the_clipboard_is_left_alone(board):
    from prose.app import maccopy
    webkit_copy(board, text="Something else")
    assert maccopy.fix_copy(PROSE_HTML, "Hello world", pasteboard=board, wait=0.2, run=here) is False
    assert html_of(board) == WEBKIT_HTML
    # (not prose's copy: no WebKit copy of its own on it)
    import AppKit
    board.clearContents()
    board.setData_forType_(AppKit.NSData.dataWithBytes_length_(b"<p>x</p>", 8), "public.html")
    board.setString_forType_("Hello world", "public.utf8-plain-text")
    assert maccopy.fix_copy(PROSE_HTML, "Hello world", pasteboard=board, wait=0.2, run=here) is False
    assert html_of(board) == "<p>x</p>"
