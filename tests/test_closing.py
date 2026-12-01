"""Closing a window with unsaved changes asks Save, Don't Save or Cancel (prose/app/closing.py; the
asking is the shared library's, checked there and in mosaic's real windows): the question names
the document, says the changes would be lost, and Save runs the editor's own save."""
import threading

from prose.app import closing
from prose.app.api import Api


class FakeWindow:
    def __init__(self, answer=None):
        self.confirm_close, self.destroyed, self.js, self.answer = True, False, [], answer

    def evaluate_js(self, code, callback=None):
        self.js.append(code)
        if self.answer is not None and callback:
            callback(self.answer)

    def set_title(self, title):
        pass

    def destroy(self):
        self.destroyed = True


def window_with(api, path, title):
    w = FakeWindow()
    win = api._reserve_window()
    api._windows[win] = w
    api._win_state[win] = {"path": path, "dirty": True, "doc_id": "d", "title": title}
    return w


def test_the_question_is_about_this_windows_document(monkeypatch, tmp_path):
    monkeypatch.setattr(closing.shared, "_has_question", lambda: True)
    asked = []
    monkeypatch.setattr(closing.shared, "_show", lambda api, w, q, reply: (asked.append(q), reply("cancel")))
    api = Api()
    saved = window_with(api, str(tmp_path / "Grafting paper.prose"), "Grafting paper.prose")
    new = window_with(api, None, "Untitled")
    assert closing.on_closing(api, saved) is False and closing.on_closing(api, new) is False
    assert asked[0]["message"] == "Do you want to save the changes made to “Grafting paper”?" and asked[0]["save"] == "Save"
    assert asked[0]["detail"] == "If you don’t save, your changes will be lost."
    assert "“Untitled”" in asked[1]["message"] and asked[1]["save"] == "Save…"
    assert not saved.destroyed and not new.destroyed


def test_save_runs_the_editors_save_and_closes_once_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(closing.shared, "_has_question", lambda: True)
    monkeypatch.setattr(closing.shared, "_show", lambda api, w, q, reply: reply("save"))
    api = Api()
    w = window_with(api, str(tmp_path / "a.prose"), "a.prose")
    w.answer = True
    closing.on_closing(api, w)
    done = threading.Event()
    for _ in range(100):
        if w.destroyed:
            break
        done.wait(0.05)
    assert w.destroyed and w.js == ["window.PR.app.saveToClose()"]


class PywebviewWindow(FakeWindow):
    """As pywebview's evaluate_js is: the callback answers only a promise (a plain value is just
    returned), here a script that makes one: prose's own save, or Promise.resolve(...)."""

    def evaluate_js(self, code, callback=None):
        self.js.append(code)
        promise = code.startswith("Promise.") or code == "window.PR.app.saveToClose()"
        if callback and promise:
            callback(True)
        return None if promise else code


def test_dont_save_closes_at_once(monkeypatch, tmp_path):
    """Don't Save closes the window straight away, not after the shared library's wait for an
    answer that pywebview never gives a script that isn't a promise."""
    import time
    monkeypatch.setattr(closing.shared, "_has_question", lambda: True)
    monkeypatch.setattr(closing.shared, "_show", lambda api, w, q, reply: reply("discard"))
    api = Api()
    w = PywebviewWindow()
    win = api._reserve_window()
    api._windows[win] = w
    api._win_state[win] = {"path": str(tmp_path / "a.prose"), "dirty": True, "doc_id": "d", "title": "a.prose"}
    t0 = time.monotonic()
    closing.on_closing(api, w)
    while not w.destroyed and time.monotonic() - t0 < closing.shared.KEEP_WAIT + 1:
        time.sleep(0.01)
    assert w.destroyed and time.monotonic() - t0 < 1.0, f"closed after {time.monotonic() - t0:.1f} s"

