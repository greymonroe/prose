"""Co-authors: a Word file stamped with the version it was made from (Review ▸ Combine compares with
it); Google Docs through the Drive API, against a stand-in for Google: the sign-in (PKCE, a code back
to a port on this Mac), the upload as a Google Doc, the Word file fetched back."""
import http.server
import json
import os
import sys
import threading
import urllib.parse
import urllib.request

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.gdrive
    importlib.reload(prose.gdrive)
    return tmp_path


def test_word_stamp(tmp_path):
    from prose import exporting, pandoc_io
    path = str(tmp_path / "a.docx")
    pandoc_io.run(["-f", "markdown", "-o", path], "Some text.")
    assert exporting.word_stamp_of(path) is None
    exporting.word_stamp(path, "doc123/20261114-101500-000")
    assert exporting.word_stamp_of(path) == "doc123/20261114-101500-000"
    exporting.word_stamp(path, "doc123/second")
    assert exporting.word_stamp_of(path) == "doc123/second", "stamped again: the new one"
    back = pandoc_io.run(["-f", "docx", "-t", "plain", path], "").decode()
    assert "Some text." in back, "still a Word file pandoc reads"


class Fake(http.server.BaseHTTPRequestHandler):
    """Google, as far as prose talks to it."""
    seen = []

    def _json(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):   # noqa: N802
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(n)
        Fake.seen.append(("POST", self.path, self.headers.get("Authorization"), data))
        if self.path.startswith("/token"):
            fields = urllib.parse.parse_qs(data.decode())
            if fields.get("grant_type") == ["authorization_code"]:
                assert fields["code"] == ["the-code"] and fields["code_verifier"][0]
                return self._json({"access_token": "tok-1", "refresh_token": "ref-1", "expires_in": 3600})
            return self._json({"access_token": "tok-2", "expires_in": 3600})
        if self.path.startswith("/upload/drive/v3/files"):
            assert b'"mimeType": "application/vnd.google-apps.document"' in data and b"wordprocessingml" in data
            return self._json({"id": "FILE1", "name": "Leaf area", "webViewLink": "https://docs.google.com/document/d/FILE1/edit"})
        self._json({}, 404)

    def do_GET(self):   # noqa: N802
        Fake.seen.append(("GET", self.path, self.headers.get("Authorization"), b""))
        if self.path.startswith("/oauth2/v3/userinfo"):
            return self._json({"email": "someone@example.org"})
        if self.path.startswith("/drive/v3/files/FILE1/export"):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"PK-docx-bytes")
            return
        if self.path.startswith("/drive/v3/files/FILE1"):
            return self._json({"name": "Leaf area", "modifiedTime": "2026-11-15T10:00:00Z", "lastModifyingUser": {"displayName": "Nora"}})
        self._json({}, 404)

    def log_message(self, *a):
        pass


@pytest.fixture()
def google(monkeypatch, home):
    from prose import gdrive
    server = http.server.HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(gdrive, "API", base)
    monkeypatch.setattr(gdrive, "TOKEN_URL", base + "/token")
    monkeypatch.setattr(gdrive, "AUTH_URL", base + "/auth")
    Fake.seen = []
    yield gdrive
    server.shutdown()


