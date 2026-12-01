"""Saving a .prose file: a new file has the usual permissions (not the owner's only), a saved-over one
keeps its own and (on a Mac) its Finder tags, a document reached by an alias stays where it is, and
nothing is left beside it."""
import os
import subprocess
import sys

import pytest

from prose import docfile


def save(path, text="Hello."):
    docfile.save(str(path), text, {}, [], {}, str(path.parent), [])


@pytest.mark.skipif(os.name == "nt", reason="Windows files have no Unix permissions")
def test_permissions_new_and_kept(tmp_path):
    mask = os.umask(0)
    os.umask(mask)
    doc = tmp_path / "paper.prose"
    save(doc)
    assert os.stat(doc).st_mode & 0o777 == 0o666 & ~mask, "a new file's usual permissions"
    os.chmod(doc, 0o640)
    save(doc, "Again.")
    assert os.stat(doc).st_mode & 0o777 == 0o640, "its own kept"
    assert docfile.load(str(doc), None)["markdown"] == "Again."
    assert sorted(os.listdir(tmp_path)) == ["paper.prose"], "no temporary file left"


def test_alias_followed(tmp_path):
    real = tmp_path / "real.prose"
    save(real)
    link = tmp_path / "link.prose"
    link.symlink_to(real)
    save(link, "Through the link.")
    assert link.is_symlink(), "the link is still a link"
    assert docfile.load(str(real), None)["markdown"] == "Through the link."


@pytest.mark.skipif(sys.platform != "darwin", reason="Finder tags are a Mac's")
def test_finder_tags_kept(tmp_path):
    doc = tmp_path / "paper.prose"
    save(doc)
    subprocess.run(["xattr", "-w", "com.apple.metadata:_kMDItemUserTags", "Red", str(doc)], check=True)
    save(doc, "Saved again.")
    out = subprocess.run(["xattr", "-p", "com.apple.metadata:_kMDItemUserTags", str(doc)], capture_output=True, text=True)
    assert out.stdout.strip() == "Red"
