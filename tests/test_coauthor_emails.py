"""File ▸ Copy Co-author Emails ▸ New Email: the editor's mailto: address (editor/src/coauthoremails.js)
opened in the person's own mail app through labapp's platform.open_url. The dialog itself is checked
in the editor's tests and the self-test."""
import os
import sys

from prose._labapp import platform
from prose.app.api import Api

URL = "mailto:jane@x.edu,john%2Bp@y.org?subject=Leaf%20area%20%E2%80%93%20a%20draft"


def test_new_email_opens_the_mail_app_with_the_address_as_made(monkeypatch):
    monkeypatch.delenv("PROSE_SMOKE", raising=False)
    started = []
    monkeypatch.setattr(platform.subprocess, "Popen", lambda args, **kw: started.append(args))
    monkeypatch.setattr(os, "startfile", lambda p: started.append(["startfile", p]), raising=False)
    api = Api()
    assert api.open_mail(URL) is True
    # (only a mailto: address, percent-encoded: nothing else opens this way)
    for bad in ("https://example.org/", "file:///etc/passwd", "mailto:a@b.c?subject=two words", "mailto:a@b.c\nBcc:x@y.z", "", None):
        assert api.open_mail(bad) is False
    want = ["startfile", URL] if os.name == "nt" else (["open", URL] if sys.platform == "darwin" else ["xdg-open", URL])
    assert started == [want]


def test_the_self_test_new_email_stays_in_prose(monkeypatch):
    monkeypatch.setenv("PROSE_SMOKE", "1")
    started = []
    monkeypatch.setattr(platform.subprocess, "Popen", lambda args, **kw: started.append(args))
    api = Api()
    assert api.mailed_url() is None
    assert api.open_mail(URL) is True
    assert api.mailed_url() == URL and started == []
    monkeypatch.delenv("PROSE_SMOKE")
    try:
        api.mailed_url()
        raise AssertionError("mailed_url answered outside the self-test")
    except PermissionError:
        pass
