"""The Mac's own thesaurus (Oxford American Writer's Thesaurus, else the Oxford Thesaurus of
English), through DictionaryServices, as Dictionary.app reads it: offline, nothing sent anywhere.
An entry's senses: part of speech, an example, synonym groups (the core ones marked, with their
register: informal, literary...) and antonyms."""
from __future__ import annotations

import re
import sys
import threading
import xml.etree.ElementTree as ET

THESAURI = ("Oxford American Writer’s Thesaurus", "Oxford American Writer's Thesaurus", "Oxford Thesaurus of English")
_state: dict = {}
_lock = threading.Lock()


def _functions() -> dict | None:
    if sys.platform != "darwin":
        return None
    if "fns" not in _state:
        import objc
        from Foundation import NSBundle
        fns: dict = {}
        objc.loadBundleFunctions(NSBundle.bundleWithIdentifier_("com.apple.CoreServices"), fns, [
            ("DCSCopyAvailableDictionaries", b"@"), ("DCSDictionaryGetName", b"@@"),
            ("DCSCopyRecordsForSearchString", b"@@@^v^v"), ("DCSRecordCopyData", b"@@q"), ("DCSRecordGetHeadword", b"@@"),
        ])
        _state["fns"] = fns if len(fns) == 5 else None
    return _state["fns"]


def thesaurus():
    """(the thesaurus, its name), or (None, None) where the Mac has none."""
    fns = _functions()
    if fns is None:
        return None, None
    if "thesaurus" not in _state:
        found = (None, None)
        by_name = {str(fns["DCSDictionaryGetName"](d)): d for d in (fns["DCSCopyAvailableDictionaries"]() or [])}
        for name in THESAURI:
            if name in by_name:
                found = (by_name[name], name)
                break
        _state["thesaurus"] = found
    return _state["thesaurus"]


def _cls(el) -> set[str]:
    return set((el.get("class") or "").split())


def _text(el) -> str:
    """An element's own words, without the punctuation spans (gp) between them."""
    parts = [el.text or ""]
    for child in el:
        if "gp" not in _cls(child) and not child.tag.endswith("}def") and not child.tag.endswith("}pos"):
            parts.append(_text(child))
        parts.append(child.tail or "")
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def parse(xml: str) -> list[dict]:
    """An entry's senses: [{pos, n, example, groups: [[{text, core, register}]], antonyms: [text]}]."""
    xml = re.sub(r"<!DOCTYPE[^>]*>", "", xml)
    root = ET.fromstring(xml)
    senses = []
    for se1 in root.iter():
        if "se1" not in _cls(se1):
            continue
        pos_el = next((e for e in se1.iter() if "pos" in _cls(e)), None)
        pos = re.sub(r"\s+", " ", "".join(pos_el.itertext())).strip() if pos_el is not None else ""   # ("verb": all its text)
        for th in se1.iter():
            if "msThes" not in _cls(th):
                continue
            ex = next((e for e in th.iter() if "ex" in _cls(e)), None)
            num = None
            groups, antonyms = [], []
            for lst in th:
                c = _cls(lst)
                if "synList" in c:
                    for g in lst:
                        if "synGroup" not in _cls(g):
                            continue
                        register, group = None, []
                        for item in g:
                            ic = _cls(item)
                            if "lg" in ic:
                                register = _text(item) or None
                            elif "syn" in ic:
                                t = _text(item)
                                if t:
                                    group.append({"text": t, "core": "t_core" in ic, "register": register})
                        if group:
                            groups.append(group)
                elif "antList" in c:
                    antonyms += [_text(a) for a in lst.iter() if "ant" in _cls(a) and _text(a)]
            if groups:
                senses.append({"pos": pos, "n": num, "example": _text(ex) if ex is not None else "", "groups": groups,
                               "antonyms": antonyms})
    for i, s in enumerate(senses, 1):
        s["n"] = i
    return senses


def entry(word: str) -> tuple[str, list[dict]] | None:
    """(headword, senses) for a word the thesaurus has, else None."""
    fns = _functions()
    th, _name = thesaurus()
    if fns is None or th is None:
        return None
    with _lock:
        recs = fns["DCSCopyRecordsForSearchString"](th, word, None, None) or []
        for r in recs:
            head = str(fns["DCSRecordGetHeadword"](r) or "")
            if head.lower() != word.lower():
                continue
            data = fns["DCSRecordCopyData"](r, 0)
            if data:
                try:
                    return head, parse(str(data))
                except ET.ParseError:
                    return None
    return None


def known(word: str) -> bool:
    """Whether the Mac's English dictionary has this word (as a headword or a form of one)."""
    fns = _functions()
    if fns is None:
        return True
    if "dictionary" not in _state:
        by_name = {str(fns["DCSDictionaryGetName"](d)): d for d in (fns["DCSCopyAvailableDictionaries"]() or [])}
        _state["dictionary"] = next((by_name[n] for n in ("New Oxford American Dictionary", "Oxford Dictionary of English") if n in by_name), None)
    d = _state["dictionary"]
    if d is None:
        return True
    with _lock:
        for r in fns["DCSCopyRecordsForSearchString"](d, word, None, None) or []:
            head = str(fns["DCSRecordGetHeadword"](r) or "")
            if head.lower() == word.lower():
                return True
            data = str(fns["DCSRecordCopyData"](r, 0) or "")
            if re.search(rf">\s*{re.escape(word)}\s*<", data, re.I):
                return True
    return False