def test_google_sign_in_send_and_fetch(google, tmp_path):
    gd = google
    assert gd.status() == {"client": False, "signed_in": False, "email": None}
    with pytest.raises(gd.GoogleError):
        gd.set_client('{"installed": {"client_id": "x"}}')
    gd.set_client(json.dumps({"installed": {"client_id": "cid.apps.googleusercontent.com", "client_secret": "sec"}}))
    assert gd.status()["client"]

    # The browser: Google's page asks, then sends the code back to prose's port
    def browser(url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        assert q["code_challenge_method"] == ["S256"] and q["scope"][0].startswith(gd.SCOPE)
        back = f"{q['redirect_uri'][0]}/?code=the-code&state={q['state'][0]}"
        threading.Thread(target=lambda: urllib.request.urlopen(back, timeout=10).read(), daemon=True).start()

    st = gd.sign_in(timeout=20, open_browser=browser)
    assert st["signed_in"] and st["email"] == "someone@example.org"
    token = os.path.join(gd._dir(), "token.json")
    # (Windows files have no Unix permissions: its own folder in the account's AppData keeps it the account's)
    assert os.name == "nt" or oct(os.stat(token).st_mode & 0o777) == "0o600", "readable only by you"

    docx = tmp_path / "a.docx"
    docx.write_bytes(b"PK\x03\x04 a word file")
    sent = gd.upload_docx(str(docx), "Leaf area")
    assert sent == {"id": "FILE1", "name": "Leaf area", "link": "https://docs.google.com/document/d/FILE1/edit"}
    assert any(s[0] == "POST" and s[1].startswith("/upload/") and s[2] == "Bearer tok-1" for s in Fake.seen)
    back = gd.fetch_docx("FILE1", str(tmp_path / "back.docx"))
    assert back["by"] == "Nora" and (tmp_path / "back.docx").read_bytes() == b"PK-docx-bytes"
    assert gd.sign_out()["signed_in"] is False


def test_comment_threads_go_to_word_and_back(home):
    """A thread with replies goes to Word as Word keeps one: each reply a comment of its own on the
    same words, tied to the first (commentsExtended.xml), and a resolved thread marked done; Import
    Word Document brings it back as the same thread, resolved."""
    import zipfile

    from prose import exporting, pandoc_io, paperpile, wordimport
    start = lambda wid, who, when, text, **kv: {"t": "Span", "c": [["", ["comment-start"], [["comment-id", "c9"], ["id", wid], ["author", who], ["date", when],   # noqa: E731
                                                                         *[[k.replace("_", "-"), v] for k, v in kv.items()]]], [{"t": "Str", "c": text}]]}
    end = lambda wid: {"t": "Span", "c": [["", ["comment-end"], [["comment-id", "c9"], ["id", wid]]], []]}   # noqa: E731
    # (as the editor writes a resolved thread of three: pandoc.js's commentMarker)
    para = [start("0", "Ana", "2026-11-01T09:00:00Z", "Which trees?", resolved="true"),
            start("1", "Ben", "2026-11-01T10:00:00Z", "The grafted ones.", reply_to="0", resolved="true"),
            start("2", "Ana", "2026-11-01T11:00:00Z", "Thanks.", reply_to="0", resolved="true"),
            {"t": "Str", "c": "Roots"}, end("2"), end("1"), end("0"), {"t": "Space"}, {"t": "Str", "c": "spread."}]
    doc = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [{"t": "Para", "c": para}]}
    out = str(home / "threads.docx")
    links = exporting.word_comment_ids(doc)
    assert links == {"0": (None, True), "1": ("0", True), "2": ("0", True)}
    assert all(set(dict(s["c"][0][2])) <= {"id", "author", "date"} for s in para if s["t"] == "Span"), "only what Word's comments have"
    pandoc_io.json_to_docx(doc, out, "nature")
    exporting.word_comment_threads(out, links)
    z = zipfile.ZipFile(out)
    assert "word/commentsExtended.xml" in z.namelist()
    assert "commentsExtended+xml" in z.read("[Content_Types].xml").decode()
    assert "commentsExtended.xml" in z.read("word/_rels/document.xml.rels").decode()
    parents, done = wordimport.comment_parents(out)
    assert parents == {"1": "0", "2": "0"} and done == {"0", "1", "2"}
    # Brought back: one thread, its replies in order, resolved
    pd = pandoc_io.docx_to_json(out, str(home / "media"))
    threads = wordimport.thread_replies(out, pd, paperpile.stringify)
    assert list(threads) == ["0"]
    t = threads["0"]
    assert [(m["author"], m["text"]) for m in t["thread"]] == [("Ana", "Which trees?"), ("Ben", "The grafted ones."), ("Ana", "Thanks.")]
    assert t["resolved"] is True
    # (a thread with no replies, not resolved: nothing added, as Word reads it already)
    plain = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [{"t": "Para", "c": [start("0", "Ana", "2026-11-01T09:00:00Z", "Hm."), {"t": "Str", "c": "x"}, end("0")]}]}
    out2 = str(home / "plain.docx")
    links2 = exporting.word_comment_ids(plain)
    pandoc_io.json_to_docx(plain, out2, "nature")
    exporting.word_comment_threads(out2, links2)
    assert "word/commentsExtended.xml" not in zipfile.ZipFile(out2).namelist()
    # (prose's own comment ids, which are words, numbered for Word)
    import re
    words = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": [{"t": "Para", "c": [
        {"t": "Span", "c": [["", ["comment-start"], [["comment-id", "cmb5x2k3abc"], ["author", "Ana"]]], [{"t": "Str", "c": "Hm."}]]},
        {"t": "Str", "c": "x"}, {"t": "Span", "c": [["", ["comment-end"], [["comment-id", "cmb5x2k3abc"]]], []]}]}]}
    exporting.word_comment_ids(words)
    out3 = str(home / "words.docx")
    pandoc_io.json_to_docx(words, out3, "nature")
    xml = zipfile.ZipFile(out3).read("word/comments.xml").decode()
    assert re.findall(r'<w:comment w:id="([^"]+)"', xml) == ["0"]
