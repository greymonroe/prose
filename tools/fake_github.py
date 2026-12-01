"""A stand-in for prose's GitHub repository and its releases, for the tests and CI: the releases,
their files (redirected, like GitHub's, to another host), and the download links people use,
releases/latest/download/prose.zip among them.

    python tools/fake_github.py serve FOLDER [--private] [--token TOKEN] [--port-file FILE]
    python tools/fake_github.py release-head FOLDER     this checkout's commit, released into FOLDER

FOLDER holds releases.json and the release files: release-head puts this commit there as
tools/release.py publishes a release (the repository at that commit as a ZIP, by git archive,
under prose-<version>.zip and prose.zip), for installing the way people will (installers.yml);
`python tools/release.py local` puts a signed one there from a folder; add_release any files.
The stand-in itself is the shared library's (prose/_labapp/fakegithub.py).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prose import __version__  # noqa: E402
from prose._labapp import fakegithub  # noqa: E402
from prose._labapp.fakegithub import add_release  # noqa: E402

with open(os.path.join(ROOT, "prose", "data", "updates.json"), encoding="utf-8") as _fh:
    _repo = json.load(_fh)
OWNER, REPO = _repo["owner"], _repo["repo"]


def FakeGitHub(folder: str, **kw) -> fakegithub.FakeGitHub:   # noqa: N802 (as the class it makes)
    """The stand-in, for prose's repository."""
    return fakegithub.FakeGitHub(folder, owner=OWNER, repo=REPO, **kw)


def release_head(folder: str, version: str = __version__) -> None:
    """This checkout's HEAD as a release in FOLDER, with the two ZIPs publish uploads (no
    release.json: nothing checks one until prose updates itself)."""
    with tempfile.TemporaryDirectory() as tmp:
        zpath = os.path.join(tmp, f"prose-{version}.zip")
        # (line endings as in a release made on a Mac, whatever this computer's git does with them:
        # the installers' own, from .gitattributes, and the repository's for everything else)
        subprocess.run(["git", "-c", "core.autocrlf=false", "archive", "--format=zip", f"--prefix=prose-{version}/", "-o", zpath, "HEAD"],
                       cwd=ROOT, check=True)
        latest = os.path.join(tmp, "prose.zip")
        shutil.copyfile(zpath, latest)
        add_release(folder, f"v{version}", [zpath, latest], body="This commit, as a release")
    print(f"released this commit as prose {version} into {folder}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["release-head"] and len(sys.argv) == 3:
        release_head(os.path.abspath(sys.argv[2]))
        sys.exit(0)
    sys.exit(fakegithub.main(OWNER, REPO))
