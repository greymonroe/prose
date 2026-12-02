"""Build a double-clickable prose.app that starts prose from this Python environment (the installer's:
install-mac.command). Laid out as mosaic's (mosaic/packaging/macos/make_app.py).

    python packaging/macos/make_app.py [--dest ~/Applications] [--no-register]

The app's program is labapp's launcher (prose/_labapp/mac/launcher.c), which runs the environment's
Python inside itself, and the app is signed (ad hoc), so macOS takes the app's name, icon and version
from this bundle and names prose in its privacy prompts ("prose would like to access files in your
Desktop folder", not a Python's name). The app declares the .pwf type as its own, and the older .prose
(documents saved before 16 Nov 2026), so double-clicking a prose document of either opens it in prose
(both with the document icon macOS draws from the app's), and takes Word files as an alternative (Open With). The app is
registered with macOS as it's made, so that works straight away (not with --no-register: a test copy).

(tools/make_app.py makes the app for working on prose itself: it runs this folder's bin/prose.)

Making the bundle is the shared library's (prose/_labapp/packaging.py, the same in mosaic); what
prose is (SPEC: its name, document type and icon) is here, and the Windows and Linux scripts read
it from here.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from prose import __version__  # noqa: E402
from prose._labapp import packaging  # noqa: E402
from prose.constants import APP_NAME, BUNDLE_ID, DOC_EXTS, DOC_KIND  # noqa: E402

# The Mac's type for each of constants.DOC_EXTS, in its order: .pwf (new documents'), then .prose
DOCUMENT_TYPE = f"{BUNDLE_ID}.pwf"
LEGACY_DOCUMENT_TYPES = [f"{BUNDLE_ID}.document"]   # .prose, before 16 Nov 2026
assert len(LEGACY_DOCUMENT_TYPES) == len(DOC_EXTS) - 1, "a Mac type for each older extension"
DOCUMENT_TYPES = list(zip([DOCUMENT_TYPE, *LEGACY_DOCUMENT_TYPES], [ext.lstrip(".") for ext in DOC_EXTS]))


from prose.icon import draw_icon  # noqa: E402 (the art on its tile, light; prose/icon.py has the dark one and the plain art too)


SPEC = packaging.AppSpec(
    name=APP_NAME, module="prose", version=__version__, bundle_id=BUNDLE_ID,
    description="A word processor for papers and theses", tagline="papers and theses",
    doc_kind=DOC_KIND, doc_types=DOCUMENT_TYPES, draw_icon=draw_icon,
    alt_name="Word document", alt_key="WordFile", alt_mac_types=["org.openxmlformats.wordprocessingml.document"],
    alt_extensions=[".docx"], alt_mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    categories="Office;WordProcessor;Science;", shortcut_args="-P -m prose",
    icon_assets=os.path.join(HERE, "Assets.car"))   # (the icon, light or dark with the system on macOS 26 and later)


def document_types() -> dict:
    """What the app opens: its own documents (it owns the .pwf and .prose types, declared here), and Word
    files as an alternative to Word (they're imported)."""
    return packaging.document_types(SPEC)


def build(dest: str, command: list[str] | None = None, do_register: bool = True) -> str:
    """The app in dest: it runs `python -m prose` with this environment's Python (inside the app's own
    program), or the command given (tools/make_app.py: this folder's bin/prose). Returns its path."""
    return packaging.mac_app(SPEC, dest, command, do_register)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=os.path.join(os.path.expanduser("~"), "Applications"))
    ap.add_argument("--no-register", action="store_true", help="don't register it with macOS (a test copy)")
    args = ap.parse_args()
    os.makedirs(args.dest, exist_ok=True)
    print(build(args.dest, do_register=not args.no_register))
    return 0


if __name__ == "__main__":
    sys.exit(main())
