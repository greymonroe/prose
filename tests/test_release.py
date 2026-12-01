"""Releases and the one-line installers. tools/release.py is the shared release tool set up for
prose (its repository, its key's names, its citation files); install.sh and install.ps1 download
prose.zip from the newest release (the fixed name release.py uploads beside prose-<version>.zip)
and run the installer inside it. Both are tried here against a stand-in GitHub serving a release
whose installers are stand-ins too, so nothing is installed."""
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST = "https://github.com/matthewwdavis/prose/releases/latest/download/prose.zip"


def load(rel):
    spec = importlib.util.spec_from_file_location("prose_" + os.path.basename(rel)[:-3], os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def test_the_release_tool_is_set_up_for_prose():
    tool = load("tools/release.py")
    release, updates = tool.release, tool.updates
    assert (release.APP, release.PACKAGE, release.ROOT) == ("prose", "prose", ROOT)
    assert release.DATA == os.path.join(ROOT, "prose", "data", "updates.json") and release.repo() == "matthewwdavis/prose"
    assert (release.KEY_SERVICE, release.BACKUP_PREFIX) == ("prose release key", "prose-release-key-1")
    assert release.SELF_UPDATES is True   # (since 0.2.0: installed copies take the releases themselves, prose/updates.py)
    assert updates.__name__ == "prose.updates" and release.updates is updates
    assert (updates.shared.cfg["app"], updates.shared.cfg["env"]) == ("prose", "PROSE") and updates.settings()["repo"] == "prose"
    assert all(os.path.isfile(os.path.join(ROOT, p)) for p in release.citation_paths())   # (each release sets their version)
    # Every key listed is a whole Ed25519 public key with its id
    for k in updates.settings()["release_keys"]:
        assert len(base64.b64decode(k["public"])) == 32 and k["id"] == updates.key_id(base64.b64decode(k["public"]))


def test_the_one_line_installers_fetch_what_a_release_uploads():
    data = json.loads(read("prose/data/updates.json"))
    assert LATEST == f"https://github.com/{data['owner']}/{data['repo']}/releases/latest/download/prose.zip"
    sh, ps1 = read("install.sh"), read("install.ps1")
    assert LATEST in sh and LATEST in ps1
    assert "raw.githubusercontent.com/matthewwdavis/prose/main/install.sh | bash" in sh
    assert "irm https://raw.githubusercontent.com/matthewwdavis/prose/main/install.ps1 | iex" in ps1
    for name in re.findall(r"install-[a-z]+\.(?:command|sh|bat)", sh + ps1):
        assert os.path.isfile(os.path.join(ROOT, name)), name
    assert "-name 'prose-*'" in sh and "-Filter 'prose-*'" in ps1   # (a release ZIP's folder: prose-<version>)


STUBS = {   # stand-in installers: they say they ran, and from where
    "install-mac.command": 'printf "install-mac.command %s\\n" "$(cd "$(dirname "$0")" && pwd)" > "$STUB_MARKER"\n',
    "install-linux.sh": 'printf "install-linux.sh %s\\n" "$(cd "$(dirname "$0")" && pwd)" > "$STUB_MARKER"\n',
    "install-windows.bat": '@echo off\r\necho install-windows.bat %~dp0> "%STUB_MARKER%"\r\n',
}


@pytest.fixture
def github(tmp_path):
    """A stand-in GitHub, public, with prose 9.9.9 released as release.py uploads it (the two ZIPs)."""
    fake_github = load("tools/fake_github.py")
    zpath = tmp_path / "prose-9.9.9.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        for name, text in STUBS.items():
            z.writestr(f"prose-9.9.9/{name}", text)
        z.writestr("prose-9.9.9/environment.yml", "name: prose\n")
    shutil.copyfile(zpath, tmp_path / "prose.zip")
    fake_github.add_release(str(tmp_path / "releases"), "v9.9.9", [str(zpath), str(tmp_path / "prose.zip")])
    with fake_github.FakeGitHub(str(tmp_path / "releases"), private=False) as gh:
        yield gh


def ran(marker):
    """(the installer that ran, the folder it ran from)"""
    with open(marker, encoding="utf-8") as fh:
        name, _, folder = fh.read().strip().partition(" ")
    return name, folder.rstrip("\\")


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash") or not shutil.which("curl"),
                    reason="install.sh is for Macs and Linux")
def test_install_sh_downloads_the_newest_release_and_runs_its_installer(github, tmp_path):
    marker = tmp_path / "ran.txt"
    env = {**os.environ, "PROSE_ZIP_URL": github.web + LATEST[len("https://github.com"):], "STUB_MARKER": str(marker),
           "TMPDIR": str(tmp_path)}
    # Piped into bash, as the one line does
    out = subprocess.run(["bash"], input=read("install.sh"), env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    name, folder = ran(marker)
    assert name == ("install-mac.command" if sys.platform == "darwin" else "install-linux.sh")
    assert os.path.basename(folder) == "prose-9.9.9" and not os.path.exists(folder)   # (the download is deleted afterwards)
    assert any("/releases/latest/download/prose.zip" in path for _, path, _ in github.seen)

    # A download that fails stops it
    env["PROSE_ZIP_URL"] = github.web + "/matthewwdavis/prose/releases/download/v9.9.9/nothing.zip"
    out = subprocess.run(["bash"], input=read("install.sh"), env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode != 0


@pytest.mark.skipif(sys.platform != "win32", reason="install.ps1 is for Windows")
def test_install_ps1_downloads_the_newest_release_and_runs_its_installer(github, tmp_path):
    marker = tmp_path / "ran.txt"
    env = {**os.environ, "PROSE_ZIP_URL": github.web + LATEST[len("https://github.com"):], "STUB_MARKER": str(marker)}
    script = os.path.join(ROOT, "install.ps1")
    # As `irm ... | iex` runs it: the script's text, evaluated, in Windows PowerShell
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                          f"Get-Content -Raw -LiteralPath '{script}' | Invoke-Expression"],
                         env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
    name, folder = ran(marker)
    assert name == "install-windows.bat" and os.path.basename(folder) == "prose-9.9.9" and not os.path.exists(folder)
