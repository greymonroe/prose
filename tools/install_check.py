#!/usr/bin/env python3
"""prose as an installer leaves it, opened (an installed prose has no self-test in its editor: its saying so is the sign the editor started, as in GitHub's check): labapp's installcheck. The pre-push hook runs it
(tools/githooks/pre-push; git config core.hooksPath tools/githooks), so a push whose package won't
start is stopped before GitHub's installer check would fail (27 Nov 2026). git push --no-verify skips it."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from prose._labapp import installcheck  # noqa: E402

sys.exit(installcheck.main("prose", ROOT, smoke={"PROSE_SMOKE": "1", "PROSE_SMOKE_LIMIT": "240"},
                           expect=["this build of the editor has no self-test in it", "ERRORS []"], stdin=sys.stdin))
