"""Updates (prose/updates.py, the shared _labapp/updates.py), against a stand-in for GitHub
(tools/fake_github.py): finding a release on the right channel, downloading it without a sign-in
(the repository is public), refusing anything not signed with a trusted key or not matching its
signature, Ask me first, skipping a version and going back (never below the first version that
updates itself), when an update installs as prose quits, how the last install went, Restart Now
keeping unsaved work as recovery copies, every way of quitting starting the installer, and
`prose update`. The installers themselves are tried for real on GitHub's Mac, Windows and Linux
machines (tools/update_e2e.py, installers.yml)."""
import base64
import json
import os
import subprocess
import sys
import threading
import time
import zipfile

import pytest

from prose import updates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fake_github  # noqa: E402
import release  # noqa: E402

NOTES = "What's new:\n\n- Pages twice as fast"


def keypair():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    return key.private_bytes_raw(), base64.b64encode(key.public_key().public_bytes_raw()).decode()


@pytest.fixture
def key(monkeypatch):
    private, public = keypair()
    monkeypatch.setenv("PROSE_UPDATE_TEST_KEY", public)
    return private


@pytest.fixture
def source(tmp_path):
    """A small stand-in for prose's folder: the installers, environment.yml and the package."""
    src = tmp_path / "src"
    (src / "prose").mkdir(parents=True)
    (src / "prose" / "__init__.py").write_text('__version__ = "0.0.0"\n')
    (src / "environment.yml").write_text("name: prose\ndependencies:\n  - python=3.12\n")
    for name in ("install-mac.command", "install-linux.sh"):
        (src / name).write_text("#!/bin/bash\necho installing\n")
    (src / "install-windows.bat").write_bytes(b"@echo off\r\necho installing\r\n")
    return src


def publish(folder, source, version, private_key, prerelease=False, tamper=None):
    """A signed release, as tools/release.py makes one, into the stand-in GitHub's folder."""
    work = folder.parent / f"build-{version}"
    work.mkdir(exist_ok=True)
    zpath = work / f"prose-{version}.zip"
    release.zip_tree(str(source), version, str(zpath))
    manifest = release.manifest_for(str(zpath), version, (source / "environment.yml").read_bytes(), NOTES)
    if tamper:
        tamper(manifest, zpath)
    signed = updates.sign_manifest(manifest, private_key)
    mpath = work / updates.MANIFEST
    mpath.write_text(json.dumps(signed))
    fake_github.add_release(str(folder), f"v{version}", [str(zpath), str(mpath)], prerelease=prerelease, body=NOTES)


@pytest.fixture
def github(tmp_path, monkeypatch):
    """The stand-in GitHub (public, as prose's repository is), with prose pointed at it and
    counted as installed (so it may update)."""
    folder = tmp_path / "releases"
    folder.mkdir()
    gh = fake_github.FakeGitHub(str(folder), private=False).start()
    monkeypatch.setenv("PROSE_UPDATE_API", gh.api)
    monkeypatch.setenv("PROSE_UPDATE_WEB", gh.web)
    monkeypatch.setenv("PROSE_UPDATE_KIND", "installed")
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    gh.folder_path = folder
    yield gh
    gh.stop()


def make(prefs=None, version="0.2.0"):
    p = {"updates": "auto", "update_channel": "stable", **(prefs or {})}
    return updates.Updater(lambda: p, version=version)


def test_prose_says_what_it_is_to_the_shared_updater(monkeypatch, tmp_path):
    cfg = updates.shared.cfg
    assert (cfg["app"], cfg["env"], cfg["version"]) == ("prose", "PROSE", __import__("prose").__version__)
    assert cfg["signin"] is None and cfg["old_signin"] is None   # (public: no GitHub sign-in)
    info = updates.settings()
    assert (info["owner"], info["repo"]) == ("matthewwdavis", "prose") and "github_app_client_id" not in info
    assert info["self_updating_since"] == "0.2.0" and info["release_keys"][0]["id"] == "655b9ff11d59bbbf"
    monkeypatch.setenv("PROSE_HOME", str(tmp_path))
    assert updates.updates_dir() == os.path.join(str(tmp_path), "updates")
    assert updates.INSTALLER == {"darwin": "install-mac.command", "win32": "install-windows.bat",
                                 "linux": "install-linux.sh"}.get(sys.platform)


