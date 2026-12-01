"""Earlier versions of each document, kept on this computer (File ▸ Browse Versions).

Every save keeps one, in SETTINGS_DIR/versions/<document id>/:

    <version>.json.gz   what was saved: the text (pandoc JSON), comments, references, settings
    assets/             each figure once, by content (sha256), shared by the versions using it
    index.json          each version's time, word count, and the file's name and path then

The document id is in the file's settings.json, so a renamed or moved file keeps its history;
Save As starts a new one, and so does a copy of the file (a Finder duplicate) the first time it's
saved. Older versions are thinned out: every save from the last hour, then the last of each hour for
a day, of each day for a month, of each week for a year, and of each month after that; named
versions are kept until they're deleted (Browse Versions ▸ Delete). Figures that no version uses
any more are removed.
"""
from __future__ import annotations

import datetime as _dt
import gzip
import json
import os
import shutil
import threading
import time

from ._labapp import kept as _shared
from .constants import SETTINGS_DIR
from .recovery import link_assets

HOUR, DAY = 3600, 86400
_guard = threading.Lock()


def folder(doc_id: str) -> str:
    if not _shared.safe_name(doc_id or ""):
        raise ValueError(f"not a document id: {doc_id!r}")
    return os.path.join(SETTINGS_DIR, "versions", doc_id)


def _index(d: str) -> list[dict]:
    got = _shared.read_json(os.path.join(d, "index.json"), [])
    return got if isinstance(got, list) else []


def _write_index(d: str, items: list[dict]) -> None:
    _shared.write_json(os.path.join(d, "index.json"), items, indent=1)


def keep(doc_id: str, payload: dict, path: str, name: str, assets_dir: str, now: float | None = None,
         label: str | None = None) -> dict:
    """Keep the version just saved (label: a name for it, "Sent to co-authors", kept for good); then
    thin out the older ones. Returns its entry."""
    now = time.time() if now is None else now
    d = folder(doc_id)
    with _guard:
        os.makedirs(d, exist_ok=True)
        vid = _dt.datetime.fromtimestamp(now).strftime("%Y%m%d-%H%M%S-") + f"{int(now * 1000) % 1000:03d}"
        data = {k: payload.get(k) for k in ("pandoc", "review", "references", "settings", "assets")}
        tmp = os.path.join(d, vid + ".json.gz.tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(tmp, os.path.join(d, vid + ".json.gz"))
        link_assets(assets_dir, data.get("assets") or [], os.path.join(d, "assets"))
        entry = {"id": vid, "t": now, "words": payload.get("words"), "name": name, "path": path,
                 "size": os.path.getsize(os.path.join(d, vid + ".json.gz")), "assets": data.get("assets") or []}
        if label:
            entry["label"] = label
        items = [e for e in _index(d) if e["id"] != vid] + [entry]
        _write_index(d, _thin(d, items, now))
        return entry


def kept(items: list[dict], now: float) -> list[dict]:
    """Which versions to keep (newest first): every one from the last hour, then the newest of
    each hour for a day, of each day for a month, of each week for a year, of each month after;
    a named one whatever its age (the shared library's schedule: _labapp/kept.py)."""
    return _shared.thin(items, now)


def _thin(d: str, items: list[dict], now: float) -> list[dict]:
    """Remove the versions not kept, and the figures no kept version uses."""
    keep_items = kept(items, now)
    keep_ids = {e["id"] for e in keep_items}
    for e in items:
        if e["id"] not in keep_ids:
            try:
                os.remove(os.path.join(d, e["id"] + ".json.gz"))
            except OSError:
                pass
    _sweep_assets(d, keep_items)
    return sorted(keep_items, key=lambda e: e["t"])


def _sweep_assets(d: str, items: list[dict]) -> None:
    """The figures none of these versions uses removed."""
    used = {a for e in items for a in e.get("assets") or []}
    _shared.sweep(os.path.join(d, "assets"), used)


def last_path(doc_id: str) -> str | None:
    """The file the document was last saved as (its newest version's)."""
    items = _index(folder(doc_id))
    return max(items, key=lambda e: e["t"]).get("path") if items else None


def delete(doc_id: str, vids: list[str]) -> int:
    """Versions removed (Browse Versions ▸ Delete), named or not; never the one last saved, which is
    the file as it is. The figures no version uses any more go too. How many went."""
    d = folder(doc_id)
    with _guard:
        items = sorted(_index(d), key=lambda e: e["t"])
        if not items:
            return 0
        gone = set(vids) - {items[-1]["id"]}
        left = [e for e in items if e["id"] not in gone]
        for e in items:
            if e["id"] in gone:
                try:
                    os.remove(os.path.join(d, e["id"] + ".json.gz"))
                except OSError:
                    pass
        _sweep_assets(d, left)
        _write_index(d, left)
        return len(items) - len(left)


def listing(doc_id: str) -> dict:
    """A document's versions, newest first, and the space they take: {"versions", "bytes"}."""
    d = folder(doc_id)
    items = sorted(_index(d), key=lambda e: e["t"], reverse=True)
    total = _shared.tree_bytes(d)
    return {"versions": [{k: e.get(k) for k in ("id", "t", "words", "name", "path", "label")} for e in items], "bytes": total}


def name_version(doc_id: str, vid: str, label: str | None) -> bool:
    """Give a kept version a name (kept for good), or take its name away (None)."""
    d = folder(doc_id)
    with _guard:
        items = _index(d)
        for e in items:
            if e["id"] == vid:
                if label:
                    e["label"] = label
                else:
                    e.pop("label", None)
                _write_index(d, items)
                return True
    return False


def load(doc_id: str, vid: str, assets_dir: str) -> dict:
    """One version's parts, its figures copied into assets_dir:
    {"pandoc", "review", "references", "settings", "assets"}."""
    d = folder(doc_id)
    if not _shared.safe_name(vid or ""):
        raise ValueError(f"not a version: {vid!r}")
    with gzip.open(os.path.join(d, vid + ".json.gz"), "rt", encoding="utf-8") as fh:
        data = json.load(fh)
    link_assets(os.path.join(d, "assets"), data.get("assets") or [], assets_dir)
    return data


def forget(doc_id: str) -> None:
    """Remove a document's versions (tests)."""
    shutil.rmtree(folder(doc_id), ignore_errors=True)
