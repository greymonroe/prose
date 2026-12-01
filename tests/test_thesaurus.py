"""The thesaurus: word forms (looked up as the dictionary word, synonyms put back into the form),
the Mac's own thesaurus read offline, and the two scientific sources (Europe PMC usage, the
Ontology Lookup Service's vocabularies), those two only when online."""
import os
import sys
import urllib.request

import pytest

from prose import literature, wordforms


def test_forms_are_looked_up_as_their_dictionary_word():
    assert ("increase", "ed") in wordforms.candidates("increased")
    assert ("rise", "ing") in wordforms.candidates("rising")
    assert ("stop", "ed") in wordforms.candidates("stopped")
    assert ("rise", "past") in wordforms.candidates("rose") and ("rise", "pp") in wordforms.candidates("risen")
    assert ("study", "s") in wordforms.candidates("studies")
    assert ("large", "er") in wordforms.candidates("larger") and ("big", "er") in wordforms.candidates("bigger")
    assert ("notable", "ly") in wordforms.candidates("notably") and ("significant", "ly") in wordforms.candidates("significantly")


def test_synonyms_go_back_into_the_form():
    assert wordforms.inflect("elevate", "ed", "verb", "pp") == "elevated"
    assert wordforms.inflect("rise", "ed", "verb", "pp") == "risen" and wordforms.inflect("rise", "ed", "verb", "past") == "rose"
    assert wordforms.inflect("shoot up", "ed", "verb", "past") == "shot up"
    assert wordforms.inflect("stop", "ing", "verb") == "stopping" and wordforms.inflect("rise", "ing", "verb") == "rising"
    assert wordforms.inflect("specimen", "s", "noun") == "specimens" and wordforms.inflect("cell line", "s", "noun") == "cell lines"
    assert wordforms.inflect("be visible", "s", "verb") == "is visible"
    assert wordforms.inflect("big", "er", "adjective") == "bigger" and wordforms.inflect("substantial", "er", "adjective") == "more substantial"
    assert wordforms.inflect("notable", "ly", "adjective") == "notably" and wordforms.inflect("basic", "ly", "adjective") == "basically"
    assert wordforms.inflect("specimen", "ed", "noun") == "specimen"   # (a form that doesn't apply: as it is)
    assert wordforms.like_case("risen", "Increased") == "Risen" and wordforms.like_case("dna", "DNA") == "DNA"


def test_past_or_participle_from_the_neighbours():
    assert wordforms.ed_kind("has", "by") == "pp"
    assert wordforms.ed_kind("significantly", "expression") == "pp"   # (describing a noun)
    assert wordforms.ed_kind("expression", "in") == "past"


def test_vocabulary_synonyms_are_cleaned():
    got = literature._synonyms("Chromothripsis", ["Chromosome Shattering", "Chromosome Shatterings", "Chromothripses",
                                                  "Shattering, Chromosome", "hoja (Spanish, exact)", "葉", "chromothripsis"])
    assert got == ["Chromosome Shattering"]


@pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's own thesaurus")
def test_the_macs_thesaurus_in_the_words_form():
    from prose import macdict, thesaurus
    if macdict.thesaurus()[1] is None:
        pytest.skip("no thesaurus on this Mac")
    head, senses = macdict.entry("increase")
    assert head == "increase" and {s["pos"] for s in senses} >= {"verb", "noun"}
    assert senses[0]["example"] and senses[0]["groups"][0][0]["core"]
    r = thesaurus.lookup("increased", "has", "by")
    assert r["found"] and r["lemma"] == "increase" and r["form"] == "ed"
    words = {syn["text"] for s in r["senses"] for g in s["groups"] for syn in g}
    assert {"risen", "grown", "escalated"} <= words and all(s["pos"] == "verb" for s in r["senses"])
    caps = thesaurus.lookup("Samples", None, "were")
    assert caps["found"] and "Specimens" in {syn["text"] for s in caps["senses"] for g in s["groups"] for syn in g}
    assert not thesaurus.lookup("chromoanagenesis")["found"]


def online():
    if os.environ.get("PROSE_OFFLINE"):
        return False
    try:
        urllib.request.urlopen("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=x&format=json&pageSize=1", timeout=5)
        return True
    except OSError:
        return False


@pytest.mark.skipif(not online(), reason="Europe PMC and the Ontology Lookup Service need the internet")
def test_usage_in_papers_and_vocabularies():
    # Each call asks Europe PMC or the Ontology Lookup Service over the internet: one busy or down
    # (a timeout, as on Windows CI on 1 Dec 2026, from the second call) is not prose's doing
    try:
        u = literature.usage("significantly", ["increased", "elevated", "risen"], "expression")
        ex = literature.examples("significantly elevated expression")
        terms = literature.terms("chromothripsis")
    except literature.ServiceError as exc:
        pytest.skip(f"a literature service didn't answer: {exc}")
    counts = {c["word"]: c["count"] for c in u["counts"]}
    assert u["context"] == "significantly ___ expression" and counts["increased"] > counts["elevated"] > counts["risen"]
    assert ex and "significantly elevated expression" in ex[0]["sentence"].lower() and ex[0]["url"].startswith("https://europepmc.org/")
    assert any("Chromosome Shattering" in t["synonyms"] for t in terms)
