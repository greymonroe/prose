"""`python -m prose [document.pwf]` (an older document.prose too) (or `prose`, once installed: pyproject.toml) opens the app.

`prose update [--install | --go-back] [--test]` looks for a newer version (updates.py) and says
what there is; --install downloads it and starts its installer, --go-back installs the version
before this one, --test takes test versions too.
"""
import argparse
import os
import sys


def update(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="prose update", description="Look for a newer version of prose (and install it).")
    p.add_argument("--install", action="store_true", help="download the update and install it")
    p.add_argument("--go-back", action="store_true", help="install the version before this one")
    p.add_argument("--test", action="store_true", help="take test versions too")
    from .updates import cli
    return cli(p.parse_args(argv))


def main() -> int:
    # (a document that happens to be called "update" still opens)
    if len(sys.argv) > 1 and sys.argv[1] == "update" and not os.path.exists(sys.argv[1]):
        return update(sys.argv[2:])
    from . import launchclock
    launchclock.mark("main")   # (how long opening a document took, from here: launchclock.py)
    from .app.window import run_app
    return run_app(sys.argv[1] if len(sys.argv) > 1 else None)


if __name__ == "__main__":
    sys.exit(main())
