"""The library of shared journals (prose/journallibrary.py, labapp's journallibrary.py): a folder,
a web address or a GitHub repository holding journal files and a list of them; a journal is shared
into it (a pull request when you can't change it yourself), found by name, ISSN or alias, fetched
the first time it's used and listed "From the library" with its badge. A fake library (a folder) and
a fake gh: nothing reaches the network or GitHub."""
import base64
import hashlib
import json
import os

import pytest

from prose import journallibrary as lib
from prose import journals, myjournals
from prose._labapp import fakegh, fakelibrary

MINE = {"name": "Tree Genetics & Genomes", "depth_mm": 234, "types": [{"name": "Single column", "width_mm": 84}],
        "manuscript": {"paper": "letter", "csl": {"name": "nature"}, "sections": ["Introduction", "Results", "References"]}}
TREE = fakelibrary.TREE_GENETICS
no_gh_on_windows = pytest.mark.skipif(os.name == "nt", reason="the fake gh is a script")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(myjournals, "_get", lambda url: None)   # (no network: reference styles stay prose's own)
    journals.refresh_user()
    yield tmp_path
    monkeypatch.delenv("PROSE_HOME")
    journals.refresh_user()


@pytest.fixture
def library(home):
    return fakelibrary.make(home / "library")


def _gh(tmp_path, monkeypatch, answers):
    folder = str(tmp_path / "gh")
    monkeypatch.setenv("LABAPP_GH", fakegh.make(folder, answers))
    return folder


def test_a_journal_is_shared_to_a_folder_and_added_from_it_on_another_computer(home):
    library = str(home / "Lab Dropbox" / "prose journals")
    os.makedirs(library)
    assert lib.listing(library) == []                       # (an empty folder is an empty library)
    myjournals.save(MINE)
    got = lib.share(library, "tree_genetics_genomes")
    assert got["name"] == MINE["name"] and "prose journals" in got["where"]
    index = json.load(open(os.path.join(library, "index.json")))
    entry = index["journals"][0]
    assert index["format"] == 2 and entry["file"] == "journals/tree_genetics_genomes.json"
    data = open(os.path.join(library, "journals", "tree_genetics_genomes.json"), "rb").read()
    assert entry["sha256"] == hashlib.sha256(data).hexdigest() and entry["version"] == "1.0.0"
    assert "figures Single column 84 mm, up to 234 mm deep" in entry["summary"] and entry["needs"] == []
    listed = lib.listing(library)
    assert [(j["name"], j["have"]) for j in listed] == [(MINE["name"], True)]
    # Shared again (changed): replaced, listed once
    myjournals.save({**MINE, "id": "tree_genetics_genomes", "depth_mm": 240})
    lib.share(library, "tree_genetics_genomes")
    assert len(json.load(open(os.path.join(library, "index.json")))["journals"]) == 1
    # Someone else (here: once it's gone from this list) adds it
    myjournals.delete("tree_genetics_genomes")
    assert lib.listing(library)[0]["have"] is False
    added = lib.add(library, "tree_genetics_genomes")
    assert added["key"] == "my_tree_genetics_genomes" and added["entry"]["depth_mm"] == 240.0
    assert journals.refresh_user()["my_tree_genetics_genomes"]["paper"] == "letter"
    with pytest.raises(ValueError, match="already have"):
        lib.add(library, "tree_genetics_genomes")


def test_a_library_older_prose_wrote_is_still_read(home):
    library = home / "old"
    (library / "journals").mkdir(parents=True)
    myjournals.save(MINE)
    myjournals.export("tree_genetics_genomes", str(library / "journals" / "tree_genetics_genomes.prosejournal"))
    myjournals.delete("tree_genetics_genomes")
    (library / "index.json").write_text(json.dumps({"format": 1, "journals": [
        {"id": "tree_genetics_genomes", "name": MINE["name"], "file": "journals/tree_genetics_genomes.prosejournal", "summary": "s", "needs": [], "added": "2026-11-01"}]}))
    assert [(j["name"], j["badge"], j["added"]) for j in lib.listing(str(library))] == [(MINE["name"], "Community", "2026-11-01")]
    assert lib.add(str(library), "tree_genetics_genomes")["key"] == "my_tree_genetics_genomes"


def test_what_a_library_cannot_do_is_said(home, monkeypatch):
    with pytest.raises(lib.LibraryError, match="folder isn't there"):
        lib.listing(str(home / "nowhere"))
    with pytest.raises(lib.LibraryError, match="secure address"):
        lib.listing("http://example.org/journals")
    myjournals.save(MINE)
    with pytest.raises(lib.LibraryError, match="only be read"):
        lib.share("https://example.org/journals", "tree_genetics_genomes")


