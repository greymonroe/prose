"""Updates: prose looks for a newer version on GitHub, checks that it was signed with the
release key, and installs it with the new version's own installer once prose has closed.

A release (tools/release.py) carries the source ZIP people also install from, and release.json:
the version, the ZIP's SHA-256 and size and what changed, signed with the release key. Only the
keys listed in data/updates.json are trusted, so nobody else who can push to the repository can
send code to everyone's computer. prose's repository is public, so looking needs no sign-in.

Settings: `updates` ("auto": download in the background and install when prose quits;
"ask": say so and wait for a click; "off": don't look) and `update_channel` ("test" also takes
test versions, which are GitHub pre-releases). Going back stops at data/updates.json's
"self_updating_since": the versions before it can't update themselves.

The updater itself is the shared library's (_labapp/updates.py, `shared` here: looking, checking
the signature, downloading, starting the installer); this says what is prose's: its name, its
settings folder and data/updates.json.
"""
from __future__ import annotations

import os

from . import __version__
from ._labapp import updates as shared
from ._labapp.updates import (CHECK_EVERY, FIRST_LOOK, INSTALLER, LOCK, LOG, MANIFEST, MAX_TRIES, RESULT, Keystore,   # noqa: F401
                              UpdateError, Updater, api_base, cli, extract, http, install_kind, install_running,
                              key_id, mac_app_dir, parse_version, pick, pid_alive, release_view, settings,
                              sign_manifest, trusted_keys, updates_dir, verify_manifest, wait_for_install, web_base)

APP = "prose"
PACKAGE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(PACKAGE, "data", "updates.json")


def _settings_dir() -> str:
    """prose's settings folder (updates/ goes in it), with PROSE_HOME read when it's needed, as the
    tests set it."""
    if os.environ.get("PROSE_HOME"):
        return os.path.abspath(os.environ["PROSE_HOME"])
    from . import constants
    return constants.SETTINGS_DIR


def _prefs() -> dict:
    from .app.api import Api
    return Api().prefs_get()


shared.configure(app=APP, env="PROSE", version=__version__, settings_dir=_settings_dir, data=DATA,
                 package_dir=PACKAGE, prefs=_prefs)
