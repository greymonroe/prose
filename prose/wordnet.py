"""The thesaurus on Windows and Linux (and any computer without the Mac's Oxford thesaurus): Open
English WordNet (CC BY 4.0, https://en-word.net), downloaded once into prose's settings folder when
the thesaurus is first used, with the person's go-ahead, checked against its published checksum,
and read into a small index (SQLite: a word's senses only, read when it's looked up).

The same answers as macdict.py's, so thesaurus.py puts each synonym into the word's own form: an
entry's senses [{pos, n, definition, example, groups: [[{text, core, register}]], antonyms}], each
WordNet sense of the word a sense here: its synset's other words first (core), then the words of
the synsets similar to it (adjectives), or a step narrower then a step broader (nouns, verbs)."""
from __future__ import annotations

import gzip
import json
import os
import sqlite3
import threading
import xml.etree.ElementTree as ET
import zlib

from . import constants

VERSION = "2025"
URL = f"https://github.com/globalwordnet/english-wordnet/releases/download/{VERSION}-edition/english-wordnet-{VERSION}.xml.gz"
SHA256 = "9ca6d1dcb75f822fdd66617f7d9da48142ace38dd544d6ad5e2feca1674ad3fe"   # (GitHub's digest of the release file)
DOWNLOAD_MB = 11
NAME = f"Open English WordNet {VERSION} (CC BY 4.0)"
POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}
_local = threading.local()


def folder() -> str:
    return os.path.join(constants.SETTINGS_DIR, "wordnet")


def db_path() -> str:
    return os.path.join(folder(), f"oewn-{VERSION}.sqlite")


def available() -> bool:
    return os.path.isfile(db_path())


def status() -> dict:
    return {"installed": available(), "mb": DOWNLOAD_MB, "name": NAME}


def _db():
    """This thread's connection to the index (sqlite connections stay with their thread)."""
    con = getattr(_local, "con", None)
    if con is None or getattr(_local, "path", None) != db_path():
        con = sqlite3.connect(db_path())
        _local.con, _local.path = con, db_path()
    return con


