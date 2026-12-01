"""The Mac's own writing help in prose's windows: macOS 27's underlines under words it would change
(Always-On Proofreading), spelling corrected as you type, its text replacements and smart quotes,
and inline predictions. Off, as prose has its own (AutoCorrect, smart quotes, Tab completion, the
grammar check), unless Settings ▸ "Use the Mac's own writing help" is on. The red spelling
underlines and right-click Writing Tools stay either way.

The work is the shared library's (_labapp/mac/writinghelp.py, the same in mosaic); the page's
predictions follow the same setting in the editor (editor/src/machelp.js)."""
from __future__ import annotations

from .._labapp.mac import on_main
from .._labapp.mac import writinghelp

PREF = "macWritingHelp"


def wanted(api) -> bool:
    return (api.prefs_get() or {}).get(PREF) is True


def start(api) -> None:
    """Before the first window: the choice WebKit starts with."""
    writinghelp.start(wanted(api))


def _webview(w):
    from webview.platforms.cocoa import BrowserView
    inst = BrowserView.instances.get(getattr(w, "uid", None))
    return getattr(inst, "webview", None)


def window_loaded(api, w) -> None:
    """A window's editor has loaded: its own Always-On Proofreading as chosen."""
    def go():
        webview = _webview(w)
        if webview is not None:
            writinghelp.prepare(webview, wanted(api))
    on_main(go)


def apply(api) -> None:
    """The switch in Settings changed: every window now, and the next start."""
    on = wanted(api)
    on_main(lambda: writinghelp.apply(on))


def state(w) -> dict:
    """What a window has now (the self-test's check)."""
    return on_main(lambda: writinghelp.state(_webview(w)) if _webview(w) is not None else {})
