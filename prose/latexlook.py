"""A General document's own look in its LaTeX package: the fonts and sizes of its styles (Home ▸ Font's
"Use … for all … text": Normal, Title, Heading 1-3, Quote, Legend; its Font for Whole Document) and its theme (Layout ▸ Theme:
fonts, the Heading 1 colour, the title's alignment and weight, Heading 3 upright), as prose's pages
set them (journals.typst_variables, templates/screen.typ), so the LaTeX looks like the pages.

Only for the General template, and only when the document has a look of its own (its own styles, or
a theme other than Classic): a journal's LaTeX is its publisher's class, and a plain General
document keeps LaTeX's standard article (Latin Modern), as before.

The LaTeX is typeset with fontspec (Tectonic is XeTeX), which stops at a font this computer doesn't
have, so each font is taken as prose's pages take it: the font, else its look-alikes
(fonts.FALLBACKS), else the TeX Gyre font of its kind that every LaTeX has (Termes for a serif,
Heros for a sans serif, Cursor for a monospaced one), and the export says which it used."""
from __future__ import annotations

import re

from .fonts import FALLBACKS, families
from .journals import GENERAL, document_font, document_styles, journal

# The styles the look sets, and the LaTeX each changes (templates/general/journal.latex)
KEYS = ("normal", "title", "h1", "h2", "h3", "quote", "caption")
NAMES = {"normal": "Normal", "title": "Title", "h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3", "quote": "Quote",
         "caption": "Legend"}
# (LaTeX command names take letters only: \\proseheadonefont)
WORDS = {"title": "title", "h1": "headone", "h2": "headtwo", "h3": "headthree", "quote": "quote", "caption": "legend"}
# The TeX Gyre fonts LaTeX carries (fontspec loads them by file name)
GYRE = {"TeX Gyre Termes": "texgyretermes", "TeX Gyre Heros": "texgyreheros", "TeX Gyre Pagella": "texgyrepagella",
        "TeX Gyre Cursor": "texgyrecursor", "TeX Gyre Schola": "texgyreschola", "TeX Gyre Bonum": "texgyrebonum"}
SANS = {"Arial", "Helvetica", "Helvetica Neue", "Calibri", "Verdana", "Tahoma", "Trebuchet MS", "Gill Sans", "Segoe UI"}
MONO = {"Courier New", "Courier", "Consolas", "Menlo"}
_installed: dict | None = None


def installed() -> dict[str, list[tuple]]:
    """The font families this computer has, as Typst finds them (not the fonts Typst carries itself,
    which LaTeX can't see): {family, lower case: [(family, style, weight, stretch, file, index)]}."""
    global _installed
    if _installed is None:
        import typst
        own = {f.lower() for f in typst.Fonts(include_system_fonts=False).families()}
        _installed = {}
        for f in typst.Fonts().fonts():
            if f.family.lower() not in own:
                _installed.setdefault(f.family.lower(), []).append((f.family, f.style, f.weight, f.stretch, f.path, f.index))
    return _installed


def full_name(path: str, index: int = 0) -> str | None:
    """A font file's full name for one of its faces ("Helvetica Neue Bold"; a .ttc holds several),
    from its name table; None if it can't be read."""
    import struct
    try:
        with open(path, "rb") as fh:
            def at(pos: int, n: int) -> bytes:
                fh.seek(pos)
                return fh.read(n)
            base = 0
            if at(0, 4) == b"ttcf":
                base = struct.unpack(">I", at(12 + 4 * index, 4))[0]
            count = struct.unpack(">H", at(base + 4, 2))[0]
            table = None
            for i in range(count):
                tag, _, off, _ = struct.unpack(">4sIII", at(base + 12 + 16 * i, 16))
                if tag == b"name":
                    table = off
            if table is None:
                return None
            _, n, strings = struct.unpack(">HHH", at(table, 6))
            found = {}
            for i in range(n):
                plat, enc, lang, nid, length, off = struct.unpack(">HHHHHH", at(table + 6 + 12 * i, 12))
                if nid == 4 and (plat, lang) in ((3, 0x409), (1, 0)):
                    raw = at(table + strings + off, length)
                    found[plat] = raw.decode("utf-16-be" if plat == 3 else "mac_roman", "replace")
            return found.get(3) or found.get(1)
    except (OSError, struct.error):
        return None


def _face_options(faces: list[tuple]) -> str:
    """fontspec's options naming a family's bold, italic and bold italic faces by their full names:
    left to the system, XeTeX on a Mac takes Helvetica Neue's bold italic for its bold at 12 pt."""
    def pick(italic: bool, weight: int):
        got = [f for f in faces if (f[1] != "normal") == italic and abs(f[3] - 1) < 0.01]
        got = [f for f in got if (f[2] >= 600) == (weight >= 600)]
        return min(got, key=lambda f: abs(f[2] - weight), default=None)
    opts = []
    for key, italic, weight in (("BoldFont", False, 700), ("ItalicFont", True, 400), ("BoldItalicFont", True, 700)):
        face = pick(italic, weight)
        name = full_name(face[4], face[5]) if face else None
        if name:
            opts.append(f"{key}={{{_clean(name)}}}")
    return f"[{','.join(opts)}]" if opts else ""


def has_look(settings: dict) -> bool:
    """A General document with a look of its own: its own font or size for a style, or a theme."""
    if (settings.get("journal") or "nature") != GENERAL:
        return False
    own = any(v and (v.get("font") or v.get("size")) for v in (settings.get("styles") or {}).values())
    return own or bool(document_font(settings)) or bool(settings.get("look"))


