"""English word forms for the thesaurus: the dictionary word a form comes from ("increased" →
"increase", as a past participle) and a synonym put into that form again ("elevate" →
"elevated", "rise" → "risen"), capitalised as the original was. Regular rules, with a table of the
irregular verbs that synonyms are likely to be."""
from __future__ import annotations

import re

# Irregular verbs: base -> (past, past participle)
IRREGULAR = {
    "arise": ("arose", "arisen"), "awake": ("awoke", "awoken"), "be": ("was", "been"), "bear": ("bore", "borne"),
    "beat": ("beat", "beaten"), "become": ("became", "become"), "begin": ("began", "begun"), "bend": ("bent", "bent"),
    "bind": ("bound", "bound"), "bite": ("bit", "bitten"), "bleed": ("bled", "bled"), "blow": ("blew", "blown"),
    "break": ("broke", "broken"), "breed": ("bred", "bred"), "bring": ("brought", "brought"), "build": ("built", "built"),
    "burst": ("burst", "burst"), "buy": ("bought", "bought"), "cast": ("cast", "cast"), "catch": ("caught", "caught"),
    "choose": ("chose", "chosen"), "cling": ("clung", "clung"), "come": ("came", "come"), "cost": ("cost", "cost"),
    "creep": ("crept", "crept"), "cut": ("cut", "cut"), "deal": ("dealt", "dealt"), "dig": ("dug", "dug"),
    "do": ("did", "done"), "draw": ("drew", "drawn"), "drink": ("drank", "drunk"), "drive": ("drove", "driven"),
    "eat": ("ate", "eaten"), "fall": ("fell", "fallen"), "feed": ("fed", "fed"), "feel": ("felt", "felt"),
    "fight": ("fought", "fought"), "find": ("found", "found"), "flee": ("fled", "fled"), "fling": ("flung", "flung"),
    "fly": ("flew", "flown"), "forbid": ("forbade", "forbidden"), "forecast": ("forecast", "forecast"),
    "foresee": ("foresaw", "foreseen"), "forget": ("forgot", "forgotten"), "forgive": ("forgave", "forgiven"),
    "freeze": ("froze", "frozen"), "get": ("got", "got"), "give": ("gave", "given"), "go": ("went", "gone"),
    "grind": ("ground", "ground"), "grow": ("grew", "grown"), "hang": ("hung", "hung"), "have": ("had", "had"),
    "hear": ("heard", "heard"), "hide": ("hid", "hidden"), "hit": ("hit", "hit"), "hold": ("held", "held"),
    "hurt": ("hurt", "hurt"), "keep": ("kept", "kept"), "kneel": ("knelt", "knelt"), "know": ("knew", "known"),
    "lay": ("laid", "laid"), "lead": ("led", "led"), "leap": ("leapt", "leapt"), "leave": ("left", "left"),
    "lend": ("lent", "lent"), "let": ("let", "let"), "lie": ("lay", "lain"), "light": ("lit", "lit"),
    "lose": ("lost", "lost"), "make": ("made", "made"), "mean": ("meant", "meant"), "meet": ("met", "met"),
    "mislead": ("misled", "misled"), "offset": ("offset", "offset"), "outgrow": ("outgrew", "outgrown"),
    "overcome": ("overcame", "overcome"), "overtake": ("overtook", "overtaken"), "pay": ("paid", "paid"),
    "prove": ("proved", "proven"), "put": ("put", "put"), "quit": ("quit", "quit"), "read": ("read", "read"),
    "rebuild": ("rebuilt", "rebuilt"), "redo": ("redid", "redone"), "ride": ("rode", "ridden"), "ring": ("rang", "rung"),
    "rise": ("rose", "risen"), "run": ("ran", "run"), "say": ("said", "said"), "see": ("saw", "seen"),
    "seek": ("sought", "sought"), "sell": ("sold", "sold"), "send": ("sent", "sent"), "set": ("set", "set"),
    "sew": ("sewed", "sewn"), "shake": ("shook", "shaken"), "shed": ("shed", "shed"), "shine": ("shone", "shone"),
    "shoot": ("shot", "shot"), "show": ("showed", "shown"), "shrink": ("shrank", "shrunk"), "shut": ("shut", "shut"),
    "sing": ("sang", "sung"), "sink": ("sank", "sunk"), "sit": ("sat", "sat"), "sleep": ("slept", "slept"),
    "slide": ("slid", "slid"), "sling": ("slung", "slung"), "sow": ("sowed", "sown"), "speak": ("spoke", "spoken"),
    "speed": ("sped", "sped"), "spend": ("spent", "spent"), "spin": ("spun", "spun"), "split": ("split", "split"),
    "spread": ("spread", "spread"), "spring": ("sprang", "sprung"), "stand": ("stood", "stood"),
    "steal": ("stole", "stolen"), "stick": ("stuck", "stuck"), "sting": ("stung", "stung"), "stink": ("stank", "stunk"),
    "stride": ("strode", "stridden"), "strike": ("struck", "struck"), "string": ("strung", "strung"),
    "strive": ("strove", "striven"), "swear": ("swore", "sworn"), "sweep": ("swept", "swept"),
    "swell": ("swelled", "swollen"), "swim": ("swam", "swum"), "swing": ("swung", "swung"), "take": ("took", "taken"),
    "teach": ("taught", "taught"), "tear": ("tore", "torn"), "tell": ("told", "told"), "think": ("thought", "thought"),
    "throw": ("threw", "thrown"), "thrust": ("thrust", "thrust"), "undergo": ("underwent", "undergone"),
    "understand": ("understood", "understood"), "undertake": ("undertook", "undertaken"), "uphold": ("upheld", "upheld"),
    "upset": ("upset", "upset"), "wake": ("woke", "woken"), "wear": ("wore", "worn"), "weave": ("wove", "woven"),
    "weep": ("wept", "wept"), "win": ("won", "won"), "wind": ("wound", "wound"), "withdraw": ("withdrew", "withdrawn"),
    "withhold": ("withheld", "withheld"), "withstand": ("withstood", "withstood"), "wring": ("wrung", "wrung"),
    "write": ("wrote", "written"),
}
_PAST = {p: b for b, (p, _) in IRREGULAR.items()}
_PARTICIPLE = {pp: b for b, (_, pp) in IRREGULAR.items()}
_VOWELS = "aeiou"
# Words before a verb form that make it a participle ("has risen", "was elevated")
_AUXILIARIES = {"have", "has", "had", "having", "is", "are", "was", "were", "be", "been", "being", "am", "get", "gets", "got"}
# Words after a form that show it isn't a modifier of a noun ("increased in", "rose by")
_FUNCTION = {"by", "in", "at", "from", "to", "with", "of", "after", "during", "when", "while", "and", "or", "but", "than",
             "the", "a", "an", "as", "over", "under", "into", "for", "on", "upon", "since", "until", "between", "among",
             "again", "further", "slightly", "sharply", "significantly", "markedly", "also", "only", "not"}


