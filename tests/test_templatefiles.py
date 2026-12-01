"""Publishers' LaTeX files prose may use but not hand out (prose/templatefiles.py): not in prose's
own folder; taken the first time from the publisher's package (a zip, a folder or the file), kept
in the settings folder, and used by the LaTeX export from then on."""
import hashlib
import json
import os
import zipfile

import pytest

from prose import pandoc_io, templatefiles as tf


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_TEMPLATES", str(tmp_path / "store"))
    return tmp_path / "store"


def test_prose_holds_none_of_the_publishers_own_files():
    for key, names in (("new_phytologist", ("USG.cls", "WileyNJD-Harvard.bst")), ("plant_journal", ("USG.cls", "WileyNJD-Harvard.bst")),
                       ("cell", ("numbered.bst",)), ("molecular_plant", ("molecular_plant.bst", "numbered.bst"))):
        spec = tf.spec_of(key)
        for name in names:
            assert not os.path.exists(pandoc_io.template(key, name)), f"{key}/{name} is back in prose"
            assert name not in spec["files"]
        assert spec["fetch"]["page"].startswith("https://") and spec["fetch"]["files"]
    assert tf.spec_of("cell")["fetch"].get("url") is None            # (cell.com refuses programs: chosen by hand)
    assert tf.spec_of("new_phytologist")["fetch"]["url"].startswith("https://authors.wiley.com/")
    assert tf.status("nature") == {"needs": False, "missing": [], "optional_missing": [], "notes": []}


def package(tmp_path, files: dict) -> str:
    path = str(tmp_path / "package.zip")
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return path


def test_files_are_taken_from_a_package_by_name_and_kept(store, tmp_path):
    st = tf.status("new_phytologist")
    assert st["missing"] == ["USG.cls", "wileyNJD-Chicago.bst"] and st["can_download"] and st["publisher"] == "Wiley"
    assert [o["name"] for o in st["optional_missing"]] == ["WileyNJD-Harvard.bst"] and "Chicago" in st["optional_missing"][0]["note"]
    with pytest.raises(tf.TemplateFilesNeeded, match="USG.cls"):
        tf.files_for("new_phytologist")
    got = tf.install_from("new_phytologist", package(tmp_path, {
        "Optimal-Design-layout/USG.cls": b"class", "Optimal-Design-layout/wileyNJD-Chicago.bst": b"chicago",
        "Optimal-Design-layout/natbib.sty": b"not wanted", "../outside.cls": b"x", "readme.txt": b"hello"}))
    assert sorted(got["installed"]) == ["USG.cls", "wileyNJD-Chicago.bst"] and got["missing"] == []
    # (not Wiley's bytes: each said to differ, and the Chicago style left without prose's correction)
    assert [n.split(" ")[0] for n in got["notes"] if "differs from the copies prose was made with" in n] == ["USG.cls", "wileyNJD-Chicago.bst"]
    assert len(got["notes"]) == 3 and "isn't a copy prose's correction was made for" in got["notes"][2]
    assert sorted(os.listdir(store / "wiley")) == ["USG.cls", "installed.json", "wileyNJD-Chicago.bst"]
    assert not (tmp_path / "outside.cls").exists()
    assert tf.status("plant_journal")["missing"] == []                 # (The Plant Journal uses the same files)
    assert [n for n, _ in tf.files_for("new_phytologist")] == ["USG.cls", "wileyNJD-Chicago.bst"]
    assert tf.variables("new_phytologist") == {"harvard": False}
    tf.install_from("new_phytologist", package(tmp_path, {"old/wileynjd-harvard.BST": b"harvard"}))   # (the earlier package)
    assert tf.variables("new_phytologist") == {"harvard": True} and (store / "wiley" / "WileyNJD-Harvard.bst").read_bytes() == b"harvard"
    assert "WileyNJD-Harvard.bst" in [n for n, _ in tf.files_for("plant_journal")]


def test_a_package_without_the_files_says_so(store, tmp_path):
    with pytest.raises(ValueError, match="None of the files prose needs"):
        tf.install_from("cell", package(tmp_path, {"template/cell.tex": b"x"}))
    with pytest.raises(ValueError, match="download it\\s+in your browser|Download it in your browser|doesn't let programs"):
        tf.download("cell")
    assert tf.status("cell")["missing"] == ["numbered.bst"]


def test_molecular_plants_style_is_made_here_from_cell_presss_file_and_proses_changes(store, tmp_path):
    edits = json.load(open(pandoc_io.template("molecular_plant", "molecular_plant.edits.json")))
    assert tf.status("molecular_plant")["missing"] == ["numbered.bst"]   # (its own style is made once that one is here)
    # A stand-in for Cell Press's file: as many lines as the real one has, so the changes land
    longest = max(e[1] for e in edits["edits"])
    base = "\n".join(f"line {i}" for i in range(longest + 5))
    src = tmp_path / "numbered.bst"
    src.write_text(base)
    got = tf.install_from("molecular_plant", str(src))
    assert got["installed"] == ["numbered.bst"]
    # (not Cell Press's own bytes: prose's changes aren't applied to a file they weren't made on)
    assert got["missing"] == ["molecular_plant.bst"] and any("wasn't made" in n for n in got["notes"])
    # With the base the changes were made on (here: said to be), they apply
    spec = dict(edits, base_sha256=hashlib.sha256(base.encode()).hexdigest())
    made = tf._edits_apply(base.split("\n"), spec["edits"])
    assert len(made) == len(base.split("\n")) + sum(len(e[2]) - (e[1] - e[0]) for e in edits["edits"])
    assert any("prose" in line for e in edits["edits"] for line in e[2])   # (the lines kept in prose are prose's own)


