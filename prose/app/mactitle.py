"""The document's name in the window's title bar, on a Mac: double-click it to rename the file
(the editor's Rename dialog, App.rename in editor/src/app.js), or right-click it for Rename, Show
in Finder, Copy File Path and the folders it's in. The work is the shared library's
(_labapp/mac/title.py, the same in mosaic); this says what is prose's: which file a window has
open and how its editor runs a command."""
from __future__ import annotations

import json

from .._labapp.mac import on_main   # noqa: F401
from .._labapp.mac import title as _shared
from .._labapp.mac.title import act, build_menu, on_press, path_chain, run_in_editor, smoke   # noqa: F401
from ..constants import DOC_EXT

_state = _shared._state


def install(api) -> None:
    """Watch presses on the window's title (once; on the main thread)."""
    def path_of(uid: str) -> str | None:
        return api.path_of_uid(uid) if hasattr(api, "path_of_uid") else getattr(api, "current_path", None)
    _shared.install(api, path_of, lambda command: f"window.PR && window.PR.menu({json.dumps(command)})",
                    sample=("Papers", f"paper_3{DOC_EXT}"))
