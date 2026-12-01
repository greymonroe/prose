"""Publishers' LaTeX files that prose may use but not hand out.

Some journals' LaTeX templates need files their publisher keeps the rights to (Wiley's class says
"All rights reserved"; Cell Press's reference style carries no licence). prose doesn't include
them. The first time a LaTeX export needs them, prose gets them for you from the publisher (where
the publisher's site allows it), or you download the publisher's package yourself and choose it;
either way they're kept in prose's settings folder, on this computer only, and used from then on.

A journal's journal file says what it needs, in its "latex" section under "fetch" (template.json
in the folder of a journal of your own):

    "fetch": {
      "store": "wiley",                    the folder they're kept in (journals sharing files share it)
      "publisher": "Wiley",
      "what": "Wiley's LaTeX template",    what the package is called, for the dialog
      "page": "https://…",                 the publisher's page about it, opened in the browser
      "url": "https://….zip",              the package itself; absent where the site refuses programs
      "size_mb": 7.5,
      "files": {"USG.cls": "<sha256>"},    files it can't do without, with the hash of the one prose was made with
      "optional": {"WileyNJD-Harvard.bst": {"sha256": …, "sets": "harvard", "note": "…"}},
                                           files it does better with; "sets": a template variable true when it's there
      "derived": {"molecular_plant.bst": {"from": "numbered.bst", "edits": "molecular_plant.edits.json"}}
                                           files made on this computer from a fetched one and prose's own changes
      "date": "2026-11-18",                when the publisher's current package ("files") was dated
      "earlier": [{"date": "2026-11-13", "files": {"USG.cls": "<sha256>"}}],
                                           the publisher's earlier packages prose also knows: a copy of one of
                                           those is as good as the current one
      "corrections": [{"file": "wileyNJD-Chicago.bst", "from": "<sha256>", "to": "<sha256>",
                       "edits": [[1801, 1801, ["…"]]], "why": "…"}]
                                           prose's own corrections to a publisher's file: a copy whose
                                           checksum is "from" gets the edits (prose's lines only, never
                                           the publisher's text: make_edits) and becomes "to"
    }

A file is taken by its name (in any folder of the package, whatever its case). One that differs
from every copy prose knows is still taken (publishers revise their packages), and said so; prose's
corrections aren't made to it.

prose's corrections are made to its own copy when the files are installed, and again to the copy a
LaTeX export takes along (copy_files), so files installed by an earlier prose get them too without
their kept copy being touched. Each journal's SOURCE.md says what each correction does and why.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile

from . import __version__
from ._labapp import journalfile as _journalfile
from ._labapp import kept as _shared
from .constants import SETTINGS_DIR

MAX_PACKAGE = 200 * 1024 * 1024   # bytes: no template package is near this
MAX_FILE = 5 * 1024 * 1024        # bytes: no class or style file is near this


class TemplateFilesNeeded(Exception):
    """A LaTeX export needs publisher's files that aren't on this computer yet."""


def store_root() -> str:
    """Where fetched files are kept: templates/ in the settings folder (PROSE_TEMPLATES: somewhere
    else, for the tests, which use the files this computer already has)."""
    return os.environ.get("PROSE_TEMPLATES") or os.path.join(os.environ.get("PROSE_HOME") or SETTINGS_DIR, "templates")


def _sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def known(fetch: dict) -> dict[str, list[str]]:
    """Every copy of the publisher's files prose knows, by name: {name: [sha256, ...]} (the current
    package's, the earlier packages', and those prose's corrections make)."""
    return _journalfile.fetch_checksums(fetch)


def correct(fetch: dict, name: str, data: bytes) -> tuple[bytes, str | None]:
    """A publisher's file with prose's own correction made ("corrections" in latex.fetch): (its bytes,
    a sentence to say, or None). A copy already corrected, or a file without a correction, is
    returned as it is, so this can be done again and again; so is a copy that isn't one a
    correction was made for (said so: prose's lines go only where they were written to go)."""
    fixes = [c for c in fetch.get("corrections") or [] if isinstance(c, dict) and c.get("file") == name]
    if not fixes:
        return data, None
    sha = hashlib.sha256(data).hexdigest()
    if any(sha == c.get("to") for c in fixes):
        return data, None
    for c in fixes:
        if sha == c.get("from"):
            lines = data.decode("utf-8", "surrogateescape").split("\n")
            new = "\n".join(_edits_apply(lines, c["edits"])).encode("utf-8", "surrogateescape")
            if hashlib.sha256(new).hexdigest() != c.get("to"):
                return data, f"prose's correction to {name} didn't come out as it should, so {name} is used as it is."
            return new, f"prose corrected {name}: {c.get('why', '')}".rstrip(": ")
    return data, (f"{name} isn't a copy prose's correction was made for, so it's used as it is, without it "
                  f"({fixes[0].get('why', '')})").replace(" ()", "")


