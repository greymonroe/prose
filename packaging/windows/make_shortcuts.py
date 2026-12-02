"""Add prose to the Windows Start menu and desktop, starting it from this Python environment (the
installer's: install-windows.bat).

    python packaging/windows/make_shortcuts.py [--no-desktop | --update]

The shortcuts start pythonw.exe -P -m prose from this environment, with prose's icon. With --update
(an update installing), the desktop shortcut is made again only if there is one. It also registers
prose's documents for this Windows account (no administrator needed): double-clicking a .pwf (or an older .prose) opens
it in prose (in the prose already running, if there is one: prose/app/singleinstance.py), and Word
files list prose under Open with, never instead of Word.

The work is the shared library's (prose/_labapp/packaging.py, the same in mosaic); what prose is
comes from the Mac script (packaging/macos/make_app.py: SPEC).
"""
import argparse
import dataclasses
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "macos"))

from make_app import SPEC, packaging  # noqa: E402  (the same name, types and icon as the Mac app)
from prose.icon import draw_plain  # noqa: E402

# (Windows shows the icon's art on its own, as the artist made it: no Mac tile)
SPEC = dataclasses.replace(SPEC, draw_icon=draw_plain)

DOCUMENT_PROGID = f"{SPEC.name}.Document"
WORD_PROGID = f"{SPEC.name}.{SPEC.alt_key}"


def register_file_types(pythonw: str, icon: str, root: str = r"Software\Classes") -> None:
    """Double-clicking a .pwf or .prose opens it in prose; Word files have prose under Open with. In
    HKEY_CURRENT_USER, for this account."""
    packaging.register_file_types(SPEC, pythonw, icon, root)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-desktop", action="store_true")
    ap.add_argument("--update", action="store_true", help="keep the desktop shortcut only if there is one")
    args = ap.parse_args()
    for p in packaging.windows_shortcuts(SPEC, desktop=not args.no_desktop, update=args.update):
        print(p)
    print(f"{SPEC.name} opens {', '.join(SPEC.extensions)} documents")
    return 0


if __name__ == "__main__":
    sys.exit(main())