def test_only_a_trusted_key_and_unchanged_bytes_pass(key):
    signed = updates.sign_manifest({"app": "prose", "version": "0.2.0"}, key)
    assert updates.verify_manifest(signed)["version"] == "0.2.0"
    changed = dict(signed, payload=base64.b64encode(base64.b64decode(signed["payload"]).replace(b"0.2.0", b"9.2.0")).decode())
    other, _ = keypair()
    with pytest.raises(updates.UpdateError, match="signature doesn't match"):
        updates.verify_manifest(changed)
    with pytest.raises(updates.UpdateError, match="isn't signed with a key this prose trusts"):
        updates.verify_manifest(updates.sign_manifest({"app": "prose", "version": "0.2.0"}, other))
    with pytest.raises(updates.UpdateError, match="isn't for prose"):
        updates.verify_manifest(updates.sign_manifest({"app": "mosaic", "version": "0.2.0"}, key))


def test_a_release_is_found_and_downloaded_without_a_sign_in(github, source, key):
    publish(github.folder_path, source, "0.2.1", key)
    st = make().check()
    assert st["access"] == "public" and st["error"] is None and st["update"]["version"] == "0.2.1"
    staged = st["staged"]
    assert staged["version"] == "0.2.1" and staged["notes"] == NOTES and staged["env_changed"] is True
    assert os.path.isfile(os.path.join(make().state["staged"]["dir"], updates.INSTALLER))
    assert "0.2.1" in open(os.path.join(make().state["staged"]["dir"], "prose", "__init__.py")).read()
    assert all(auth is None for *_, auth in github.seen)   # nothing signed in, ever


def test_anything_not_matching_its_signature_is_refused(github, source, key):
    def bigger(manifest, zpath):   # the ZIP swapped after signing
        with zipfile.ZipFile(zpath, "a") as z:
            z.writestr("prose-0.2.1/extra.py", "print('not in the signed release')")
    publish(github.folder_path, source, "0.2.1", key, tamper=bigger)
    st = make().check()
    assert st["staged"] is None and ("doesn't match the signed release" in st["error"] or "bigger than the release says" in st["error"])
    other, _ = keypair()   # signed with a key prose doesn't trust
    publish(github.folder_path, source, "0.2.2", other)
    st = make().check()
    assert st["staged"] is None and "trusts" in st["error"]


def test_test_versions_only_on_the_test_channel(github, source, key):
    publish(github.folder_path, source, "0.2.1", key)
    publish(github.folder_path, source, "0.3.0", key, prerelease=True)
    assert make().check()["update"]["version"] == "0.2.1"
    assert make({"update_channel": "test"}).check()["update"]["version"] == "0.3.0"


def test_ask_first_skip_and_go_back_never_below_the_first_version_that_updates_itself(github, source, key):
    for v in ("0.1.0", "0.2.0", "0.2.1", "0.2.2"):
        publish(github.folder_path, source, v, key)
    # From 0.2.0, the first to update itself: nothing to go back to (0.1.0 would stay where it is for good)
    st = make({"updates": "ask"}, version="0.2.0").check()
    assert st["update"]["version"] == "0.2.2" and st["staged"] is None and st["previous"] is None
    up = make({"updates": "ask"}, version="0.2.1")
    st = up.check()
    assert st["previous"]["version"] == "0.2.0"
    staged = up.get("update")   # Update Now
    assert staged["version"] == "0.2.2" and staged["approved"]
    up.skip("0.2.2")   # Skip This Version: not installed, and not offered until a newer one
    assert up.state["staged"] is None and up.check()["update"] is None
    up.skip(None)
    staged = up.get("previous")   # Go Back: the version before, skipping this one afterwards
    assert staged["version"] == "0.2.0" and staged["go_back"] and up.state["skip"] == "0.2.1"


def test_when_an_update_installs_as_prose_quits(github, source, key, monkeypatch):
    publish(github.folder_path, source, "0.2.1", key)
    launched = []
    monkeypatch.setattr(updates.Updater, "launch", lambda self, staged, reopen=False: launched.append((staged["version"], reopen)) or True)
    up = make()
    up.check()
    up.register()
    assert up.on_quit() and launched == [("0.2.1", False)]   # automatic: by itself, without opening again
    tired = make()
    tired.state["tries"] = {"0.2.1": updates.MAX_TRIES}
    assert not tired.on_quit() and len(launched) == 1   # failed twice: it waits for a click
    ask = make({"updates": "ask"})
    assert not ask.on_quit() and len(launched) == 1   # Ask me first: not without a click
    assert ask.restart_now() and ask.on_quit() and launched[-1] == ("0.2.1", True)   # Restart Now: opened again
    monkeypatch.setenv("PROSE_UPDATE_KIND", "source")   # a checkout never installs anything
    assert not make().on_quit() and len(launched) == 2


