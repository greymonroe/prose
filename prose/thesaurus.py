"""The thesaurus: a word as it stands in the text ("increased", after "significantly", before
"expression") looked up as the dictionary word it comes from ("increase"), its senses from the Mac's
own thesaurus (macdict.py) or, on Windows and Linux, Open English WordNet (wordnet.py, downloaded
once), and each synonym put into the original's form ("elevated", "risen"), capitalised as the
original was. Forms the dictionary doesn't know (an adverb made from an adjective) are left out."""
from __future__ import annotations

from . import macdict, wordforms, wordnet

_known_cache: dict[tuple, bool] = {}


def source():
    """The thesaurus to use: (module, its name) — the Mac's, else WordNet once downloaded — or
    (None, None)."""
    _th, name = macdict.thesaurus()
    if name is not None:
        return macdict, name
    if wordnet.available():
        return wordnet, wordnet.NAME
    return None, None


def _known(book, word: str) -> bool:
    """Whether the dictionary knows a word (for adverbs made from adjectives: "notably", not "bigly")."""
    key = (book.__name__, word)
    if key not in _known_cache:
        _known_cache[key] = book.known(word)
    return _known_cache[key]


def lookup(word: str, left: str | None = None, right: str | None = None) -> dict:
    """{"found", "word", "lemma", "form", "senses": [{pos, n, example, groups: [[{text, base, core,
    register}]], antonyms: [{text, base}]}], "source"}."""
    book, name = source()
    word = (word or "").strip()
    if not word or name is None:
        # (no thesaurus yet: on Windows and Linux, WordNet is offered: wordnet.py)
        return {"found": False, "word": word, "senses": [], "source": name, **({"wordnet": wordnet.status()} if name is None else {})}
    cands = wordforms.candidates(word)
    # (after have or be, the verb's form first: "has increased" -> "has risen", not the adjective "increased")
    if wordforms.after_auxiliary(left):
        cands = [c for c in cands if c[1] != "base"] + [c for c in cands if c[1] == "base"]
    for lemma, form in cands:
        got = book.entry(lemma)
        if not got:
            continue
        head, senses = got
        allowed = wordforms.pos_for_form(form) if form != "base" else None
        usable = [s for s in senses if allowed is None or any(s["pos"].startswith(p) for p in allowed)]
        if not usable:
            continue
        ed = wordforms.ed_kind(left, right) if form == "ed" else form

        def shaped(text: str, pos: str) -> str | None:
            if form == "base":
                return wordforms.like_case(text, word)
            if form in ("ly", "er", "est") and " " in text:
                return None   # (a phrase doesn't take -ly or -er)
            out = wordforms.inflect(text, form, pos, ed)
            if form == "ly" and pos.startswith("adj") and not _known(book, out):
                return None
            return wordforms.like_case(out, word)
        kept = []
        for s in usable:
            groups = []
            for g in s["groups"]:
                group = []
                for syn in g:
                    text = shaped(syn["text"], s["pos"])
                    if text:
                        group.append({**syn, "base": syn["text"], "text": text})
                if group:
                    groups.append(group)
            if groups:
                ants = [{"base": a, "text": shaped(a, s["pos"]) or a} for a in s["antonyms"]]
                kept.append({**s, "pos": "adverb" if form == "ly" else s["pos"], "groups": groups, "antonyms": ants})
        if kept:
            return {"found": True, "word": word, "lemma": head, "form": form, "senses": kept, "source": name}
    return {"found": False, "word": word, "senses": [], "source": name}
