"""Put prose in a Linux desktop's applications menu, for the account (install-linux.sh): a .desktop
entry that starts `python -P -m prose` from the environment this runs in, with prose's icon, and the
prose file type (.pwf, and the older .prose) so documents open in it when double-clicked (in the prose already running, if
there is one: prose/app/singleinstance.py). Word files get prose under Open with.

    python packaging/linux/make_desktop.py [--data ~/.local/share] [--no-register]

The work is the shared library's (prose/_labapp/packaging.py, the same in mosaic); what prose is
comes from the Mac script (packaging/macos/make_app.py: SPEC).
"""
from __future__ import annotations

import argparse
import dataclasses
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "macos"))
from make_app import SPEC, packaging  # noqa: E402  (the same name, types and icon as the Mac app)
from prose.icon import draw_plain  # noqa: E402

# (Linux shows the icon's art on its own, as the artist made it: no Mac tile)
SPEC = dataclasses.replace(SPEC, draw_icon=draw_plain)

MIME = SPEC.mime


def mime_xml() -> str:
    return packaging.mime_xml(SPEC)


def desktop_entry(python: str) -> str:
    """The applications-menu entry: %f is the document double-clicked, if any."""
    return packaging.desktop_entry(SPEC, python)


def install(data: str, python: str = sys.executable, register: bool = True) -> str:
    """The entry, the file type and the icon under data (~/.local/share); the entry's path."""
    return packaging.linux_desktop(SPEC, data, python, register)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share"))
    ap.add_argument("--no-register", action="store_true")
    args = ap.parse_args()
    print(install(args.data, register=not args.no_register))