def _syllables(word: str) -> int:
    return max(1, len(re.findall(r"[aeiouy]+", word.lower().rstrip("e")) or [""]))


def _cvc(word: str) -> bool:
    """A one-syllable word ending consonant-vowel-consonant (stop, big): its last letter doubles."""
    w = word.lower()
    return (len(w) >= 3 and _syllables(w) == 1 and w[-1] not in _VOWELS + "wxy" and w[-2] in _VOWELS
            and w[-3] not in _VOWELS)


def candidates(word: str) -> list[tuple[str, str]]:
    """The dictionary words a form may come from, most likely first: [(lemma, form)], form one of
    base, s, past, pp (past or participle: "ed"), ing, er, est, ly."""
    w = word.lower()
    out: list[tuple[str, str]] = [(w, "base")]

    def add(lemma, form):
        if lemma and len(lemma) >= 2 and (lemma, form) not in out:
            out.append((lemma, form))
    if w in _PAST:
        add(_PAST[w], "past")
    if w in _PARTICIPLE:
        add(_PARTICIPLE[w], "pp")
    if w.endswith("ied") and len(w) > 4:
        add(w[:-3] + "y", "ed")
    if w.endswith("ed") and len(w) > 4:
        add(w[:-1], "ed")              # raised -> raise
        add(w[:-2], "ed")              # elevated? no: requested -> request
        if len(w) > 5 and w[-3] == w[-4]:
            add(w[:-3], "ed")          # stopped -> stop
    if w.endswith("ing") and len(w) > 5:
        add(w[:-3], "ing")             # showing -> show
        add(w[:-3] + "e", "ing")       # rising -> rise
        if w[-4] == w[-5]:
            add(w[:-4], "ing")         # running -> run
        if w.endswith("ying"):
            add(w[:-4] + "ie", "ing")  # lying -> lie
    if w.endswith("ies") and len(w) > 4:
        add(w[:-3] + "y", "s")
    if w.endswith("es") and len(w) > 4:
        add(w[:-2], "s")               # matches -> match
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        add(w[:-1], "s")
    if w.endswith("ier") and len(w) > 4:
        add(w[:-3] + "y", "er")
    if w.endswith("er") and len(w) > 4:
        add(w[:-2], "er")
        add(w[:-1], "er")              # larger -> large
        if w[-3] == w[-4]:
            add(w[:-3], "er")          # bigger -> big
    if w.endswith("iest") and len(w) > 5:
        add(w[:-4] + "y", "est")
    if w.endswith("est") and len(w) > 5:
        add(w[:-3], "est")
        add(w[:-2], "est")
        if w[-4] == w[-5]:
            add(w[:-4], "est")
    if w.endswith("ly") and len(w) > 4:
        if w.endswith("ily"):
            add(w[:-3] + "y", "ly")    # easily -> easy
        if w.endswith("ically"):
            add(w[:-4], "ly")          # specifically -> specific
        add(w[:-2], "ly")              # significantly -> significant
        add(w[:-1] + "e", "ly")        # notably -> notable, simply -> simple
    return out


