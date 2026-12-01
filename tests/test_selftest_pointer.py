"""The self-test's real clicks leave WebKit's pointer off the page (Api._selftest_pointer_away): the
testing calls it uses are there in this Mac's WebKit."""
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.skipif(sys.platform != "darwin", reason="WebKit on a Mac")
def test_the_pointer_is_taken_off_the_page():
    AppKit = pytest.importorskip("AppKit")
    WebKit = pytest.importorskip("WebKit")
    from prose.app.api import Api
    AppKit.NSApplication.sharedApplication()
    win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(((0, 0), (300, 200)), 0, AppKit.NSBackingStoreBuffered, False)
    wv = WebKit.WKWebView.alloc().initWithFrame_configuration_(((0, 0), (300, 200)), WebKit.WKWebViewConfiguration.alloc().init())
    win.setContentView_(wv)
    assert wv.respondsToSelector_("_simulateMouseMove:") and wv.respondsToSelector_("_simulateMouseExit:")
    Api._selftest_pointer_away(wv, SimpleNamespace(window=win))   # (no error)
