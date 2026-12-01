"""Make dist/prose.app: a small Mac app that starts prose from this folder, for the Dock or a
double-click. It runs the project's own code (bin/prose), so it never needs rebuilding after
changes. The name comes from prose/constants.py; the bundle and its icon are the
installer's (packaging/macos/make_app.py), which installs prose for anyone else."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging", "macos"))
from make_app import build  # noqa: E402

# (not registered with macOS as it's made: an installed prose.app, if there is one, stays the one
# that opens .pwf and .prose documents; macOS finds this one when it's first opened)
print(build(os.path.join(ROOT, "dist"), command=[os.path.join(ROOT, "bin", "prose")], do_register=False))
