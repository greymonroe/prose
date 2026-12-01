"""The thesaurus's two windows on scientific writing, both free services of EMBL-EBI:
- usage: how often each alternative appears in the abstracts Europe PMC indexes, in the words around
  the original (or fewer of them, where that finds nothing), optionally only in papers that mention
  the document's field words; and example sentences from the most cited of those abstracts
- terms: synonyms for a technical term from curated vocabularies (MeSH, Gene Ontology, Plant
  Ontology...) through the Ontology Lookup Service
Only the word, its neighbours and the field words are sent, never the manuscript."""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
OLS = "https://www.ebi.ac.uk/ols4/api/search"
ONTOLOGIES = {"mesh": "MeSH", "go": "Gene Ontology", "po": "Plant Ontology", "to": "Plant Trait Ontology",
              "pato": "PATO (qualities)", "chebi": "ChEBI (chemicals)", "so": "Sequence Ontology", "mondo": "Mondo (diseases)",
              "ncit": "NCI Thesaurus", "efo": "Experimental Factor Ontology", "envo": "Environment Ontology",
              "peco": "Plant Experimental Conditions", "ncbitaxon": "NCBI Taxonomy"}
_cache: dict[str, dict] = {}


class ServiceError(Exception):
    """A service couldn't be reached or answered oddly, in words for the person."""


def _get(url: str, params: dict, timeout: float = 12.0) -> dict:
    q = url + "?" + urllib.parse.urlencode(params)
    if q in _cache:
        return _cache[q]
    req = urllib.request.Request(q, headers={"User-Agent": "prose", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        host = urllib.parse.urlparse(url).netloc
        raise ServiceError(f"Couldn't reach {('Europe PMC' if 'europepmc' in url else 'the Ontology Lookup Service')} ({host}): "
                           f"{getattr(exc, 'reason', exc)}") from exc
    _cache[q] = data
    return data


def _clean(word: str) -> str:
    return re.sub(r'["\\\\()]', " ", word).strip()


def _field(words) -> str:
    words = [_clean(w) for w in (words or []) if _clean(w)][:6]
    return (" AND (" + " OR ".join(f'"{w}"' for w in words) + ")") if words else ""


def count(phrase: str, field_words=()) -> int:
    """How many abstracts in Europe PMC have this exact phrase (in papers with the field words)."""
    data = _get(EPMC, {"query": f'ABSTRACT:"{_clean(phrase)}"' + _field(field_words), "format": "json",
                       "pageSize": 1, "resultType": "idlist"})
    return int(data.get("hitCount") or 0)


def usage(left: str | None, candidates: list[str], right: str | None, field_words=()) -> dict:
    """Each candidate's count in abstracts, in the narrowest context that finds any of them: between
    both neighbours, before the right one, after the left one, then alone.
    {"context": "significantly ___ expression", "counts": [{word, phrase, count}]}"""
    left, right = _clean(left or ""), _clean(right or "")
    contexts = []
    if left and right:
        contexts.append((left, right))
    if right:
        contexts.append(("", right))
    if left:
        contexts.append((left, ""))
    contexts.append(("", ""))
    cands = [c for c in dict.fromkeys(_clean(c) for c in candidates) if c][:16]
    for lft, rgt in contexts:
        phrases = [" ".join(x for x in (lft, c, rgt) if x) for c in cands]
        with ThreadPoolExecutor(max_workers=6) as pool:
            counts = list(pool.map(lambda p: count(p, field_words), phrases))
        if sum(counts) > 0 or (lft, rgt) == ("", ""):
            return {"context": " ".join(x for x in (lft, "___", rgt) if x),
                    "counts": [{"word": c, "phrase": p, "count": n} for c, p, n in zip(cands, phrases, counts)]}
    return {"context": "___", "counts": []}


def examples(phrase: str, field_words=(), n: int = 3, word: str | None = None) -> list[dict]:
    """Sentences with the phrase from the most cited abstracts that have it: [{sentence, match, who,
    year, journal, url}]. (Europe PMC passes over common words such as "in", so a sentence may have
    only part of the phrase: then the longest part with the word in it.)"""
    data = _get(EPMC, {"query": f'ABSTRACT:"{_clean(phrase)}"' + _field(field_words), "format": "json", "pageSize": 10,
                       "resultType": "core", "sort": "CITED desc"})
    out = []
    words = _clean(phrase).lower().split()
    key = (word or "").lower()
    tries = [" ".join(words)]
    if len(words) > 1:
        tries += [" ".join(words[:-1]), " ".join(words[1:])]
    if key:
        tries.append(key)
    tries = [t for t in dict.fromkeys(tries) if t and (not key or key in t)]
    for r in (data.get("resultList") or {}).get("result", []):
        abstract = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.get("abstractText") or ""))
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract)
        sentence = match = None
        for want in tries:
            sentence = next((s for s in sentences if re.search(rf"\b{re.escape(want)}\b", s.lower())), None)
            if sentence:
                match = want
                break
        if not sentence:
            continue
        authors = (r.get("authorList") or {}).get("author") or []
        first = authors[0].get("lastName") or authors[0].get("fullName", "") if authors else ""
        who = f"{first} et al." if len(authors) > 2 else " & ".join(a.get("lastName") or a.get("fullName", "") for a in authors)
        journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title") or r.get("journalTitle") or ""
        out.append({"sentence": sentence.strip()[:400], "match": match, "who": who, "year": r.get("pubYear", ""), "journal": journal,
                    "url": f"https://europepmc.org/article/{r.get('source', 'MED')}/{r.get('id', '')}"})
        if len(out) >= n:
            break
    return out


