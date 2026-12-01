"""Help ▸ Report a Problem: the log (what prose prints, with the time; started again past its size),
and the report ZIP laid out as mosaic's: report.json, log.txt, README.txt. Nothing of the documents
goes in: the home folder is written ~, paths to your files and names in curly quotes are taken out,
and of the settings only the switches and choices."""
import io
import json
import os
import sys
import zipfile

import pytest


@pytest.fixture()
def diag(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.diagnostics
    importlib.reload(prose.diagnostics)
    d = prose.diagnostics
    out, err = sys.stdout, sys.stderr
    yield d
    sys.stdout, sys.stderr = out, err
    d.d.log = None


def test_log_lines_timed_and_rolled(diag, monkeypatch):
    path = diag.start_log()
    assert path == diag.log_path() and os.path.isfile(path)
    print("Couldn't keep a version: disk full", file=sys.stderr, flush=True)
    diag.note("editor: TypeError: x is undefined (editor.js:12)")
    text = open(path, encoding="utf-8").read()
    assert "--- prose" in text and "disk full" in text and "editor: TypeError" in text
    assert all(line[:4].isdigit() and line[10] == " " for line in text.splitlines()), "each line starts with its time"
    monkeypatch.setattr(diag.d, "log_bytes", 10)
    diag.note("one more")
    assert os.path.isfile(path + ".1"), "started again past its size, the old one kept"


def test_report_holds_no_documents(diag, tmp_path):
    diag.start_log()
    home = os.path.expanduser("~")
    print(f"Couldn't open '{home}/Projects/Secret Study/draft v3.prose': damaged", file=sys.stderr, flush=True)
    print(f"Saving {home}/Papers/aim1.docx failed; “Grafting results” couldn't be read", file=sys.stderr, flush=True)
    print(f"pandoc at {sys.prefix}/bin/pandoc", file=sys.stderr, flush=True)
    prefs = {"user_name": "Ana Lopez", "letterhead": {"name": "Ana Lopez", "email": "ana@example.edu"}, "recent": [f"{home}/a.prose"],
             "bib_files": [f"{home}/refs.bib"], "paperpile_url": "https://paperpile.com/x", "italicLearned": ["sfl1"],
             "last_journal": "nature", "spelling": True, "view": {"layout": "print", "zoom": 1.25, "comments": True},
             "grammar": {"live": True, "dialect": "British", "exchanges": [["SFL1", "SFL-1"]]}}
    path = diag.report(str(tmp_path / "out"), prefs, {"window": "app"}, notes="It froze when I pasted.")
    assert os.path.basename(path).startswith("prose-report-") and path.endswith(".zip")
    z = zipfile.ZipFile(path)
    assert sorted(z.namelist()) == ["README.txt", "log.txt", "report.json"]
    info = json.loads(z.read("report.json"))
    assert info["app"] == "prose" and info["format"] == 1 and info["notes"] == "It froze when I pasted."
    assert set(info["system"]) >= {"platform", "os", "machine", "python"} and set(info["tools"]) == {"pandoc", "typst", "tectonic", "java", "mosaic"}
    s = info["settings"]
    assert s["last_journal"] == "nature" and s["spelling"] is True and s["view"] == {"layout": "print", "zoom": 1.25, "comments": True}
    assert s["grammar"] == {"live": True, "dialect": "British"}, "the switches, not the word lists"
    assert set(s["(not included)"]) == {"user_name", "letterhead", "recent", "bib_files", "paperpile_url", "italicLearned"}
    everything = z.read("report.json").decode() + z.read("log.txt").decode()
    for private in ("Ana Lopez", "ana@example.edu", "Secret Study", "draft v3", "aim1", "Grafting results", "Papers", home):
        assert private not in everything, private
    log = z.read("log.txt").decode()
    assert "'(a .prose file)'" in log and "(a .docx file)" in log and "“(a name)”" in log
    assert "/bin/pandoc" in log, "prose's own environment kept: it says how prose is installed"
    assert "None of your documents" in z.read("README.txt").decode()
