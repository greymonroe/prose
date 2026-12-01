"""The Mac's own writing help (prose/app/macwriting.py; the work is _labapp/mac/writinghelp.py): off
unless Settings turns it on, and saving the switch changes the windows straight away."""
import sys

import pytest

from prose.app import api as api_module
from prose.app import macwriting


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr(api_module, "SETTINGS_DIR", str(tmp_path))
    monkeypatch.setattr(api_module, "PREFS_FILE", str(tmp_path / "prefs.json"))
    return api_module.Api()


def test_off_unless_switched_on(api):
    assert macwriting.wanted(api) is False
    api._prefs["macWritingHelp"] = "yes"
    assert macwriting.wanted(api) is False
    api._prefs["macWritingHelp"] = True
    assert macwriting.wanted(api) is True


def test_saving_the_switch_changes_the_windows_now(api, monkeypatch):
    applied = []
    monkeypatch.setattr(macwriting, "apply", lambda a: applied.append(macwriting.wanted(a)))
    monkeypatch.setattr(sys, "platform", "darwin")
    api.prefs_set({"user_name": "Someone"})
    assert applied == []                      # (other settings leave the Mac's help alone)
    api.prefs_set({"macWritingHelp": True})
    api.prefs_set({"macWritingHelp": False})
    assert applied == [True, False]


def test_the_choice_at_start(api, monkeypatch):
    started = []
    monkeypatch.setattr(macwriting.writinghelp, "start", lambda on: started.append(on))
    macwriting.start(api)
    api._prefs["macWritingHelp"] = True
    macwriting.start(api)
    assert started == [False, True]
