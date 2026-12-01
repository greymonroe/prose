"""Check Thoroughly's LanguageTool: installed into prose's folder (downloads stubbed here), each
paragraph's issues placed back in it from batched requests, rules turned off left out, and the
server stopped once idle. A stand-in server answers as LanguageTool's /v2/check does."""
import io
import json
import os
import subprocess
import sys
import tarfile
import threading
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from prose import constants, languagetool


class StandIn(BaseHTTPRequestHandler):
    """'a example' (EN_A_VS_AN, grammar) and 'the the' (ENGLISH_WORD_REPEAT_RULE, style)."""
    requests: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._json([{"name": "English", "code": "en"}])

    def do_POST(self):
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        text = form["text"][0]
        off = form.get("disabledRules", [""])[0].split(",")
        StandIn.requests.append({k: v[0] for k, v in form.items()})
        matches = []
        for needle, rule, issue in (("a example", "EN_A_VS_AN", "grammar"), ("the the", "ENGLISH_WORD_REPEAT_RULE", "duplication")):
            if rule in off:
                continue
            i = text.find(needle)
            while i >= 0:
                matches.append({"offset": i, "length": len(needle), "message": f"{rule} here", "replacements": [{"value": "an example"}],
                                "rule": {"id": rule, "description": rule.title(), "issueType": issue, "category": {"id": "GRAMMAR", "name": "Grammar"}}})
                i = text.find(needle, i + 1)
        self._json({"matches": matches})

    def _json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Progress:
    cancelled = False
    proc = None

    def begin(self, *a):
        pass

    def part(self, *a, **k):
        pass

    def check(self):
        pass


