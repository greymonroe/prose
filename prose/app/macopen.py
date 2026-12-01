"""Documents macOS hands prose to open: double-clicked in the Finder, chosen with Open With, or
dropped on its Dock icon (prose.app declares the .pwf type, and the older .prose: packaging/macos/make_app.py). macOS sends
them as an "open documents" Apple event, at launch and while the app runs. Taking that event is the
shared library's (_labapp/mac/finder.py, the same in mosaic): documents sent before any editor is
ready are kept (Api.launch_documents); later ones go to the editor in front, which opens them in
its window if that's blank, else in new windows (app.js openFromSystem).
"""
from __future__ import annotations

from .._labapp.mac.finder import _code, _state, install, opened, paths_of, send_open   # noqa: F401
