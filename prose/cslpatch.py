"""prose's own corrections to the reference styles (CSL) fetched from the CSL repository
(each journal file's references.overrides): how many authors a journal's reference list shows before "et al.",
as its typeset articles print it. tools/fetch_csl.py applies them after each download, so a new
download keeps them; tests check the files prose ships have them."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
def overrides() -> dict:
    """{journal key: {"citation"/"bibliography": attributes, "evidence"}} from the built-in journal files."""
    from .journals import FILES
    return {k: json.loads(json.dumps(j["references"]["overrides"])) for k, j in FILES.items()
            if (j.get("references") or {}).get("overrides")}


def apply(text: str, spec: dict) -> str:
    """The style with spec's attributes set on its <citation> and <bibliography> elements (added where
    missing); a style that has them already is returned unchanged."""
    for element in ("citation", "bibliography"):
        attrs = spec.get(element) or {}
        if not attrs:
            continue
        m = re.search(rf"<{element}\b([^>]*)>", text)
        if not m:
            raise ValueError(f"the style has no <{element}>")
        tag = m.group(0)
        for name, value in attrs.items():
            if re.search(rf'\s{name}="[^"]*"', tag):
                tag = re.sub(rf'(\s{name}=")[^"]*(")', rf"\g<1>{value}\g<2>", tag)
            else:
                tag = tag[:-1].rstrip() + f' {name}="{value}">'
        text = text[:m.start()] + tag + text[m.end():]
    return text


def apply_all(folder: str) -> list[str]:
    """Each override applied to its journal's file in folder; the keys changed."""
    changed = []
    for key, spec in overrides().items():
        path = os.path.join(folder, f"{key}.csl")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        new = apply(text, spec)
        if new != text:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
            changed.append(key)
    return changed