@pytest.fixture()
def standin(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    StandIn.requests = []
    monkeypatch.setattr(languagetool.SERVER, "url", f"http://127.0.0.1:{server.server_port}")
    yield server
    server.shutdown()


def test_each_paragraphs_issues_from_batched_requests(standin, monkeypatch):
    monkeypatch.setattr(languagetool, "CHUNK", 40)   # (three requests for these)
    texts = ["This is a example.", "Nothing to see.", "We saw the the tree and a example."]
    res = languagetool.check(texts, "en-GB", [], ["TYPOS"], Progress())
    got = [[(t[m["offset"]:m["offset"] + m["length"]], m["rule"]) for m in r] for t, r in zip(texts, res["results"])]
    assert got == [[("a example", "EN_A_VS_AN")], [], [("a example", "EN_A_VS_AN"), ("the the", "ENGLISH_WORD_REPEAT_RULE")]]
    assert len(StandIn.requests) >= 2 and all(r["level"] == "picky" and r["language"] == "en-GB" for r in StandIn.requests)
    assert StandIn.requests[0]["disabledCategories"] == "TYPOS"
    # A rule turned off isn't asked for
    res = languagetool.check(texts, "en-US", ["ENGLISH_WORD_REPEAT_RULE"], [], Progress())
    assert [m["rule"] for m in res["results"][2]] == ["EN_A_VS_AN"]


def test_install_into_prose_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(constants, "SETTINGS_DIR", str(tmp_path / "home"))
    src = tmp_path / "downloads"
    src.mkdir()
    jre = src / "jre.tar.gz"
    with tarfile.open(jre, "w:gz") as tf:
        data = b"#!/bin/sh\necho java\n"
        info = tarfile.TarInfo(f"jdk-17.0.21+9-jre/Contents/Home/bin/{languagetool.JAVA_EXE}")
        info.size, info.mode = len(data), 0o755
        tf.addfile(info, io.BytesIO(data))
    lt = src / "lt.zip"
    with zipfile.ZipFile(lt, "w") as zf:
        zf.writestr("LanguageTool-6.6/languagetool-server.jar", b"jar")
        zf.writestr("LanguageTool-6.6/README.md", b"readme")
    ngrams = src / "ngrams.zip"
    with zipfile.ZipFile(ngrams, "w") as zf:
        zf.writestr("en/1grams/x", b"1")

    sums = {}

    def fake_download(url, dest, progress, label, lo, hi, sha256=None):
        source = {languagetool.LT_URL: lt, languagetool.NGRAM_URL: ngrams}.get(url, jre)
        sums[url] = sha256
        with open(source, "rb") as a, open(dest, "wb") as b:
            b.write(a.read())
    monkeypatch.setattr(languagetool, "_download", fake_download)

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(languagetool.urllib.request, "urlopen", lambda *a, **k: Resp(json.dumps([{"binary": {"package": {"link": "x", "checksum": None}}}]).encode()))
    assert languagetool.status()["installed"] is False
    st = languagetool.install(Progress())
    assert st["installed"] and not st["ngrams"]
    java = languagetool._java()
    assert java.replace(os.sep, "/").endswith(f"Contents/Home/bin/{languagetool.JAVA_EXE}") and os.access(java, os.X_OK), "Java can run"
    assert sorted(os.listdir(languagetool.folder())) == ["LanguageTool-6.6", "jre"], "nothing half-unpacked left"
    assert languagetool.LT_URL.endswith(f"LanguageTool-{languagetool.LT_VERSION}.zip") and sums[languagetool.LT_URL] == languagetool.LT_SHA256, \
        "a fixed release, checked against its checksum"
    # (the n-gram data asks for 26 GB free, more than a test machine may have: here it has it)
    real_usage = languagetool.shutil.disk_usage
    monkeypatch.setattr(languagetool.shutil, "disk_usage", lambda p: real_usage(p)._replace(free=100e9))
    assert languagetool.install(Progress(), ngrams=True)["ngrams"]
    assert "ngrams-en.zip" not in os.listdir(languagetool.folder())


def test_java_for_each_system(tmp_path, monkeypatch):
    """Adoptium's names for each computer; Windows' Java a .zip with java.exe in it; Windows on ARM,
    which Temurin 17 doesn't build for, given the x64 one."""
    assert languagetool.system("darwin", "arm64") == ("mac", "aarch64")
    assert languagetool.system("darwin", "x86_64") == ("mac", "x64")
    assert languagetool.system("win32", "AMD64") == ("windows", "x64")
    assert languagetool.system("win32", "ARM64") == ("windows", "aarch64")
    assert languagetool.system("linux", "aarch64") == ("linux", "aarch64")
    assert languagetool.system("linux", "x86_64") == ("linux", "x64")
    monkeypatch.setattr(constants, "SETTINGS_DIR", str(tmp_path / "home"))
    monkeypatch.setattr(languagetool, "JAVA_EXE", "java.exe")
    monkeypatch.setattr(languagetool, "system", lambda: ("windows", "aarch64"))
    src = tmp_path / "downloads"
    src.mkdir()
    jre = src / "OpenJDK17U-jre_x64_windows_hotspot_17.0.13_11.zip"
    with zipfile.ZipFile(jre, "w") as zf:
        zf.writestr("jdk-17.0.13+11-jre/bin/java.exe", b"MZ")
    lt = src / "lt.zip"
    with zipfile.ZipFile(lt, "w") as zf:
        zf.writestr("LanguageTool-6.6/languagetool-server.jar", b"jar")
    asked = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, **k):
        asked.append(req.full_url)
        if "architecture=aarch64" in req.full_url:
            return Resp(b"[]")
        return Resp(json.dumps([{"binary": {"package": {"link": "https://example.org/" + jre.name, "name": jre.name, "checksum": None}}}]).encode())
    monkeypatch.setattr(languagetool.urllib.request, "urlopen", urlopen)

    def fake_download(url, dest, progress, label, lo, hi, sha256=None):
        with open(lt if url == languagetool.LT_URL else jre, "rb") as a, open(dest, "wb") as b:
            b.write(a.read())
    monkeypatch.setattr(languagetool, "_download", fake_download)
    assert languagetool.install(Progress())["installed"]
    assert [("os=windows" in u, "architecture=aarch64" in u) for u in asked] == [(True, True), (True, False)], "ARM asked first, then x64"
    assert languagetool._java().endswith(os.path.join("bin", "java.exe"))
    assert sorted(os.listdir(languagetool.folder())) == ["LanguageTool-6.6", "jre"]


def test_stopped_when_idle(monkeypatch):
    server = languagetool.Server()
    server.url = None
    server.proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])   # (Windows has no sleep)
    monkeypatch.setattr(languagetool, "IDLE", 0.2)
    assert server.running()
    server.touch()
    time.sleep(0.8)
    assert not server.running() and server.proc is None