def after_auxiliary(left: str | None) -> bool:
    """Whether the word before is have or be ("has increased", "was shown")."""
    return bool(left) and left.lower() in _AUXILIARIES


def ed_kind(left: str | None, right: str | None) -> str:
    """Past ("rose") or participle ("risen") for an -ed form, from its neighbours: a participle
    after have or be, or before a noun it describes ("increased expression")."""
    if left and left.lower() in _AUXILIARIES:
        return "pp"
    if right and re.fullmatch(r"[a-z][a-z-]*", right) and right not in _FUNCTION:
        return "pp"
    return "past"


def _s(base: str) -> str:
    irregular = {"be": "is", "have": "has", "do": "does", "go": "goes"}
    if base in irregular:
        return irregular[base]
    if re.search(r"[^aeiou]y$", base):
        return base[:-1] + "ies"
    if re.search(r"(s|x|z|ch|sh)$", base) or re.search(r"[^aeiou]o$", base):
        return base + "es"
    return base + "s"


def _ed(base: str, kind: str) -> str:
    if base in IRREGULAR:
        return IRREGULAR[base][0 if kind == "past" else 1]
    if base.endswith("e"):
        return base + "d"
    if re.search(r"[^aeiou]y$", base):
        return base[:-1] + "ied"
    if _cvc(base):
        return base + base[-1] + "ed"
    return base + "ed"


def _ing(base: str) -> str:
    if base.endswith("ie"):
        return base[:-2] + "ying"
    if base.endswith("e") and not re.search(r"(ee|ye|oe)$", base) and base != "be":
        return base[:-1] + "ing"
    if _cvc(base):
        return base + base[-1] + "ing"
    return base + "ing"


def _er(base: str, est: bool) -> str:
    if _syllables(base) > 2 or (_syllables(base) == 2 and not base.endswith("y")):
        return ("most " if est else "more ") + base
    suffix = "est" if est else "er"
    if base.endswith("e"):
        return base + suffix[1:]
    if re.search(r"[^aeiou]y$", base):
        return base[:-1] + "i" + suffix
    if _cvc(base):
        return base + base[-1] + suffix
    return base + suffix


def _ly(base: str) -> str:
    if base.endswith("ic"):
        return base + "ally"
    if base.endswith("le") and len(base) > 3 and base[-3] not in _VOWELS:
        return base[:-1] + "y"
    if re.search(r"[^aeiou]y$", base):
        return base[:-1] + "ily"
    if base.endswith("ll"):
        return base + "y"
    return base + "ly"


def inflect(phrase: str, form: str, pos: str, ed: str = "past") -> str:
    """A synonym (one word or a phrase: its first word changes, "shoot up" → "shot up") in the form
    of the word it replaces; unchanged where the form doesn't apply to this part of speech."""
    words = phrase.split(" ")
    head = words[0]
    if not re.fullmatch(r"[a-z][a-z'-]*", head):
        return phrase
    pos = (pos or "").lower()
    new = head
    if form in ("past", "pp", "ed") and pos.startswith("verb"):
        new = _ed(head, "pp" if form == "pp" else "past" if form == "past" else ed)
    elif form == "ing" and pos.startswith("verb"):
        new = _ing(head)
    elif form == "s" and (pos.startswith("verb") or pos.startswith("noun")):
        new = _s(head) if len(words) == 1 or pos.startswith("verb") else head
        if pos.startswith("noun") and len(words) > 1:   # (a noun phrase: its last word, "cell line" → "cell lines")
            return " ".join(words[:-1] + [_s(words[-1])])
    elif form in ("er", "est") and pos.startswith("adj"):
        return " ".join([_er(head, form == "est")] + words[1:]) if len(words) == 1 else phrase
    elif form == "ly" and pos.startswith("adj"):
        return _ly(head) if len(words) == 1 else phrase
    return " ".join([new] + words[1:])


def like_case(text: str, original: str) -> str:
    """Capitalised as the original word was: Increased → Elevated, DNA → (as written)."""
    if original.isupper() and len(original) > 1:
        return text.upper()
    if original[:1].isupper():
        return text[:1].upper() + text[1:]
    return text


def pos_for_form(form: str) -> set[str]:
    """The parts of speech a form belongs to, for choosing senses."""
    return {"past": {"verb"}, "pp": {"verb", "adjective"}, "ed": {"verb", "adjective"}, "ing": {"verb", "noun", "adjective"},
            "s": {"noun", "verb"}, "er": {"adjective", "adverb"}, "est": {"adjective", "adverb"}, "ly": {"adjective"}}.get(form, set())
