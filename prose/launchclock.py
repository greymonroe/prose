"""When prose's process started, and when it got to its first window: the start of the line in
prose's log that says how long a document took to open (editor/src/openclock.js).

Times are epoch seconds (time.time()), which the editor's Date.now() shares. The process's own
start comes from the system (on a Mac, sysctl's kinfo_proc: the moment the Finder's launch made
the process, before Python itself started); elsewhere, the moment this module was first imported.
"""
from __future__ import annotations

import os
import sys
import time

_MARKS: dict[str, float] = {"imported": time.time()}
_TAKEN = False


def process_start() -> float | None:
    """The process's start (epoch seconds), from the system; None if it can't say."""
    if sys.platform != "darwin":
        return None
    try:
        import ctypes
        import ctypes.util
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        mib = (ctypes.c_int * 4)(1, 14, 1, os.getpid())   # CTL_KERN, KERN_PROC, KERN_PROC_PID, pid
        buf = ctypes.create_string_buffer(1024)
        size = ctypes.c_size_t(len(buf))
        if libc.sysctl(mib, 4, buf, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0 or size.value < 16:
            return None
        # (kinfo_proc begins with extern_proc, whose first field is p_starttime: a timeval)
        sec = ctypes.c_long.from_buffer(buf, 0).value
        usec = ctypes.c_int32.from_buffer(buf, 8).value
        start = sec + usec / 1e6
        return start if 0 < start <= time.time() + 1 else None
    except Exception:   # noqa: BLE001 (only a measure)
        return None


def mark(name: str) -> None:
    """A moment in starting up (the first of each name counts)."""
    _MARKS.setdefault(name, time.time())


def take() -> dict | None:
    """The launch's moments in epoch ms, for the first window's editor only (once): process (the
    process starting), main (prose's own code starting), window (its first window made)."""
    global _TAKEN
    if _TAKEN:
        return None
    _TAKEN = True
    start = process_start() or _MARKS.get("main") or _MARKS["imported"]
    out = {"process": start}
    for k in ("main", "window"):
        if k in _MARKS:
            out[k] = _MARKS[k]
    return {k: round(v * 1000) for k, v in out.items()}
