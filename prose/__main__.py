"""`python -m prose [document.pwf]` (an older document.prose too) (or `prose`, once installed: pyproject.toml) opens the app."""
import sys


def main() -> int:
    from . import launchclock
    launchclock.mark("main")   # (how long opening a document took, from here: launchclock.py)
    from .app.window import run_app
    return run_app(sys.argv[1] if len(sys.argv) > 1 else None)


if __name__ == "__main__":
    sys.exit(main())
