"""prose's hold menu in place of the Mac's accent menu (prose/app/macpresshold.py): set for prose
alone while it runs, other settings in the same place kept, and given back when switched off."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's accent menu")


def test_accent_menu_off_while_prose_menu_on_and_back():
    from Foundation import NSArgumentDomain, NSUserDefaults
    from prose.app import macpresshold
    d = NSUserDefaults.standardUserDefaults()
    before = dict(d.volatileDomainForName_(NSArgumentDomain) or {})
    try:
        # (another setting there, as the Mac's text suggestions might be: kept)
        d.removeVolatileDomainForName_(NSArgumentDomain)
        d.setVolatileDomain_forName_({**before, "ProseTestOther": True}, NSArgumentDomain)
        assert macpresshold.apply(True)
        assert macpresshold.mac_menu_on() is False
        assert d.boolForKey_("ProseTestOther")
        assert macpresshold.apply(False)
        assert "ApplePressAndHoldEnabled" not in dict(d.volatileDomainForName_(NSArgumentDomain))
        assert d.boolForKey_("ProseTestOther")
    finally:
        d.removeVolatileDomainForName_(NSArgumentDomain)
        d.setVolatileDomain_forName_(before, NSArgumentDomain)
