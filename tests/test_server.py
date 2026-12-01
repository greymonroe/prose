"""The local server the editor talks to: nothing without its token, no private methods, and the
self-test's helpers (which write files where they're told) only during the self-test."""
import json
import urllib.error
import urllib.request

import pytest

from prose.app.server import start_server


class Api:
    def hello(self, name):
        return f"hi {name}"

    def selftest_dir(self):
        return "/tmp/x"

    def _secret(self):
        return "no"


@pytest.fixture()
def server(monkeypatch):
    monkeypatch.delenv("PROSE_SMOKE", raising=False)
    srv = start_server(Api())
    yield srv
    srv.shutdown()


def rpc(srv, method, *args, token=None):
    base = srv.url if token is None else srv.url.replace(srv.token, token)
    req = urllib.request.Request(base + "rpc", data=json.dumps({"method": method, "args": list(args)}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


def test_calls_need_the_token_and_a_public_method(server):
    assert rpc(server, "hello", "Ana") == {"result": "hi Ana"}
    with pytest.raises(urllib.error.HTTPError) as e:
        rpc(server, "hello", "Ana", token="wrong")
    assert e.value.code == 403
    assert "unknown method" in rpc(server, "_secret")["error"]


def test_selftest_helpers_only_during_the_selftest(server):
    assert "unknown method" in rpc(server, "selftest_dir")["error"]
    server.testing = True
    assert rpc(server, "selftest_dir") == {"result": "/tmp/x"}


def test_an_unreadable_figure_is_not_found(tmp_path, monkeypatch):
    """A figure file PDFium can't read: its preview answers "not found" (the editor shows it
    missing), said once in the log, not a traceback for every request."""
    import io
    import sys
    import urllib.request

    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    ws = prose.workspace.Workspace()
    with open(ws.assets + "/" + "0" * 64 + ".pdf", "wb") as fh:
        fh.write(b"%PDF-1.7\nnot a PDF at all")

    class WithWs(Api):
        def workspace(self, doc_id):
            return ws
    err = io.StringIO()
    monkeypatch.setattr(sys, "stderr", err)
    srv = start_server(WithWs())
    try:
        url = f"{srv.url}asset/{ws.id}/{'0' * 64}.pdf?page=1&scale=2"
        for _ in range(3):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url, timeout=10)
            assert e.value.code == 404
    finally:
        srv.shutdown()
        ws.close()
    assert err.getvalue().count("figure preview:") == 1 and "Traceback" not in err.getvalue()
