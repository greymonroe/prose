"""A file lock that works on every system (the shared library's: _labapp/oslock.py)."""
from ._labapp.oslock import try_lock, unlock

__all__ = ["try_lock", "unlock"]