def test_how_the_last_install_went(github):
    folder = updates.updates_dir()
    with open(os.path.join(folder, "state.json"), "w") as fh:
        json.dump({"installing": {"version": "0.2.1", "from": "0.2.0", "notes": NOTES, "go_back": False},
                   "staged": {"version": "0.2.1", "dir": "x", "go_back": False}}, fh)
    with open(os.path.join(folder, updates.RESULT), "w") as fh:
        fh.write("failed: conda wasn't found\n")
    st = make().status()
    assert st["failed"]["version"] == "0.2.1" and st["failed"]["error"] == "conda wasn't found" and st["tries"] == 1
    up = make()
    up.state = {"installing": {"version": "0.2.1", "from": "0.2.0", "notes": NOTES, "go_back": False}}
    up._save()
    with open(os.path.join(folder, updates.RESULT), "w") as fh:
        fh.write("ok\n")
    st = make(version="0.2.1").status()   # the next one went in: What's new, once
    assert st["updated"]["version"] == "0.2.1" and st["updated"]["notes"] == NOTES and st["failed"] is None
    assert make(version="0.2.1").seen()["updated"] is None


@pytest.mark.skipif(sys.platform == "win32", reason="a bash installer (Mac and Linux)")
def test_the_installer_starts_with_what_it_needs(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PROSE_UPDATE_KIND", "installed")
    top = tmp_path / "prose-0.2.1"
    top.mkdir()
    out = tmp_path / "seen.txt"
    (top / updates.INSTALLER).write_text(
        f'#!/bin/bash\nprintf "%s|%s|%s\\n" "$PROSE_PREFIX" "$PROSE_NO_OPEN" "$PROSE_WAIT_PID" > "{out}"\n'
        'echo ok > "$PROSE_RESULT"\nrm -f "$PROSE_LOCK"\n')
    up = make()
    assert up.launch({"version": "0.2.1", "dir": str(top), "notes": NOTES})
    assert up.state["installing"]["version"] == "0.2.1"
    for _ in range(100):
        if out.exists() and out.read_text().strip() and os.path.exists(os.path.join(updates.updates_dir(), updates.RESULT)):
            break
        time.sleep(0.1)
    prefix, no_open, pid = out.read_text().strip().split("|")
    assert prefix == sys.prefix and no_open == "1" and pid == str(os.getpid())


def test_opened_again_while_an_update_installs_it_waits(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_HOME", str(tmp_path))
    closed = []
    monkeypatch.setattr(updates.shared, "_waiting_notice", lambda version: (lambda: closed.append(version)))
    installer = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])
    threading.Thread(target=installer.wait, daemon=True).start()   # (as the system does once prose has gone)
    with open(os.path.join(updates.updates_dir(), updates.LOCK), "w") as fh:
        json.dump({"pid": installer.pid, "version": "0.2.1", "started": time.time()}, fh)
    t0 = time.time()
    updates.wait_for_install(timeout=30)
    assert 1.0 < time.time() - t0 < 10 and closed == ["0.2.1"]


