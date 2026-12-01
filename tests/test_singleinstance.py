"""One prose at a time on Windows and Linux: a prose started while another runs hands that one its
documents and closes; a message without the running prose's key is ignored; with none running, the
new one carries on."""
import json
import os
import socket
import time

import pytest


@pytest.fixture()
def si(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.app.singleinstance
    importlib.reload(prose.app.singleinstance)
    return prose.app.singleinstance


def test_handed_over_to_the_prose_running(si, tmp_path):
    assert si.hand_over([str(tmp_path / "a.prose")]) is False, "none running: this prose carries on"
    got = []
    srv = si.listen(got.extend)
    assert srv is not None and os.path.isfile(si._path())
    info = json.load(open(si._path()))
    assert info["pid"] == os.getpid() and len(info["key"]) == 32
    if os.name != "nt":
        assert os.stat(si._path()).st_mode & 0o777 == 0o600, "only this account can read the key"
    doc = tmp_path / "paper.prose"
    assert si.hand_over([str(doc)]) is True
    for _ in range(50):
        if got:
            break
        time.sleep(0.02)
    assert got == [str(doc)]
    # (a message without the key: no answer, nothing opened)
    with socket.create_connection(("127.0.0.1", info["port"]), timeout=2) as s:
        s.sendall(json.dumps({"key": "wrong", "open": ["/x.prose"]}).encode() + b"\n")
        s.settimeout(1)
        assert s.makefile().readline() == ""
    assert got == [str(doc)]
    assert si.hand_over([]) is True, "started with no document: the running one comes forward"
    si.release(srv)
    assert not os.path.exists(si._path())
    assert si.hand_over([str(doc)]) is False
