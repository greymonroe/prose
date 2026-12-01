"""Tables and numbers linked to the files R writes (Insert ▸ Table from File, Value from File): read
from CSV, TSV, Excel or JSON, and read again when the file changes, as figures are.

A values file holds named numbers, one per row: NAME,VALUE (a header row is optional), as R's
data.table writes it:

    values.table <- data.table(NAME = c("n_trees", "p_chr1"), VALUE = c(48, signif(3.2e-5, 2)))
    fwrite(values.table, "./Results/values.csv")

or a JSON object ({"n_trees": 48, "p_chr1": 3.2e-05}, jsonlite's write_json with auto_unbox = TRUE).
Numbers stay as the file writes them; R decides the rounding.
"""
from __future__ import annotations

import csv
import io
import json
import os

from . import xlsx

TABLE_TYPES = (".csv", ".tsv", ".txt", ".tab", ".xlsx")
VALUE_TYPES = (".csv", ".tsv", ".txt", ".tab", ".xlsx", ".json")


def relative(path: str, doc_path: str | None) -> str | None:
    """The file's path from the document's folder, with forward slashes (so a project folder shared
    between a Mac and Windows still finds it), or None (no document path, or another drive)."""
    if not doc_path:
        return None
    try:
        rel = os.path.relpath(path, os.path.dirname(os.path.abspath(doc_path)))
    except ValueError:
        return None
    return rel.replace(os.sep, "/")


def resolve(link: dict, doc_dir: str | None = None) -> str | None:
    """Where a linked file is: its path, else its path from the document's folder (the project
    folder moved, or opened on another computer), else None."""
    path = link.get("path")
    if path and os.path.exists(path):
        return path
    rel = link.get("rel")
    if rel and doc_dir:
        cand = os.path.normpath(os.path.join(doc_dir, *rel.split("/")))
        if os.path.exists(cand):
            return cand
    return None


def stamp(path: str) -> str | None:
    """When and how big a file is, as a token that changes when R writes it again (None: gone)."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return f"{st.st_mtime_ns}:{st.st_size}"


def _text_rows(path: str) -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        text = fh.read()
    ext = os.path.splitext(path)[1].lower()
    if ext in (".tsv", ".tab"):
        dialect = "excel-tab"
    else:
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",\t;")
        except csv.Error:
            dialect = "excel"
    return [row for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]


def read_table(path: str, sheet: str | int | None = None, max_rows: int = 5000) -> dict:
    """A table's rows (text, each row as wide as the widest), its sheets (Excel) and its stamp."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in TABLE_TYPES:
        raise ValueError(f"prose links tables from CSV, TSV and Excel files, not “{os.path.basename(path)}”.")
    sheets = xlsx.sheets(path) if ext == ".xlsx" else []
    rows = xlsx.read(path, sheet if sheet is not None else 0) if ext == ".xlsx" else _text_rows(path)
    rows = [[(c or "").strip() for c in r] for r in rows][:max_rows]
    width = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (width - len(r)) for r in rows]
    # (empty columns at the right, as spreadsheets leave them, go)
    while width and all(not r[width - 1] for r in rows):
        width -= 1
        rows = [r[:width] for r in rows]
    return {"rows": rows, "sheets": sheets, "stamp": stamp(path), "name": os.path.basename(path)}


def read_values(path: str) -> dict:
    """A values file's numbers by name: {"values": {name: text}, "stamp"}."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in VALUE_TYPES:
        raise ValueError(f"prose reads values from CSV, TSV, Excel and JSON files, not “{os.path.basename(path)}”.")
    values: dict[str, str] = {}
    if ext == ".json":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("A values file in JSON is an object of names and numbers: {\"n_trees\": 48}.")
        for k, v in data.items():
            if isinstance(v, list) and len(v) == 1:   # (jsonlite without auto_unbox: [48])
                v = v[0]
            values[str(k)] = _text(v)
    else:
        rows = read_table(path)["rows"]
        if rows and rows[0] and rows[0][0].strip().lower() in ("name", "names", "key", "variable", "id") and len(rows[0]) >= 2:
            rows = rows[1:]
        for r in rows:
            if len(r) >= 2 and r[0].strip():
                values[r[0].strip()] = r[1].strip()
    return {"values": values, "stamp": stamp(path), "name": os.path.basename(path)}


def _text(v) -> str:
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return f"{v:.10g}"
    return "" if v is None else str(v)


def check(links: list[dict], doc_dir: str | None = None) -> list[dict]:
    """Linked files that changed since they were last read ([{path, rel, stamp, kind ("table",
    "values" or "paper"), sheet}]): each read again, with its new contents and stamp (a paper: just
    its stamp), and its new path (moved) when it was found from the document's folder; one that's
    gone, said so."""
    out = []
    for link in links:
        path = resolve(link, doc_dir)
        now = stamp(path) if path else None
        if now is None:
            out.append({**link, "missing": True})
            continue
        if path != link.get("path"):
            link = {**link, "old_path": link.get("path"), "path": path, "moved": True}
        elif now == link.get("stamp"):
            continue
        if link.get("kind") == "paper":   # (a dissertation's chapter: the editor reads the paper itself)
            out.append({**link, "stamp": now})
            continue
        try:
            got = read_table(path, link.get("sheet")) if link.get("kind") == "table" else read_values(path)
        except (OSError, ValueError, KeyError) as exc:
            out.append({**link, "error": str(exc)})
            continue
        out.append({**link, **got})
    return out