def build(xml_gz: str, dest: str) -> int:
    """The index from WordNet's file (WN-LMF XML, gzipped): each word's senses, in the order WordNet
    lists them. Written beside dest and moved into place when whole. How many words."""
    entries: dict[str, tuple[str, str]] = {}        # entry id -> (word, pos)
    order: dict[str, list[tuple[str, str]]] = {}    # entry id -> [(sense id, synset id)]
    sense_entry: dict[str, str] = {}                # sense id -> entry id
    antonyms: dict[str, list[str]] = {}             # sense id -> sense ids
    synsets: dict[str, dict] = {}                   # synset id -> {pos, definition, example, members, similar, broader}
    entry = sense = None
    with gzip.open(xml_gz, "rb") as fh:
        for event, el in ET.iterparse(fh, events=("start", "end")):
            tag = el.tag.rsplit("}", 1)[-1]
            if event == "start":
                if tag == "LexicalEntry":
                    entry = el.get("id")
                    order[entry] = []
                elif tag == "Lemma" and entry:
                    entries[entry] = (el.get("writtenForm") or "", el.get("partOfSpeech") or "")
                elif tag == "Sense" and entry:
                    sid = el.get("id")
                    order[entry].append((sid, el.get("synset")))
                    sense_entry[sid] = entry
                    sense = sid
                elif tag == "SenseRelation" and el.get("relType") == "antonym" and sense:
                    antonyms.setdefault(sense, []).append(el.get("target"))
                continue
            if tag == "Synset":
                rels = [(r.get("relType"), r.get("target")) for r in el if r.tag.rsplit("}", 1)[-1] == "SynsetRelation"]
                d = next((c.text for c in el if c.tag.rsplit("}", 1)[-1] == "Definition"), None)
                ex = next((c.text for c in el if c.tag.rsplit("}", 1)[-1] == "Example"), None)
                synsets[el.get("id")] = {"pos": el.get("partOfSpeech") or "", "definition": (d or "").strip(),
                                         "example": (ex or "").strip().strip('"'), "members": (el.get("members") or "").split(),
                                         "similar": [t for k, t in rels if k in ("similar", "also")],
                                         "narrower": [t for k, t in rels if k == "hyponym"],
                                         "broader": [t for k, t in rels if k in ("hypernym", "instance_hypernym")]}
                el.clear()
            elif tag == "LexicalEntry":
                entry = None
                el.clear()
    # (a synset's words, from its members; else from the senses that point at it)
    words_of: dict[str, list[str]] = {}
    for eid, senses in order.items():
        for _sid, syn in senses:
            words_of.setdefault(syn, []).append(entries.get(eid, ("", ""))[0])
    for sid, s in synsets.items():
        if s["members"]:
            words_of[sid] = [entries[m][0] for m in s["members"] if m in entries]

    def words(syn: str, but: str) -> list[str]:
        return [w for w in dict.fromkeys(words_of.get(syn, [])) if w and w.lower() != but.lower()]
    index: dict[str, list] = {}
    for eid, senses in order.items():
        word, pos = entries.get(eid, ("", ""))
        if not word:
            continue
        for sid, syn in senses:
            s = synsets.get(syn)
            if not s:
                continue
            # (near: an adjective's similar ones; a noun's or verb's narrower ones, "increase": rise, grow,
            # then its broader ones)
            rels = s["similar"] or (s["narrower"] + s["broader"])
            near = [w for rel in rels for w in words(rel, word)]
            index.setdefault(word.lower(), []).append({
                "head": word, "pos": POS.get(pos or s["pos"], pos), "definition": s["definition"], "example": s["example"],
                "same": words(syn, word), "near": list(dict.fromkeys(near))[:14],
                "antonyms": [entries[sense_entry[t]][0] for t in antonyms.get(sid, []) if t in sense_entry and sense_entry[t] in entries]})
    tmp = dest + ".part"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    # (each word's senses compressed: a third of the room)
    con.execute("CREATE TABLE words (word TEXT PRIMARY KEY, senses BLOB)")
    con.executemany("INSERT INTO words VALUES (?, ?)", ((w, zlib.compress(json.dumps(s, ensure_ascii=False).encode("utf-8"), 9)) for w, s in index.items()))
    con.commit()
    con.close()
    os.replace(tmp, dest)
    return len(index)


def install(progress) -> dict:
    """WordNet downloaded (checked against its checksum) and its index built, into prose's folder."""
    from .languagetool import _download
    os.makedirs(folder(), exist_ok=True)
    gz = os.path.join(folder(), f"english-wordnet-{VERSION}.xml.gz")
    _download(URL, gz, progress, "Downloading Open English WordNet", 0.0, 0.7, sha256=SHA256)
    progress.begin("Building the thesaurus", 0.7, 1.0)
    progress.part(0.0, drift_to=0.95)
    try:
        build(gz, db_path())
    finally:
        os.remove(gz)
    return status()


def entry(word: str) -> tuple[str, list[dict]] | None:
    """(headword, senses), as macdict.entry gives them, for a word WordNet has; else None."""
    if not available():
        return None
    row = _db().execute("SELECT senses FROM words WHERE word = ?", ((word or "").lower(),)).fetchone()
    if not row:
        return None
    senses = []
    for s in json.loads(zlib.decompress(row[0]).decode("utf-8")):
        groups = [[{"text": w, "core": True, "register": None} for w in s["same"]]] if s["same"] else []
        if s["near"]:
            groups.append([{"text": w, "core": False, "register": None} for w in s["near"]])
        if groups:
            senses.append({"pos": s["pos"], "n": 0, "definition": s["definition"], "example": s["example"], "groups": groups,
                           "antonyms": s["antonyms"], "head": s["head"]})
    if not senses:
        return None
    for i, s in enumerate(senses, 1):
        s["n"] = i
    head = senses[0]["head"]
    return head, [{k: v for k, v in s.items() if k != "head"} for s in senses]


def known(word: str) -> bool:
    """Whether WordNet has the word (for adverbs made from adjectives: "notably", not "bigly")."""
    return bool(available() and _db().execute("SELECT 1 FROM words WHERE word = ?", ((word or "").lower(),)).fetchone())