def test_a_library_cannot_point_prose_at_other_files(home):
    library = str(home / "lib")
    os.makedirs(library)
    (home / "secret.prosejournal").write_text("x")
    with open(os.path.join(library, "index.json"), "w") as fh:
        json.dump({"format": 1, "journals": [{"id": "x", "name": "X", "file": "../secret.prosejournal"}]}, fh)
    with pytest.raises(lib.LibraryError, match="won't read"):
        lib.add(library, "x")
    with open(os.path.join(library, "index.json"), "w") as fh:
        fh.write("not json")
    with pytest.raises(lib.LibraryError, match="can't be read"):
        lib.listing(library)


@no_gh_on_windows
def test_a_github_library_goes_through_gh_and_says_when_it_cannot(home, monkeypatch, tmp_path):
    assert lib.kind_of(lib.DEFAULT) == "github" and "matthewwdavis/prose-journals" in lib.describe(lib.DEFAULT)
    index = json.dumps({"format": 1, "journals": [{"id": "a", "name": "A", "file": "journals/a.prosejournal"}]}).encode()
    _gh(tmp_path, monkeypatch, {"GET repos/o/r/contents/index.json": {"content": base64.b64encode(index).decode(), "sha": "abc"}})
    assert [j["id"] for j in lib.listing("github:o/r")] == ["a"]
    with pytest.raises(lib.LibraryError, match="file isn't there"):
        lib.add("github:o/r", "a")
    monkeypatch.setenv("LABAPP_GH", str(tmp_path / "no-such-gh"))
    with pytest.raises(lib.LibraryError, match="couldn't be run"):
        lib.listing("github:o/r")


SHARE = {"GET user": {"login": "alice"}, "GET repos/lab/journals": {"permissions": {"push": False}},
         "GET repos/lab/journals/pulls?state=open&per_page=100": [],
         "POST repos/lab/journals/forks": {}, "GET repos/alice/journals": {}, "POST repos/alice/journals/merge-upstream": {},
         "GET repos/alice/journals/git/ref/heads/main": {"object": {"sha": "abc"}}, "POST repos/alice/journals/git/refs": {},
         "PUT repos/alice/journals/contents/journals/tree_genetics_genomes.json": {},
         "POST repos/lab/journals/pulls": {"html_url": "https://github.com/lab/journals/pull/12"}}


@no_gh_on_windows
def test_share_opens_a_pull_request_when_you_cannot_change_the_library(home, monkeypatch, tmp_path):
    myjournals.save(MINE)
    folder = _gh(tmp_path, monkeypatch, SHARE)
    got = lib.share("github:lab/journals", "tree_genetics_genomes")
    assert got["pull_request"] == "https://github.com/lab/journals/pull/12" and got["updated"] is False
    calls = fakegh.calls(folder)
    assert [c["method"] for c in calls if c["method"] != "GET"] == ["POST", "POST", "POST", "PUT", "POST"]
    put = next(c for c in calls if c["method"] == "PUT")
    sent = json.loads(base64.b64decode(put["body"]["content"]))
    assert sent["name"] == MINE["name"] and sent["verified"]["status"] == "community"
    assert "csl_text" not in sent["references"]   # (a style from the CSL repository is named, not copied)
    pr = calls[-1]["body"]
    assert pr["title"] == f"Add {MINE['name']}" and pr["head"].startswith("alice:journal-tree_genetics_genomes-")
    # The dry run: the same reads, no writes
    folder = _gh(tmp_path, monkeypatch, SHARE)
    planned = lib.share("github:lab/journals", "tree_genetics_genomes", dry_run=True)["planned"]
    assert all(c["method"] == "GET" for c in fakegh.calls(folder)) and len(planned) == 4


@no_gh_on_windows
def test_share_writes_straight_in_where_you_can_change_the_library(home, monkeypatch, tmp_path):
    myjournals.save(MINE)
    folder = _gh(tmp_path, monkeypatch, {"GET repos/lab/own": {"permissions": {"push": True}},
                                         "PUT repos/lab/own/contents/journals/tree_genetics_genomes.json": {},
                                         "PUT repos/lab/own/contents/index.json": {}})
    got = lib.share("github:lab/own", "tree_genetics_genomes")
    assert "pull_request" not in got
    puts = [c["path"] for c in fakegh.calls(folder) if c["method"] == "PUT"]
    assert puts == ["repos/lab/own/contents/journals/tree_genetics_genomes.json", "repos/lab/own/contents/index.json"]