def test_a_checkout_doesnt_update_itself(monkeypatch):
    monkeypatch.delenv("PROSE_UPDATE_KIND", raising=False)
    assert updates.install_kind() == "source"
    run = subprocess.run([sys.executable, "-m", "prose", "update"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert run.returncode == 1 and "can't update itself (source" in run.stdout


def test_release_tool_uses_prose_s_updater():
    assert release.updates is updates and release.release.SELF_UPDATES is True


# The app's side (prose/app/api.py, window.py, closing.py) ------------------------------------------

class _Window:
    def __init__(self, api, doc_id):
        self.api, self.doc_id, self.confirm_close, self.destroyed, self.asked = api, doc_id, True, False, []

    def evaluate_js(self, script):   # the editor's writeRecovery: Python's recovery_save
        self.asked.append(script)
        self.api.recovery_save(self.doc_id, {"pandoc": {"blocks": []}}, None, "Untitled")

    def destroy(self):
        self.destroyed = True


def test_restart_now_keeps_every_window_s_unsaved_work_as_a_recovery_copy(tmp_path, monkeypatch):
    from prose import recovery
    from prose.app import api as apimod
    monkeypatch.setattr(recovery, "SETTINGS_DIR", str(tmp_path))
    monkeypatch.delenv("PROSE_SMOKE", raising=False)
    saved = []
    monkeypatch.setattr(recovery, "save_copy", lambda doc_id, *a: saved.append(doc_id) or os.makedirs(
        os.path.join(str(tmp_path), "recovery", doc_id), exist_ok=True))
    discarded = []
    monkeypatch.setattr(recovery, "discard", discarded.append)

    class Ws:
        assets = str(tmp_path)

        def close(self):
            pass
    api = apimod.Api()

    class Up:
        def restart_now(self):
            return True
    api._updater = Up()
    for win, doc, dirty in (("1", "d1", True), ("2", "d2", True), ("3", "d3", False)):
        api.workspaces[doc] = Ws()
        api._windows[win] = _Window(api, doc)
        api._win_state[win] = {"dirty": dirty, "doc_id": doc}
    assert api.update_restart()
    assert sorted(saved) == ["d1", "d2"] and not api._windows["3"].asked   # each unsaved one kept, now
    time.sleep(0.5)
    assert all(w.destroyed and not w.confirm_close for w in api._windows.values())   # closed without asking
    for doc in ("d1", "d2", "d3"):   # and closing them keeps the copies, to offer back when prose opens again
        api.close_document(doc)
    assert discarded == [] and api.restart_asked
    api.restart_asked = False
    api.workspaces["d4"] = Ws()
    api.close_document("d4")   # an ordinary close still throws the copy away
    assert discarded == ["d4"]


def test_restart_now_with_nothing_downloaded_does_nothing():
    from prose.app import api as apimod
    api = apimod.Api()

    class Up:
        def restart_now(self):
            return False
    api._updater = Up()
    assert api.update_restart() is False and not api.restart_asked


def test_the_mac_s_quit_starts_the_installer(monkeypatch):
    """⌘Q ends prose inside AppKit, before anything after webview.start(): the quit hook gets leaving()."""
    from prose.app import closing
    got = {}
    fake = type(sys)("close")
    fake.install = lambda api, on_quit=None: got.update(api=api, on_quit=on_quit)
    import prose._labapp.mac as mac
    monkeypatch.setattr(mac, "close", fake, raising=False)
    monkeypatch.setitem(sys.modules, "prose._labapp.mac.close", fake)
    leaving = lambda: None   # noqa: E731
    closing.install_quit("api", leaving)
    assert got == {"api": "api", "on_quit": leaving}


def test_run_app_leaves_through_the_updater_on_every_way_out():
    """window.py: leaving() (once) runs the updater's on_quit; it's handed to the Mac's quit hook and
    runs before os._exit after the last window closes; an update restart keeps the recovery copies."""
    src = open(os.path.join(ROOT, "prose", "app", "window.py"), encoding="utf-8").read()
    assert "closing.install_quit(api, leaving)" in src
    end = src[src.index("webview.start(debug="):]
    assert end.index("leaving()") < end.index("os._exit(0)")
    assert "if not api.restart_asked:\n        recovery.discard_all_mine()" in end
    assert "api.updater.register()" in src and 'os.environ.get("PROSE_NO_UPDATES")' in src
    assert "wait_for_install()" in src[:src.index("import webview")]


def test_installed_copies_check_signatures_and_the_installers_update():
    assert json.load(open(os.path.join(ROOT, "packaging", "installers.json")))["self_updates"] is True
    assert "cryptography" in open(os.path.join(ROOT, "environment.yml")).read()
    assert "cryptography" in open(os.path.join(ROOT, "pyproject.toml")).read()
    for name in ("install-mac.command", "install-linux.sh"):
        text = open(os.path.join(ROOT, name), encoding="utf-8").read()
        assert "PROSE_WAIT_PID" in text and "From now on it updates itself" in text
    assert "PROSE_WAIT_PID" in open(os.path.join(ROOT, "install-windows.bat"), encoding="utf-8").read()
