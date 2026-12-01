"""Closing a window with unsaved changes asks first, naming its document: Save, Don't Save or
Cancel, as Word does. On a Mac the question is a sheet on the window, and quitting asks about each
unsaved document in turn; on Windows a message box, Yes saving; on Linux pywebview's own question
(Close without saving, or Cancel).

Save saves the document (asking where, for one never saved) and the window closes once it's saved;
if that's cancelled or fails it stays open. Don't Save closes it without saving. Cancel leaves it
open. The asking is the shared library's (_labapp/closing.py, `shared` here, the same in mosaic);
this says what is prose's: its name, and the editor's own save (App.saveToClose in app.js).
"""
from __future__ import annotations

import os

from .._labapp import closing as shared
from .._labapp.closing import answer, ask, close, on_closing, question   # noqa: F401
from ..constants import APP_NAME


def _doc_of(api, window) -> dict:
    """What the window has open, as its editor last said: {"name", "path", "autosave"}."""
    win = next((k for k, w in list(api._windows.items()) if w is window), None)
    state = api._win_state.get(win, {}) if win is not None else {}
    name = os.path.splitext(os.path.basename(state["path"]))[0] if state.get("path") else (state.get("title") or "")
    return {"name": name, "path": state.get("path"), "autosave": False}


# (keep_js: Don't Save keeps nothing more, as the editor keeps its recovery copy as it goes; a
# promise all the same, since pywebview answers only a promise: "true" alone went unanswered, and
# the window waited out the shared library's KEEP_WAIT, 5 seconds, before it closed)
shared.configure(name=APP_NAME, thing="document", save_js="window.PR.app.saveToClose()", keep_js="Promise.resolve(true)",
                 detail="If you don’t save, your changes will be lost.", doc_of=_doc_of)


def install_quit(api, on_quit=None) -> None:
    """On a Mac, quitting asks about each unsaved document in turn (before the windows start).
    `on_quit` runs once prose is really quitting: macOS ends prose there and then, so nothing
    after webview.start() runs (a downloaded update starts installing from it)."""
    from .._labapp.mac import close as macclose
    macclose.install(api, on_quit)