def test_find_a_journal_by_name_issn_or_alias_across_prose_your_own_and_the_library(home, library):
    lib.refresh(library)
    got = lib.find(library, "1614-2942")
    assert [(r["name"], r["where"], r["badge"], r["key"]) for r in got] == [("Tree Genetics & Genomes", "library", "Community", None)]
    assert lib.find(library, "0028 0836")[0]["key"] == "nature"
    assert lib.find(library, "Mol Biol Evol")[0]["key"] == "mbe"
    myjournals.save({**MINE, "name": "Tree Lab Journal"})
    names = [(r["name"], r["where"]) for r in lib.find(library, "tree")]
    assert names == [("Tree Lab Journal", "mine"), ("Tree Genetics & Genomes", "library")]
    assert lib.find(library, "tree")[0]["key"] == "my_tree_lab_journal"


def test_a_library_journal_is_fetched_on_first_use_and_listed_from_the_library(home, library, tmp_path):
    lib.refresh(library)
    got = lib.use(library, "tree_genetics_genomes")
    assert got["key"] == "tree_genetics_genomes" and got["version"] == "1.0.0" and got["badge"] == "Community"
    assert got["notes"] and "reference style" in got["notes"][0]   # (offline here: the style comes later)
    j = journals.JOURNALS["tree_genetics_genomes"]
    assert j["publisher"] == lib.FROM_LIBRARY and j["label"] == "Fig." and j["figure_widths_mm"] == {"single column": 84.0, "double column": 174.0}
    pub = journals.public()["tree_genetics_genomes"]
    assert pub["library"] is True and pub["verified"] == "community" and pub["library_version"] == "1.0.0" and pub["user"] is False
    assert os.path.isfile(os.path.join(lib.cache(), "journals", "tree_genetics_genomes@1.0.0.json"))
    assert lib.find(library, "tree")[0]["where"] == "fetched"
    # Offline for good: the library gone, it's still listed and used
    os.rename(library, str(tmp_path / "unplugged"))
    journals.refresh_user()
    assert "tree_genetics_genomes" in journals.JOURNALS
    assert lib.resolve_document(library, "tree_genetics_genomes", "1.0.0")["key"] == "tree_genetics_genomes"


def test_offline_the_first_time_is_said_and_a_document_keeps_its_journal(home, tmp_path):
    nowhere = str(tmp_path / "unplugged drive")
    with pytest.raises(lib.OfflineError, match="needs a connection the first time"):
        lib.use(nowhere, "tree_genetics_genomes")
    got = lib.resolve_document(nowhere, "tree_genetics_genomes", "1.0.0", online=False)
    assert got["key"] is None and "when you're online" in got["missing"]


def test_a_document_keeps_its_journals_major_version_until_updated(home, library):
    assert lib.use(library, "tree_genetics_genomes")["version"] == "1.0.0"
    fakelibrary.add(library, {**TREE, "version": "2.0.0", "captions": {"label": "Figure", "bar": False}})
    assert lib.refresh(library, force=True)["updated"] == ["tree_genetics_genomes"]
    journals.refresh_user()
    assert journals.JOURNALS["tree_genetics_genomes"]["label"] == "Figure"            # (new documents: 2.0.0)
    assert journals.JOURNALS["tree_genetics_genomes@1"]["label"] == "Fig."            # (kept for the ones written with 1)
    doc = lib.resolve_document(library, "tree_genetics_genomes", "1.0.0")
    assert doc == {"key": "tree_genetics_genomes@1", "version": "1.0.0", "update": "2.0.0", "missing": None}
    assert journals.public()["tree_genetics_genomes@1"]["name"] == "Tree Genetics & Genomes (version 1)"


def test_the_api_finds_and_uses_a_library_journal(home, library, monkeypatch):
    import prose.app.api
    api = prose.app.api.Api()
    monkeypatch.setattr(api, "_library", lambda: library)
    found = api.find_journals("Tree Genet Genomes", True)
    assert found["offline"] is False and found["results"][0]["id"] == "tree_genetics_genomes"
    got = api.use_library_journal("tree_genetics_genomes")
    assert got["key"] == "tree_genetics_genomes" and got["journals"]["tree_genetics_genomes"]["library"] is True
    assert api.document_journal("tree_genetics_genomes", "1.0.0")["key"] == "tree_genetics_genomes"
    monkeypatch.setattr(api, "_library", lambda: "github:matthewwdavis/prose-journals")
    assert api.find_journals("nature", True)["offline"] is True   # (tests and scratch homes never read GitHub)
