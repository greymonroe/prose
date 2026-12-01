"""The editor prose runs (prose/ui/js/editor.js) is built from the sources as they are now: its first
line names the SHA-256 of editor/src that editor/build.mjs built it from, worked out here the same way
(each .js, .mjs, .json and .css file under editor/src, and labapp's web parts in prose/_labapp/web as
_labapp/web/<file>, in path order: its path, a NUL, its bytes with
CRLF read as LF, as git may check them out on Windows, a NUL). A stale bundle is what left prose
without its Mac spelling on 15 Nov 2026.

On a fix/* branch the bundle isn't committed: run this after a local build."""
import hashlib
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "editor", "src")
BUNDLE = os.path.join(ROOT, "prose", "ui", "js", "editor.js")


# (and labapp's web parts the editor takes in, as _labapp/web/<file>: a new labapp copy rebuilds it)
WEB = os.path.join(ROOT, "prose", "_labapp", "web")


def source_hash(root=SRC, web=WEB):
    files = {}   # name in the hash -> path
    for base, prefix in ((root, ""), (web, "_labapp/web/")):
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for name in filenames:
                if name.startswith(".") or not re.search(r"\.(m?js|json|css)$", name):
                    continue
                path = os.path.join(dirpath, name)
                files[prefix + os.path.relpath(path, base).replace(os.sep, "/")] = path
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(rel.encode("utf-8") + b"\0")
        with open(files[rel], "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))   # (as git may check it out on Windows)
        h.update(b"\0")
    return h.hexdigest()


def test_the_editor_bundle_is_built_from_the_sources_as_they_are():
    with open(BUNDLE, encoding="utf-8") as f:
        first = f.readline()
    m = re.search(r"built from editor/src sha256=([0-9a-f]{64})", first)
    assert m, "prose/ui/js/editor.js has no source hash: rebuild it (cd editor && node build.mjs)"
    assert m.group(1) == source_hash(), (
        "prose/ui/js/editor.js is older than editor/src: rebuild it (cd editor && node build.mjs)")


def test_the_hash_follows_any_change(tmp_path):
    (tmp_path / "a.js").write_text("export const a = 1;\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.mjs").write_text("export const b = 2;\n")
    (tmp_path / "claude-commands.log").write_text("not a source\n")
    first = source_hash(str(tmp_path))
    (tmp_path / "claude-commands.log").write_text("still not a source\n")
    assert source_hash(str(tmp_path)) == first
    (tmp_path / "sub" / "b.mjs").write_text("export const b = 3;\n")
    assert source_hash(str(tmp_path)) != first
