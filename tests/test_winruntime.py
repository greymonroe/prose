"""Windows needs the WebView2 runtime for prose's window: prose looks before opening one (the
shared library's check, _labapp/winruntime.py) and stops with a message if it's missing."""
import sys

from prose._labapp import winruntime


def test_other_systems_need_nothing(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert winruntime.ensure("prose") is True


def test_a_pc_without_it_is_told_and_no_window_opens(monkeypatch):
    import ctypes
    import types
    import webbrowser
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(winruntime, "webview2_version", lambda: None)
    said, opened = [], []
    box = lambda owner, text, title, flags: said.append((text, title)) or 1   # noqa: E731 (OK)
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(user32=types.SimpleNamespace(MessageBoxW=box)), raising=False)
    monkeypatch.setattr(webbrowser, "open", lambda url: opened.append(url))
    assert winruntime.ensure("prose") is False
    assert "prose needs Microsoft Edge WebView2" in said[0][0] and said[0][1] == "prose" and opened == [winruntime.DOWNLOAD]
    monkeypatch.setattr(winruntime, "webview2_version", lambda: "131.0.1")
    assert winruntime.ensure("prose") is True and len(said) == 1