def spec_of(key: str) -> dict:
    """What a journal's LaTeX template needs, as template.json had it ({} if it has none)."""
    from .journals import template_spec
    got = template_spec(key)
    return got if isinstance(got, dict) else {}


def _folder(fetch: dict) -> str:
    name = str(fetch.get("store") or "")
    if not _shared.safe_name(name):
        raise ValueError(f"not a template store: {name!r}")
    return os.path.join(store_root(), name)


def path_of(key: str, name: str) -> str | None:
    """Where one of a journal's fetched files is on this computer, or None if it isn't here."""
    fetch = spec_of(key).get("fetch")
    if not fetch or not _shared.safe_name(name):
        return None
    p = os.path.join(_folder(fetch), name)
    return p if os.path.isfile(p) else None


def status(key: str) -> dict:
    """What a journal's LaTeX template needs from its publisher and whether it's here:
    {"needs": bool, "missing": [names], "optional_missing": [{"name", "note"}], "publisher", "what",
     "page", "can_download": bool, "size_mb", "notes": [what was said when they were installed]}."""
    fetch = spec_of(key).get("fetch")
    if not fetch:
        return {"needs": False, "missing": [], "optional_missing": [], "notes": []}
    folder = _folder(fetch)
    have = lambda n: os.path.isfile(os.path.join(folder, n))   # noqa: E731
    missing = [n for n in fetch.get("files", {}) if not have(n)]
    missing += [n for n, d in (fetch.get("derived") or {}).items() if not have(n) and d.get("from") not in missing]
    return {
        "needs": True, "missing": missing,
        "optional_missing": [{"name": n, "note": o.get("note", "")} for n, o in (fetch.get("optional") or {}).items() if not have(n)],
        "publisher": fetch.get("publisher", ""), "what": fetch.get("what", ""), "page": fetch.get("page", ""),
        "can_download": bool(fetch.get("url")), "size_mb": fetch.get("size_mb"),
        "notes": _shared.read_json(os.path.join(folder, "installed.json"), {}).get("notes", []),
    }


def variables(key: str) -> dict:
    """Template variables the optional files set: {"harvard": True} when that file is here."""
    fetch = spec_of(key).get("fetch") or {}
    return {o["sets"]: path_of(key, n) is not None for n, o in (fetch.get("optional") or {}).items() if o.get("sets")}


def files_for(key: str) -> list[tuple[str, str]]:
    """The fetched files a LaTeX package of this journal takes along: [(name, path)]. Raises
    TemplateFilesNeeded when one it can't do without isn't here."""
    fetch = spec_of(key).get("fetch")
    if not fetch:
        return []
    st = status(key)
    if st["missing"]:
        raise TemplateFilesNeeded(f"{st['publisher']}'s LaTeX files aren't on this computer yet: {', '.join(st['missing'])}. "
                                  "Export LaTeX for Journal gets them.")
    names = [*fetch.get("files", {}), *(fetch.get("derived") or {}), *(fetch.get("optional") or {})]
    for o in (fetch.get("optional") or {}).values():   # (what stands in for an optional file that isn't here)
        names += o.get("with_fallback", [])
    out = []
    for n in dict.fromkeys(names):
        p = path_of(key, n)
        if p:
            out.append((n, p))
    return out


def copy_files(key: str, dest: str) -> list[str]:
    """Put the fetched files a LaTeX package of this journal takes along (files_for) into dest, each
    with prose's corrections made (correct()); the copies kept on this computer aren't changed.
    The names put there. Raises TemplateFilesNeeded as files_for does."""
    fetch = spec_of(key).get("fetch") or {}
    names = []
    for name, src in files_for(key):
        with open(src, "rb") as fh:
            data, _ = correct(fetch, name, fh.read())
        with open(os.path.join(dest, name), "wb") as out:
            out.write(data)
        names.append(name)
    return names


# Installing ----------------------------------------------------------------------------------------

def _edits_apply(base: list[str], edits: list) -> list[str]:
    """prose's own changes to a publisher's file: [[from line, to line, [the lines put there]], …],
    in the base's line numbers, applied from the end so earlier numbers stay right."""
    out = list(base)
    for start, end, new in sorted(edits, key=lambda e: e[0], reverse=True):
        out[start:end] = new
    return out


def _derive(key: str, folder: str, fetch: dict, notes: list) -> None:
    from . import pandoc_io
    for name, d in (fetch.get("derived") or {}).items():
        base = os.path.join(folder, d["from"])
        if not os.path.isfile(base):
            continue
        spec = _shared.read_json(pandoc_io.template(key, d["edits"]), None)
        if not spec:
            continue
        with open(base, encoding="utf-8", errors="surrogateescape") as fh:
            lines = fh.read().split("\n")
        if _sha(base) != spec.get("base_sha256"):
            notes.append(f"{d['from']} differs from the copy prose's changes for {name} were made on, so {name} wasn't made; "
                         f"{d['from']} is used as it is.")
            continue
        tmp = os.path.join(folder, name + ".tmp")
        with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as fh:
            fh.write("\n".join(_edits_apply(lines, spec["edits"])))
        os.replace(tmp, os.path.join(folder, name))


