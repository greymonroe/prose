"""Publish a prose release: what the README's download button (releases/latest/download/prose.zip)
and the one-line installers (install.sh, install.ps1) download.

    python tools/release.py key new          make the release key (once): kept in this Mac's Keychain,
                                             with a backup for you to keep somewhere safe
    python tools/release.py key backup       show the backup again
    python tools/release.py key restore      put the key on this computer from its backup (a new computer)
    python tools/release.py key check        is the key here, and does prose trust it?
    python tools/release.py publish [VERSION] [--test] [--notes FILE] [--yes]
                                             release main as VERSION (default: the next patch version);
                                             --test makes it a test version, for testers only
    python tools/release.py promote VERSION  a test version goes to everyone
    python tools/release.py list             the releases, and how often each was downloaded

Run `key new`, `key backup` and `key restore` in your own Terminal window, not through Claude:
they show the private key, and anything shown in a Claude session is kept in its transcript.
The key needs the `cryptography` package in the environment this runs in.

A release is the repository at its tag as a ZIP, uploaded twice: as prose-<version>.zip and as
prose.zip, the fixed name the download button and the installers fetch from the newest release.
Beside them, release.json says the version, the ZIP's SHA-256 and size and what changed, signed
with the release key (the keys prose trusts are listed in prose/data/updates.json). prose doesn't
update itself yet; the signed releases are what its updater will check when it does. Each release
also sets the version in prose/__init__.py and the version and date in CITATION.cff and its copy,
prose/data/CITATION.cff.

For the tests and CI there are also `testkey` (a throwaway key in a file) and `local` (a release
from a folder, signed with that key, into tools/fake_github.py's folder).

The tool itself is the shared library's (prose/_labapp/release.py); this says it's for prose.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prose import __version__  # noqa: E402
from prose._labapp import release, updates  # noqa: E402
from prose._labapp.release import backup_text, from_backup, manifest_for, next_version, zip_tree  # noqa: E402,F401
from prose.constants import SETTINGS_DIR  # noqa: E402

# prose has no updater of its own yet (mosaic's is mosaic/updates.py): what releasing needs of the
# shared one is set here. The key is kept as "prose release key" (in the Keychain on a Mac), and
# its backup starts "prose-release-key-1:"; should prose be renamed, keep these two names (pass
# them to release.setup as key_service and backup_prefix, as mosaic does for FigAssemble's)
updates.configure(app="prose", env="PROSE", version=__version__, settings_dir=SETTINGS_DIR,
                  data=os.path.join(ROOT, "prose", "data", "updates.json"), package_dir=os.path.join(ROOT, "prose"))
release.setup("prose", ROOT, updates, self_updates=False)

if __name__ == "__main__":
    sys.exit(release.main())
