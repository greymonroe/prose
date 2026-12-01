"""The fonts the Font menu offers: common ones co-authors also have, limited to those Typst can use
on this computer, itself or a free look-alike (so the typeset pages and PDF use them too)."""
from __future__ import annotations

COMMON = ["Times New Roman", "Arial", "Helvetica", "Helvetica Neue", "Georgia", "Palatino", "Garamond", "Cambria",
          "Calibri", "Book Antiqua", "Baskerville", "Charter", "Verdana", "Tahoma", "Trebuchet MS", "Gill Sans",
          "Courier New"]
SIZES = [8, 9, 10, 10.5, 11, 12, 14, 16, 18, 20, 24, 28, 36, 48, 72]
# Free fonts that take the same room as the usual ones (Liberation, Tinos, Carlito… have the same
# measurements), or come closest, for a computer without them (Linux, mostly): the typeset pages and
# the editor use the first one there is, and the document still names the usual one, which a
# co-author's Word has
FALLBACKS = {
    "Times New Roman": ["Times", "Liberation Serif", "Tinos", "TeX Gyre Termes", "Nimbus Roman", "FreeSerif"],
    "Times": ["Times New Roman", "Liberation Serif", "Tinos", "TeX Gyre Termes", "Nimbus Roman", "FreeSerif"],
    "Arial": ["Helvetica", "Liberation Sans", "Arimo", "TeX Gyre Heros", "Nimbus Sans", "FreeSans"],
    "Helvetica": ["Arial", "Liberation Sans", "Arimo", "TeX Gyre Heros", "Nimbus Sans", "FreeSans"],
    "Helvetica Neue": ["Helvetica", "Arial", "Liberation Sans", "Arimo", "TeX Gyre Heros"],
    "Courier New": ["Courier", "Liberation Mono", "Cousine", "TeX Gyre Cursor", "Nimbus Mono PS", "FreeMono"],
    "Calibri": ["Carlito"],
    "Cambria": ["Caladea"],
    "Georgia": ["Gelasio"],
    "Palatino": ["Palatino Linotype", "Book Antiqua", "TeX Gyre Pagella", "P052", "URW Palladio L"],
    "Book Antiqua": ["Palatino Linotype", "Palatino", "TeX Gyre Pagella", "P052"],
    "Garamond": ["EB Garamond"],
    "Baskerville": ["Libre Baskerville"],
    "Charter": ["Bitstream Charter", "XCharter"],
    "Verdana": ["DejaVu Sans"],
}
_available: list[str] | None = None


def families(name: str) -> list[str]:
    """A font, then the look-alikes to use where it isn't installed."""
    return list(dict.fromkeys([name, *FALLBACKS.get(name, [])]))


def typst_list(name: str) -> str:
    """families() as the inside of a Typst array: "Arial", "Helvetica", …"""
    return ", ".join('"' + f.replace("\\", "\\\\").replace('"', '\\"') + '"' for f in families(name))


def available(installed: set[str] | None = None) -> list[str]:
    """The common fonts this computer can show, itself or a look-alike (installed: the families
    there are, lower case; Typst's, by default)."""
    global _available
    if installed is not None:
        return [f for f in COMMON if any(x.lower() in installed for x in families(f))]
    if _available is None:
        import typst
        _available = available({f.lower() for f in typst.Fonts().families()})
    return _available
