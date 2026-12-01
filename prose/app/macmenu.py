"""The menu bar on a Mac: prose, File, Edit, View, Insert, Format, Review, Window and Help, each
command with its keyboard shortcut, as Mac apps have them (prose's own menu has Check for
Updates… after About). The menu bar itself is the shared
library's (_labapp/mac/menu.py, the same in mosaic: building it from the editor's list, ticks,
Open Recent, the app's name); this says what is prose's: its name, its editor's object
(window.PR), and keeping the clipboard as Word or a browser left it before a paste (macpaste.py).

macOS names an app from its bundle: a packaged prose.app would run Python from inside itself.
Started some other way, name_app() tells macOS the name.
"""
from __future__ import annotations

from .. import __version__
from .._labapp.mac import menu as _shared
from .._labapp.mac.menu import (FIELD_ACTIONS, _fill, _item, _state, _submenu, _target, act, build, front_uid,   # noqa: F401
                                front_view, key_equivalent, name_app, note_front, set_checks, set_recent)
from ..constants import APP_NAME


def _before_edit(action: str) -> None:
    if action == "paste":   # (the clipboard as Word or a browser left it, kept for the editor: macpaste.py)
        from . import macpaste
        macpaste.capture()


# (prose ▸ Check for Updates…, after About: editor/src/updates.js)
_shared.configure(name=APP_NAME, version=__version__, js="PR", before_edit=_before_edit,
                  app_items=[("Check for Updates…", "checkForUpdates")])
