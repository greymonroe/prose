"""Windows, one per document (without pywebview: stand-in windows): each request says which window
asks; what each window has open; Open brings back the window that has a file; closing a window
closes its document; figures pasted between documents bring their pictures."""
import os

import pytest


class FakeWindow:
    def __init__(self, uid):
        self.uid = uid
        self.title, self.confirm_close, self.shown, self.destroyed = "", False, 0, False

    def set_title(self, t):
        self.title = t

    def show(self):
        self.shown += 1

    def destroy(self):
        self.destroyed = True


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import prose.app.api
    importlib.reload(prose.app.api)
    a = prose.app.api.Api()
    yield a
    for ws in list(a.workspaces.values()):
        ws.close()


def as_window(api, win):
    api._caller.win = win


def test_each_window_has_its_document(api, tmp_path):
    for win in ("1", "2"):
        api._add_window(api._reserve_window(), FakeWindow(f"uid{win}"))
    doc = tmp_path / "paper.prose"
    doc.write_text("x")
    as_window(api, "2")
    d2 = api.new_document()["docId"]
    api.set_window("paper", True, str(doc), d2)
    as_window(api, "1")
    api.set_window("Untitled", False, None, api.new_document()["docId"])
    assert api._windows["2"].title == "paper (edited)" and api._windows["2"].confirm_close
    assert api._windows["1"].title == "Untitled" and not api._windows["1"].confirm_close
    assert api.current_path is None
    as_window(api, "2")
    assert api.current_path == os.path.realpath(doc)
    assert api.path_of_uid("uid2") == os.path.realpath(doc) and api.path_of_uid("uid1") is None
    # Open the same file from window 1: window 2 comes to the front, no new window
    opened = []
    api._new_window = lambda path, kind: opened.append((path, kind))
    as_window(api, "1")
    assert api.open_window(str(doc)) == {"shown": True} and api._windows["2"].shown == 1 and not opened
    assert api.open_window(None, "new") == {"opened": True} and opened == [(None, "new")]
    # Window 2 closes: its document's working folder goes
    assert d2 in api.workspaces
    api._remove_window("2")
    assert d2 not in api.workspaces and "2" not in api._windows
    api._caller.win = None


def test_finder_documents_wait_for_the_first_editor(api, tmp_path):
    api._add_window(api._reserve_window(), FakeWindow("uid1"))
    doc = str(tmp_path / "a.prose")
    assert api._system_open([doc]) == []          # no editor has started: it waits
    as_window(api, "1")
    assert api.launch_documents() == [doc]        # the first editor to ask takes it
    assert api.launch_documents() == []
    assert api._system_open([doc]) == [doc]       # later ones go to the editor in front
    api._caller.win = None


def test_pasted_figures_bring_their_pictures(api):
    a, b = api.new_document()["docId"], api.new_document()["docId"]
    name = "0123abcd.png"
    with open(os.path.join(api.workspace(a).assets, name), "wb") as fh:
        fh.write(b"\x89PNG fake")
    assert api.share_assets(b, [name, "../escape.png", "missing.png"]) == [name]
    assert os.path.isfile(os.path.join(api.workspace(b).assets, name))
    assert api.share_assets(b, [name]) == []      # (there already)
