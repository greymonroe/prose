# Developing prose

How prose is built, run from source and tested. How the parts fit together is in
[design.md](design.md); the journal file format in [journal-format.md](journal-format.md).

## Running from source

Run everything from this folder, with the `prose` conda environment: `conda env create -f
environment.yml` makes it on macOS, Windows or Linux (the file says what Linux needs besides).
`bin/prose` and `bin\prose.cmd` find it wherever conda keeps it, or set `PROSE_PYTHON` to its Python.

- **Build the editor** (Node, only for building): `cd editor && node build.mjs` (with the
  environment's `bin` on the PATH) writes `prose/ui/js/editor.js`, which is committed, so running
  prose needs no Node, and `prose/ui/js/editor-selftest.js`, the same with the self-test beside it,
  which isn't.
- **Tests:**
  - `node --test editor/tests`: document conversions and editing commands.
  - `python -m pytest tests`: typesetting, exports, files and citations.
  - `PROSE_SMOKE=1 PROSE_HOME=<scratch> PROSE_CACHE=<scratch> bin/prose`: the self-test, in a hidden
    window (70 checks, then 8 for the title bar: its name, and a double-click beside it zooming the
    window; and 9 for windows). Add `PROSE_SNAPSHOT=1` for pictures of the window
    (`PROSE_SNAPSHOT_ONLY=linked-table,supplement-nature` for just those). The whole self-test takes
    longer than its default limit of 120 s: add `PROSE_SMOKE_LIMIT=900`. `PROSE_SMOKE_SHOW=1`
    shows the window (a hidden one's timers are slowed off the Mac), and `PROSE_SMOKE_PROGRESS=1`
    prints each check as it starts.
  - On Windows and Linux, GitHub Actions runs all three
    ([`.github/workflows/tests.yml`](../.github/workflows/tests.yml)): on Linux in Qt on a virtual
    screen, on Windows in WebView2.
- **Where prose keeps things:** settings, versions and recovery copies in `~/Library/Application
  Support/prose` (Windows: `%APPDATA%\prose`; Linux: `~/.config/prose`), its cache in
  `~/Library/Caches/prose` (Windows: `%LOCALAPPDATA%\prose\Cache`; Linux: `~/.cache/prose`).
- **How it fits together:** [design.md](design.md). Typst was chosen as the typesetting engine
  after timing it against LaTeX: an edit reaches the pages in about a quarter of a second, a
  150-page thesis in about a third.

## The app running this folder's code

The app in Applications can run this folder's code live, as mosaic's does.
Link the folder into the `prose` environment once (`python -m pip install -e . --no-deps
--no-build-isolation`), then make the app with `python packaging/macos/make_app.py --dest /Applications`
(both with the `prose` environment's Python); changes here then take effect the next time prose opens.
(`tools/make_app.py` still makes the older `dist/prose.app`, which runs `bin/prose`.) On Windows, run `bin\prose.cmd`; on Linux, `bin/prose`.