REAL = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "prose", "templates")


@pytest.mark.skipif(not os.path.isfile(os.path.join(REAL, "cell_press", "numbered.bst")), reason="Cell Press's file isn't on this computer")
def test_with_cell_presss_own_file_the_style_made_is_the_one_prose_had(store, tmp_path):
    got = tf.install_from("molecular_plant", os.path.join(REAL, "cell_press", "numbered.bst"))
    assert got["missing"] == [] and got["notes"] == []
    edits = json.load(open(pandoc_io.template("molecular_plant", "molecular_plant.edits.json")))
    assert hashlib.sha256((store / "cell_press" / "molecular_plant.bst").read_bytes()).hexdigest() == edits["result_sha256"]


def test_wileys_wrappers_take_its_2026_class_which_wants_a_doi():
    """Wiley's USG.cls as Wiley's site gives it in November 2026 sets the first page's footer with
    \\thearticledoi (from \\articledoi{…}) and stops LaTeX when a manuscript has none."""
    for key in ("plant_journal", "new_phytologist"):
        wrap = open(pandoc_io.template(key, "journal.latex"), encoding="utf-8").read()
        assert wrap.index("\\providecommand{\\thearticledoi}{}") < wrap.index("\\maketitle")


# Two versions of a publisher's package, and prose's corrections ---------------------------------------

def _two_versions(tmp_path, monkeypatch):
    """A stand-in for Wiley's package in two versions (Wiley revised its package on 18 Nov 2026), with
    a correction prose makes to each version's reference style, as the Wiley journal files have."""
    old = {"USG.cls": b"class 13 Nov\n", "wileyNJD-Chicago.bst": b"ENTRY\n  { label }\nFUNCTION {reverse.pass}\n{ x\n}\n"}
    new = {"USG.cls": b"class 18 Nov\n", "wileyNJD-Chicago.bst": b"ENTRY\n  { label }\nFUNCTION {reverse.pass}\n{ x y\n}\n"}
    fixes = []
    for version in (new, old):
        base, fixed = tmp_path / "base.bst", tmp_path / "fixed.bst"
        base.write_bytes(version["wileyNJD-Chicago.bst"])
        fixed.write_bytes(version["wileyNJD-Chicago.bst"].replace(b"{ x", b"  year 'sort.year :=   % prose: the year\n{ x"))
        e = tf.make_edits(str(base), str(fixed))
        fixes.append({"file": "wileyNJD-Chicago.bst", "from": e["base_sha256"], "to": e["result_sha256"], "edits": e["edits"],
                      "why": "the year"})
    sha = lambda b: hashlib.sha256(b).hexdigest()   # noqa: E731
    fetch = {**tf.spec_of("plant_journal")["fetch"], "files": {n: sha(b) for n, b in new.items()},
             "earlier": [{"date": "2026-11-13", "files": {n: sha(b) for n, b in old.items()}}], "corrections": fixes}
    monkeypatch.setattr(tf, "spec_of", lambda key: {"fetch": fetch})
    return old, new, fetch


def _folder_of(tmp_path, name: str, files: dict) -> str:
    d = tmp_path / name
    d.mkdir()
    for n, b in files.items():
        (d / n).write_bytes(b)
    return str(d)


def test_either_version_of_the_publishers_package_is_taken_and_its_style_corrected(store, tmp_path, monkeypatch):
    old, new, fetch = _two_versions(tmp_path, monkeypatch)
    for tag, version in (("old", old), ("new", new)):
        got = tf.install_from("plant_journal", _folder_of(tmp_path, tag, version))
        assert sorted(got["installed"]) == ["USG.cls", "wileyNJD-Chicago.bst"] and got["missing"] == []
        # (no "differs" note: both versions are copies prose knows)
        assert not [n for n in got["notes"] if "differs" in n]
        assert [n for n in got["notes"] if n.startswith("prose corrected wileyNJD-Chicago.bst")]
        kept = (store / "wiley" / "wileyNJD-Chicago.bst").read_bytes()
        fix = next(c for c in fetch["corrections"] if c["from"] == hashlib.sha256(version["wileyNJD-Chicago.bst"]).hexdigest())
        assert hashlib.sha256(kept).hexdigest() == fix["to"] and b"% prose: the year" in kept
        assert (store / "wiley" / "USG.cls").read_bytes() == version["USG.cls"]   # (no correction: as the publisher gave it)
        assert hashlib.sha256(kept).hexdigest() in tf.known(fetch)["wileyNJD-Chicago.bst"]


