"""The thesaurus on Windows and Linux: Open English WordNet, downloaded once (checked against its
checksum) and read into a small index; looked up as the Mac's thesaurus is, each synonym in the
word's own form ("has increased" -> "risen", "grown"), its opposite too; offered for download where
there's no thesaurus yet."""
import gzip

import pytest

LMF = """<?xml version="1.0" encoding="UTF-8"?>
<LexicalResource xmlns:dc="https://globalwordnet.github.io/schemas/dc/">
<Lexicon id="oewn" label="Open English WordNet" language="en" email="x" license="https://creativecommons.org/licenses/by/4.0/" version="2025">
  <LexicalEntry id="oewn-increase-v"><Lemma writtenForm="increase" partOfSpeech="v"/>
    <Sense id="oewn-increase__1" synset="oewn-001-v"><SenseRelation relType="antonym" target="oewn-decrease__1"/></Sense>
    <Sense id="oewn-increase__2" synset="oewn-002-v"/></LexicalEntry>
  <LexicalEntry id="oewn-rise-v"><Lemma writtenForm="rise" partOfSpeech="v"/><Sense id="oewn-rise__1" synset="oewn-001-v"/></LexicalEntry>
  <LexicalEntry id="oewn-grow-v"><Lemma writtenForm="grow" partOfSpeech="v"/><Sense id="oewn-grow__1" synset="oewn-001-v"/></LexicalEntry>
  <LexicalEntry id="oewn-decrease-v"><Lemma writtenForm="decrease" partOfSpeech="v"/><Sense id="oewn-decrease__1" synset="oewn-003-v"/></LexicalEntry>
  <LexicalEntry id="oewn-change-v"><Lemma writtenForm="change" partOfSpeech="v"/><Sense id="oewn-change__1" synset="oewn-004-v"/></LexicalEntry>
  <LexicalEntry id="oewn-notable-a"><Lemma writtenForm="notable" partOfSpeech="a"/><Sense id="oewn-notable__1" synset="oewn-005-a"/></LexicalEntry>
  <LexicalEntry id="oewn-remarkable-s"><Lemma writtenForm="remarkable" partOfSpeech="s"/><Sense id="oewn-remarkable__1" synset="oewn-006-s"/></LexicalEntry>
  <LexicalEntry id="oewn-notably-r"><Lemma writtenForm="notably" partOfSpeech="r"/><Sense id="oewn-notably__1" synset="oewn-007-r"/></LexicalEntry>
  <Synset id="oewn-001-v" partOfSpeech="v" members="oewn-increase-v oewn-rise-v oewn-grow-v"><Definition>become bigger or greater in amount</Definition><Example>"The amount of work increased"</Example></Synset>
  <Synset id="oewn-002-v" partOfSpeech="v" members="oewn-increase-v"><Definition>make bigger or more</Definition><SynsetRelation relType="hypernym" target="oewn-004-v"/></Synset>
  <Synset id="oewn-003-v" partOfSpeech="v" members="oewn-decrease-v"><Definition>become smaller</Definition></Synset>
  <Synset id="oewn-004-v" partOfSpeech="v" members="oewn-change-v"><Definition>undergo a change</Definition></Synset>
  <Synset id="oewn-005-a" partOfSpeech="a" members="oewn-notable-a"><Definition>worthy of notice</Definition><SynsetRelation relType="similar" target="oewn-006-s"/></Synset>
  <Synset id="oewn-006-s" partOfSpeech="s" members="oewn-remarkable-s"><Definition>unusual or striking</Definition></Synset>
  <Synset id="oewn-007-r" partOfSpeech="r" members="oewn-notably-r"><Definition>in a notable manner</Definition></Synset>
</Lexicon>
</LexicalResource>
"""


@pytest.fixture()
def wn(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.wordnet
    importlib.reload(prose.wordnet)
    import prose.thesaurus
    importlib.reload(prose.thesaurus)
    src = tmp_path / "sample.xml.gz"
    with gzip.open(src, "wt", encoding="utf-8") as fh:
        fh.write(LMF)
    return prose.wordnet, src


def test_index_and_entries(wn, tmp_path):
    w, src = wn
    import os
    os.makedirs(w.folder(), exist_ok=True)
    assert w.build(str(src), w.db_path()) == 8
    head, senses = w.entry("Increase")
    assert head == "increase"
    first = senses[0]
    assert first["pos"] == "verb" and first["definition"] == "become bigger or greater in amount"
    assert first["example"] == "The amount of work increased"
    assert [s["text"] for s in first["groups"][0]] == ["rise", "grow"] and first["antonyms"] == ["decrease"]
    assert [s["text"] for s in senses[1]["groups"][0]] == ["change"], "no synonym of its own: a step broader"
    _, adj = w.entry("notable")
    assert [s["text"] for s in adj[0]["groups"][0]] == ["remarkable"], "an adjective's similar ones"
    assert w.entry("nonesuch") is None and w.known("notably") and not w.known("bigly")


def test_thesaurus_uses_wordnet_where_the_mac_has_none(wn, monkeypatch):
    w, src = wn
    import os

    import prose.thesaurus as th
    monkeypatch.setattr(th.macdict, "thesaurus", lambda: (None, None))
    got = th.lookup("increased", "has", "by")
    assert got["found"] is False and got["source"] is None and got["wordnet"]["installed"] is False, "offered for download"
    os.makedirs(w.folder(), exist_ok=True)
    w.build(str(src), w.db_path())
    got = th.lookup("increased", "has", "by")
    assert got["found"] and got["source"].startswith("Open English WordNet") and got["lemma"] == "increase"
    texts = [s["text"] for s in got["senses"][0]["groups"][0]]
    assert texts == ["risen", "grown"], "in the word's own form"
    assert got["senses"][0]["antonyms"][0]["text"] == "decreased"


def test_install_checks_the_download(wn, monkeypatch):
    w, src = wn
    import shutil

    import prose.languagetool as lt
    seen = {}

    def fake(url, dest, progress, label, lo, hi, sha256=None):
        seen.update(url=url, sha256=sha256)
        shutil.copyfile(src, dest)

    class P:
        cancelled = False

        def begin(self, *a, **k):
            pass

        def part(self, *a, **k):
            pass
    monkeypatch.setattr(lt, "_download", fake)
    st = w.install(P())
    assert st["installed"] and seen == {"url": w.URL, "sha256": w.SHA256}
    import os
    assert not [f for f in os.listdir(w.folder()) if f.endswith(".gz") or f.endswith(".part")], "only the index left"