def _singular(s: str) -> str:
    s = s.lower().strip()
    if s.endswith("ies"):
        return s[:-3] + "y"
    if s.endswith("es") and re.search(r"(s|x|z|ch|sh)es$", s):
        return s[:-2]
    return s[:-1] if s.endswith("s") and not s.endswith("ss") else s


def _synonyms(label: str, synonyms: list[str]) -> list[str]:
    """A term's synonyms worth offering: not the label again (nor its plural), not MeSH's inverted
    headings ("Expression, Gene"), not translations ("hoja (Spanish, exact)") or other scripts."""
    low = label.lower().strip()
    seen = {_singular(label)}
    # (the label's own plurals, Greek and Latin ones too: chromothripsis → chromothripses, fungus → fungi)
    if low.endswith("is"):
        seen.add(low[:-2] + "es")
    if low.endswith("um") or low.endswith("on"):
        seen.add(low[:-2] + "a")
    if low.endswith("us"):
        seen.add(low[:-2] + "i")
    out = []
    for s in synonyms or []:
        s = s.strip()
        if not s or ", " in s or re.search(r"\(\w+, (exact|related|broad|narrow)\)$", s):
            continue
        if not re.fullmatch(r"[A-Za-z0-9À-ɏα-ω '’.\-–/+()]+", s):
            continue
        key = _singular(s)
        if key in seen or s.lower() in seen:
            continue
        seen.add(key)
        out.append(s)
    return out[:8]


def terms(term: str) -> list[dict]:
    """Curated vocabularies' entries for a term, with their synonyms: [{vocabulary, id, label,
    definition, synonyms}] (those with synonyms), from the vocabulary that defines each."""
    term = _clean(term)
    if not term:
        return []
    params = {"q": term, "queryFields": "label,synonym", "rows": 30, "exact": "true", "ontology": ",".join(ONTOLOGIES),
              "fieldList": "label,synonym,ontology_name,obo_id,description,is_defining_ontology"}
    docs = (_get(OLS, params).get("response") or {}).get("docs") or []
    by_id: dict[str, dict] = {}
    for d in docs:
        onto = d.get("ontology_name", "")
        if onto not in ONTOLOGIES or not d.get("is_defining_ontology", True):
            continue
        key = d.get("obo_id") or f"{onto}:{d.get('label')}"
        syns = _synonyms(d.get("label", ""), d.get("synonym") or [])
        if not syns or key in by_id:
            continue
        desc = d.get("description") or []
        by_id[key] = {"vocabulary": ONTOLOGIES[onto], "id": d.get("obo_id") or "", "label": d.get("label", ""),
                      "definition": (desc[0] if isinstance(desc, list) and desc else str(desc or ""))[:300], "synonyms": syns}
    order = list(ONTOLOGIES.values())
    return sorted(by_id.values(), key=lambda t: order.index(t["vocabulary"]))[:6]