def test_the_correction_is_made_once_however_often_it_is_asked_for(store, tmp_path, monkeypatch):
    old, new, fetch = _two_versions(tmp_path, monkeypatch)
    once, said = tf.correct(fetch, "wileyNJD-Chicago.bst", new["wileyNJD-Chicago.bst"])
    assert once != new["wileyNJD-Chicago.bst"] and said.startswith("prose corrected")
    twice, said = tf.correct(fetch, "wileyNJD-Chicago.bst", once)
    assert twice == once and said is None
    assert tf.correct(fetch, "USG.cls", new["USG.cls"]) == (new["USG.cls"], None)   # (a file without a correction)
    # Installed again from its own corrected copy: kept as it is, and nothing said about it
    tf.install_from("plant_journal", _folder_of(tmp_path, "new", new))
    kept = (store / "wiley" / "wileyNJD-Chicago.bst").read_bytes()
    got = tf.install_from("plant_journal", str(store / "wiley" / "wileyNJD-Chicago.bst"))
    assert got["notes"] == [] and (store / "wiley" / "wileyNJD-Chicago.bst").read_bytes() == kept == once


def test_a_copy_installed_before_the_correction_is_corrected_in_the_latex_package_only(store, tmp_path, monkeypatch):
    old, new, fetch = _two_versions(tmp_path, monkeypatch)
    (store / "wiley").mkdir(parents=True)
    for n, b in old.items():   # (as an earlier prose kept them: uncorrected)
        (store / "wiley" / n).write_bytes(b)
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    assert sorted(tf.copy_files("plant_journal", str(pkg))) == ["USG.cls", "wileyNJD-Chicago.bst"]
    assert b"% prose: the year" in (pkg / "wileyNJD-Chicago.bst").read_bytes()
    assert (store / "wiley" / "wileyNJD-Chicago.bst").read_bytes() == old["wileyNJD-Chicago.bst"]   # (the kept copy untouched)


def test_a_file_that_is_neither_version_is_not_corrected_and_said_so(store, tmp_path, monkeypatch):
    old, new, fetch = _two_versions(tmp_path, monkeypatch)
    wrong = b"ENTRY\n  { label }\nFUNCTION {reverse.pass}\n{ x\n}\n% someone else's change\n"
    got = tf.install_from("plant_journal", _folder_of(tmp_path, "wrong", {**new, "wileyNJD-Chicago.bst": wrong}))
    assert any("wileyNJD-Chicago.bst differs from the copies prose was made with" in n for n in got["notes"])
    assert any("isn't a copy prose's correction was made for" in n for n in got["notes"])
    # (prose's lines aren't put into a file they weren't written for; it's used as the publisher gave it)
    assert (store / "wiley" / "wileyNJD-Chicago.bst").read_bytes() == wrong
    assert hashlib.sha256(wrong).hexdigest() not in tf.known(fetch)["wileyNJD-Chicago.bst"]
    assert tf.correct(fetch, "wileyNJD-Chicago.bst", wrong)[0] == wrong


def test_wileys_journal_files_take_both_of_its_packages_and_correct_each_chicago_style():
    from prose._labapp import journalfile
    for key in ("plant_journal", "new_phytologist"):
        fetch = tf.spec_of(key)["fetch"]
        copies = tf.known(fetch)
        assert len(copies["USG.cls"]) == 2                                     # (13 and 18 Nov 2026)
        assert len(copies["wileyNJD-Chicago.bst"]) == 4                        # (both, and each corrected)
        fixes = fetch["corrections"]
        assert sorted(c["from"] for c in fixes) == sorted([fetch["files"]["wileyNJD-Chicago.bst"],
                                                            fetch["earlier"][0]["files"]["wileyNJD-Chicago.bst"]])
        for c in fixes:   # (prose's lines only: each one it puts there says so, or is a word of BibTeX)
            assert any("% prose:" in line for e in c["edits"] for line in e[2])
        assert journalfile.validate(json.load(open(os.path.join(os.path.dirname(journalfile.__file__), "builtin_journals",
                                                                  f"{key}.json"), encoding="utf-8")))[0] == []


@pytest.mark.skipif(not os.path.isfile(os.path.join(REAL, "wiley", "wileyNJD-Chicago.bst")), reason="Wiley's files aren't on this computer")
def test_with_wileys_own_files_the_corrected_style_is_the_one_prose_made(store, tmp_path):
    """Wiley's files as this computer has them (read only): taken, and the Chicago style corrected
    to exactly the copy the journal file names."""
    got = tf.install_from("plant_journal", os.path.join(REAL, "wiley"))
    assert not [n for n in got["notes"] if "differs" in n or "isn't a copy" in n]
    kept = hashlib.sha256((store / "wiley" / "wileyNJD-Chicago.bst").read_bytes()).hexdigest()
    assert kept in [c["to"] for c in tf.spec_of("plant_journal")["fetch"]["corrections"]]