def styles_of(settings: dict) -> dict:
    """Each style's font and size on the document's pages: General's, the theme's legend font and size
    (unless the document has its own), the document's own."""
    own = document_styles(settings, GENERAL)   # (its font for the whole document, then each style's own)
    look = settings.get("look") or {}
    base = journal(GENERAL)["styles"]
    out = {k: {**base.get(k, base["normal"]), **(own.get(k) or {})} for k in KEYS}
    for prop in ("font", "size"):
        if look.get(f"caption-{prop}") and not (own.get("caption") or {}).get(prop):
            out["caption"][prop] = look[f"caption-{prop}"]
    return out


def resolve(name: str, have: set[str] | None = None) -> tuple[str, str]:
    """A font for fontspec: (its argument, "{Georgia}" or a TeX Gyre file with its options; the font
    used), the font itself or a look-alike this computer has, else the TeX Gyre font of its kind."""
    have = installed() if have is None else have   # (or, in the tests, a set of families)
    for f in families(name):
        if f.lower() in have:
            faces = have[f.lower()] if isinstance(have, dict) else []
            family = faces[0][0] if faces else f
            return "{" + _clean(family) + "}" + _face_options(faces), family
    gyre = next((f for f in families(name) if f in GYRE), None)
    if gyre is None:
        kinds = {name, *FALLBACKS.get(name, [])}
        gyre = "TeX Gyre Cursor" if kinds & MONO else "TeX Gyre Heros" if kinds & SANS else "TeX Gyre Termes"
    return "{" + GYRE[gyre] + "}[Extension=.otf,UprightFont=*-regular,BoldFont=*-bold,ItalicFont=*-italic,BoldItalicFont=*-bolditalic]", gyre


def _clean(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9 .\-]", "", name)


def _pt(v) -> str:
    return f"{float(v):g}"


def _size(v) -> str:
    """\\fontsize with LaTeX's usual 1.2 leading, in the points prose's pages and Word use (LaTeX's
    "bp": its own "pt" is 1/72.27 inch)."""
    return f"\\fontsize{{{_pt(v)}bp}}{{{_pt(round(float(v) * 1.2, 2))}bp}}\\selectfont"


def latex_look(settings: dict, have: set[str] | None = None) -> tuple[str, list[str]]:
    """The preamble for a General document's look (templates/general/journal.latex's prose-look), and
    the notes for the export panel (a font this computer doesn't have, and what was used instead).
    ("", []) when it has no look of its own."""
    if not has_look(settings):
        return "", []
    look = settings.get("look") or {}
    st = styles_of(settings)
    notes: list[str] = []
    fonts: dict[str, str] = {}
    used: dict[str, str] = {}
    for key in KEYS:
        name = st[key].get("font") or "Times New Roman"
        if name not in used:
            spec, got = resolve(name, have)
            used[name] = got
            fonts[name] = spec
            if got.lower() != name.lower():
                notes.append(f"{name} isn't on this computer: the LaTeX uses {got} in its place")
    out = ["%% prose: this document's own look (its styles and theme), as on prose's pages",
           f"\\setmainfont{fonts[st['normal'].get('font') or 'Times New Roman']}"]
    fam = {}
    for key in KEYS[1:]:
        name = st[key].get("font") or "Times New Roman"
        fam[key] = f"\\prose{WORDS[key]}font"
        out.append(f"\\newfontfamily{fam[key]}{fonts[name]}")
    normal = float(st["normal"].get("size") or 12)
    out.append(f"\\makeatletter\\renewcommand\\normalsize{{\\@setfontsize\\normalsize{{{_pt(normal)}bp}}{{{_pt(round(normal * 1.2, 2))}bp}}}}\\makeatother")
    out.append("\\normalsize")
    color = look.get("h1-color")
    hexa = color.lstrip("#").upper() if isinstance(color, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", color) else None
    out.append("\\usepackage{xcolor}")
    out.append("\\usepackage{titlesec}")
    for key, cmd, extra in (("h1", "section", f"\\color[HTML]{{{hexa}}}" if hexa else ""), ("h2", "subsection", ""),
                            ("h3", "subsubsection", "" if look.get("h3-italic") is False else "\\itshape")):
        out.append(f"\\titleformat{{\\{cmd}}}{{\\normalfont{fam[key]}{_size(st[key]['size'])}\\bfseries{extra}}}{{\\the{cmd}}}{{1em}}{{}}")
    # (the title: its font, size, weight and alignment; the authors and addresses under it as the pages
    # have them. At \begin{document}, after authblk)
    align = "\\raggedright" if look.get("title-align") == "left" else "\\centering"
    weight = "" if look.get("title-bold") is False else "\\bfseries"
    out.append("\\makeatletter\\AtBeginDocument{%\n"
               "  \\renewcommand\\@maketitle{\\newpage\\null\\vskip 2em"
               f"{{{align}{fam['title']}{_size(st['title']['size'])}{weight}\\@title\\par}}"
               "\\vskip 1.5em{\\centering\\lineskip .5em\\begin{tabular}[t]{c}\\@author\\end{tabular}\\par}\\par\\vskip 1.5em}%\n"
               "  \\renewcommand\\Authfont{\\normalsize}\\renewcommand\\Affilfont{\\fontsize{10bp}{12bp}\\selectfont}%\n"
               f"  \\DeclareCaptionFont{{prose}}{{{fam['caption']}{_size(st['caption']['size'])}}}\\captionsetup{{font=prose}}%\n"
               f"  \\AtBeginEnvironment{{quote}}{{{fam['quote']}{_size(st['quote']['size'])}}}}}\\makeatother")
    return "\n".join(out), notes
