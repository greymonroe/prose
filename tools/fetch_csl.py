"""Download each journal's reference style (CSL) from the Citation Style Language styles
repository into prose/templates/csl/: each built-in journal file's references.csl (the style's name
in the repository) as its references.file. A journal whose style is a "dependent" style (an alias)
gets its parent's file, which is the one pandoc can use. prose's own corrections (each journal
file's references.overrides, prose/cslpatch.py) are applied after the download.

Usage: python tools/fetch_csl.py
"""
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/citation-style-language/styles/master/"
sys.path.insert(0, ROOT)
from prose.journals import FILES  # noqa: E402

STYLES = {   # file stem -> the style's name in the repository (from the journal files)
    os.path.splitext(j["references"]["file"])[0]: j["references"]["csl"] for j in FILES.values()
    if (j.get("references") or {}).get("csl") and j["references"].get("file")
}
STYLES["apa"] = "apa"   # (author–year while writing, for a journal that numbers its citations)


def get(path):
    try:
        with urllib.request.urlopen(RAW + path, timeout=30) as resp:
            return resp.read().decode("utf-8")
    except Exception:   # noqa: BLE001 (not at that path)
        return None


out_dir = os.path.join(ROOT, "prose", "templates", "csl")
os.makedirs(out_dir, exist_ok=True)
for key, name in STYLES.items():
    text, used = get(f"{name}.csl"), name
    if text is None:
        dep = get(f"dependent/{name}.csl")
        parent = re.search(r'href="https?://www\.zotero\.org/styles/([^"]+)"\s+rel="independent-parent"', dep or "") or \
            re.search(r'rel="independent-parent"\s+href="https?://www\.zotero\.org/styles/([^"]+)"', dep or "")
        if parent:
            used = f"{name} → {parent.group(1)}"
            text = get(f"{parent.group(1)}.csl")
    if text is None:
        print(f"{key:24s} NOT FOUND ({name})")
        continue
    with open(os.path.join(out_dir, f"{key}.csl"), "w", encoding="utf-8") as fh:
        fh.write(text)
    title = re.search(r"<title>([^<]+)</title>", text)
    print(f"{key:24s} {used:60s} {title.group(1) if title else ''}")

# prose's own corrections on top (the journal files' references.overrides: the journals' "et al." as they print it)
from prose import cslpatch  # noqa: E402
for key in cslpatch.apply_all(out_dir):
    print(f"{key:24s} prose's corrections applied (references.overrides)")