def install_from(key: str, source: str) -> dict:
    """Take a journal's files from the publisher's package the person has: a .zip, a folder, or one
    of the files itself. Returns status(key), with "installed": [names] and "notes"."""
    fetch = spec_of(key).get("fetch")
    if not fetch:
        raise ValueError("this journal's template needs nothing from its publisher")
    wanted = {n.lower(): (n, h) for n, h in fetch.get("files", {}).items()}
    for n, o in (fetch.get("optional") or {}).items():
        wanted[n.lower()] = (n, o.get("sha256"))
        for f in o.get("with_fallback", []):
            wanted.setdefault(f.lower(), (f, None))
    folder = _folder(fetch)
    os.makedirs(folder, exist_ok=True)
    installed, notes = [], []
    copies = known(fetch)

    def take(name: str, hash_: str | None, read) -> None:
        dest = os.path.join(folder, name)
        tmp = dest + ".tmp"
        data = read()
        if (hash_ or copies.get(name)) and hashlib.sha256(data).hexdigest() not in copies.get(name, [hash_]):
            notes.append(f"{name} differs from the copies prose was made with (the publisher may have revised it); it's used as it is.")
        data, said = correct(fetch, name, data)
        if said:
            notes.append(said)
        with open(tmp, "wb") as out:
            out.write(data)
        os.replace(tmp, dest)
        installed.append(name)

    if os.path.isdir(source):
        for where, _, names in os.walk(source):
            for n in names:
                if n.lower() in wanted and n.lower() not in {i.lower() for i in installed}:
                    p = os.path.join(where, n)
                    if os.path.getsize(p) <= MAX_FILE:
                        take(*wanted[n.lower()], lambda p=p: open(p, "rb").read())
    elif zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as z:
            for m in z.infolist():
                base = os.path.basename(m.filename).lower()
                if not m.is_dir() and base in wanted and base not in {i.lower() for i in installed} and m.file_size <= MAX_FILE:
                    take(*wanted[base], lambda m=m: z.read(m))
    elif os.path.isfile(source) and os.path.basename(source).lower() in wanted and os.path.getsize(source) <= MAX_FILE:
        take(*wanted[os.path.basename(source).lower()], lambda: open(source, "rb").read())
    if not installed:
        raise ValueError(f"None of the files prose needs ({', '.join(n for n, _ in wanted.values())}) are in "
                         f"“{os.path.basename(source)}”. Choose {fetch.get('what') or 'the package'} as downloaded from {fetch.get('publisher', 'the publisher')}.")
    _derive(key, folder, fetch, notes)
    _shared.write_json(os.path.join(folder, "installed.json"), {"notes": notes, "from": os.path.basename(source)})
    return {**status(key), "installed": installed, "notes": notes}


def download(key: str) -> dict:
    """Get the publisher's package from the publisher and take the files from it (install_from)."""
    fetch = spec_of(key).get("fetch") or {}
    url = fetch.get("url")
    if not url or not url.startswith("https://"):
        raise ValueError(f"{fetch.get('publisher', 'The publisher')}'s site doesn't let programs download this; download it "
                         "in your browser and choose the file.")
    req = urllib.request.Request(url, headers={"User-Agent": f"prose/{__version__}"})
    with tempfile.TemporaryDirectory(prefix="prose-template-") as tmp:
        dest = os.path.join(tmp, "package.zip")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:   # noqa: S310 (https only, above)
                if not resp.geturl().startswith("https://"):
                    raise ValueError("the publisher's site sent prose somewhere that isn't a secure address")
                total = 0
                while True:
                    chunk = resp.read(1 << 16)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_PACKAGE:
                        raise ValueError("the package is far larger than expected")
                    out.write(chunk)
        except OSError as exc:
            raise ValueError(f"Couldn't download it from {fetch.get('publisher', 'the publisher')} ({exc}). Download it in your "
                             "browser and choose the file.") from None
        return install_from(key, dest)


def forget(store: str) -> None:
    """Remove a store's files from this computer (tests; Settings could offer it)."""
    if _shared.safe_name(store):
        shutil.rmtree(os.path.join(store_root(), store), ignore_errors=True)


def make_edits(base_path: str, derived_path: str) -> dict:
    """For prose's own tools: the changes that turn a publisher's file into prose's version of it,
    holding only prose's lines and where they go (never the publisher's text)."""
    import difflib
    with open(base_path, encoding="utf-8", errors="surrogateescape") as fh:
        a = fh.read().split("\n")
    with open(derived_path, encoding="utf-8", errors="surrogateescape") as fh:
        b = fh.read().split("\n")
    edits = [[i1, i2, b[j1:j2]] for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != "equal"]
    assert _edits_apply(a, edits) == b
    return {"base_sha256": _sha(base_path), "result_sha256": _sha(derived_path), "edits": edits}
