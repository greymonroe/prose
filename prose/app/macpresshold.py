"""The Mac's press-and-hold accent menu, turned off while prose's own hold menu is on.

prose's menu (editor/src/symbolkeys.js: hold m for µ, a for its accents then α and Å) has the
Mac's accents in it; with the Mac's menu on as well, holding a vowel would open both. The Mac
reads ApplePressAndHoldEnabled from the app's settings, so prose sets it for itself alone, for as
long as it runs: in the settings a program is started with (the argument domain, never written to
disk; the Mac's own setting and other apps are untouched). Settings ▸ "Hold a key for its symbols"
off gives the Mac's menu back (from the next start: the Mac reads it as prose starts).

Other keys there (the Mac's text suggestions, for one) are kept: the domain is read, changed and
set back as a whole.
"""
from __future__ import annotations

KEY = "ApplePressAndHoldEnabled"


def apply(own_menu: bool) -> bool:
    """Turn the Mac's accent menu off (own_menu True) or leave it as the Mac has it. True when it
    was set; False off the Mac or without AppKit's settings."""
    try:
        from Foundation import NSArgumentDomain, NSUserDefaults
    except ImportError:
        return False
    d = NSUserDefaults.standardUserDefaults()
    now = dict(d.volatileDomainForName_(NSArgumentDomain) or {})
    if own_menu:
        now[KEY] = False
    else:
        now.pop(KEY, None)
    d.removeVolatileDomainForName_(NSArgumentDomain)
    d.setVolatileDomain_forName_(now, NSArgumentDomain)
    return True


def mac_menu_on() -> bool:
    """Whether the Mac's own accent menu would open (its setting as prose sees it; on unless set)."""
    from Foundation import NSUserDefaults
    v = NSUserDefaults.standardUserDefaults().objectForKey_(KEY)
    return True if v is None else bool(v)
