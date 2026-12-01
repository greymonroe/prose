"""Word's pages, estimated: where Microsoft Word puts each paragraph of a .docx (its page, column and
height on the page), worked out here as Word lays text out, so a Word export can place each figure
where Word will have room for it (exporting.word_float_figures).

What is followed: each section's page, margins and columns (continuous, new-page and new-column
starts, columns balanced above a continuous break); each paragraph's style (style chain, document
defaults, direct formatting), its spacing before and after (none before at the top of a column),
line spacing (single as the font's own line height, multiple, at least, exactly), indents, Keep with
next, Keep lines together, Widow/Orphan control and Page break before; each line broken as Word breaks
it (at spaces and after hyphens and dashes, the first word that doesn't fit going to the next line),
measured with the fonts' own widths; pictures in the text, line and page breaks, run-in headings,
equations (roughly), tables (row by row) and floating frames at the top or bottom of a page or column.

It is an estimate: a line or two either way on a page is usual. The fonts are read from this computer
(Microsoft Word's own, the system's), with a fallback of average widths where a font isn't found."""
from __future__ import annotations

import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def q(tag: str) -> str:
    """w:tag as ElementTree names it."""
    ns, _, name = tag.partition(":")
    return "{" + {"w": W, "m": M, "wp": WP, "a": A, "mc": MC}[ns] + "}" + name


def _on(el) -> bool:
    """A Word on/off property (<w:b/>, <w:b w:val="0"/>)."""
    if el is None:
        return False
    v = el.get(q("w:val"))
    return v not in ("0", "false", "off")


def _tw(el, name: str, default: float = 0.0) -> float:
    """An attribute in twentieths of a point, in points."""
    if el is None:
        return default
    v = el.get(q("w:" + name))
    try:
        return float(v) / 20 if v is not None else default
    except ValueError:
        return default


# 1. Fonts: each family's files on this computer, their widths and line height
FONT_DIRS = [
    "/Applications/Microsoft Word.app/Contents/Resources/DFonts",
    "/System/Library/Fonts/Supplemental", "/System/Library/Fonts", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
    os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
    os.path.expanduser("~/AppData/Local/Microsoft/Windows/Fonts"),
    "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"), os.path.expanduser("~/.local/share/fonts"),
]
# (a family not on this computer: the one with the same widths, else a sans or serif one like it)
LIKE = {"times new roman": ["times", "liberation serif", "tinos"], "times": ["times new roman", "liberation serif"],
        "arial": ["helvetica", "liberation sans", "arimo"], "helvetica": ["arial", "liberation sans", "arimo"],
        "calibri": ["carlito"], "cambria": ["caladea"], "courier new": ["courier", "liberation mono", "cousine"],
        "century schoolbook": ["new century schoolbook", "tex gyre schola", "georgia"]}


def _like(family: str) -> list[str]:
    """A family's look-alikes, lower case: LIKE's, then the ones the typeset pages use (fonts.py
    FALLBACKS: Palatino Linotype for Palatino on Windows, Liberation and the like on Linux)."""
    from .fonts import FALLBACKS
    pages = next((v for k, v in FALLBACKS.items() if k.lower() == family), [])
    return list(dict.fromkeys([*LIKE.get(family, []), *(f.lower() for f in pages)]))


SERIF_HINTS = ("times", "roman", "serif", "georgia", "garamond", "palatino", "cambria", "schoolbook", "minion", "baskerville",
               "charter", "book", "caslon", "cmu", "latin modern")


def _name_table(path: str, index: int = 0) -> tuple[str, str] | None:
    """A font file's family and style names (the typographic ones where it has them)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(12)
            if head[:4] == b"ttcf":
                fh.seek(12 + 4 * index)
                off = struct.unpack(">I", fh.read(4))[0]
                fh.seek(off)
                head = fh.read(12)
            else:
                off = 0
            num = struct.unpack(">H", head[4:6])[0]
            tables = {}
            for _ in range(num):
                tag, _cs, toff, ln = struct.unpack(">4sIII", fh.read(16))
                tables[tag] = (toff, ln)
            if b"name" not in tables:
                return None
            toff, ln = tables[b"name"]
            fh.seek(toff)
            data = fh.read(ln)
    except (OSError, struct.error):
        return None
    try:
        _fmt, count, strings = struct.unpack(">HHH", data[:6])
        names = {}
        for k in range(count):
            pid, eid, lid, nid, length, noff = struct.unpack(">HHHHHH", data[6 + 12 * k:18 + 12 * k])
            if nid not in (1, 2, 16, 17):
                continue
            raw = data[strings + noff:strings + noff + length]
            if pid == 3 or pid == 0:
                s = raw.decode("utf-16-be", "ignore")
            elif pid == 1 and lid == 0:
                s = raw.decode("mac_roman", "ignore")
            else:
                continue
            if nid not in names or (pid == 3 and lid == 0x409):
                names[nid] = s
    except struct.error:
        return None
    fam = names.get(16) or names.get(1)
    sub = names.get(17) or names.get(2) or "Regular"
    return (fam, sub) if fam else None


_FONT_INDEX: dict | None = None


def font_index() -> dict:
    """{(family lower case, bold, italic): (path, index in a collection)} for this computer's fonts."""
    global _FONT_INDEX
    if _FONT_INDEX is not None:
        return _FONT_INDEX
    found: dict = {}
    for d in FONT_DIRS:
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for f in files:
                ext = f.lower().rsplit(".", 1)[-1]
                if ext not in ("ttf", "otf", "ttc"):
                    continue
                path = os.path.join(root, f)
                for idx in range(4 if ext == "ttc" else 1):
                    nm = _name_table(path, idx)
                    if not nm:
                        break
                    fam, sub = nm
                    s = sub.lower()
                    bold = "bold" in s or "black" in s or "heavy" in s
                    italic = "italic" in s or "oblique" in s
                    if any(w in s for w in ("light", "thin", "medium", "semibold", "condensed", "narrow", "demi")) and not bold:
                        continue
                    found.setdefault((fam.lower(), bold, italic), (path, idx))
    _FONT_INDEX = found
    return found


class Font:
    """A font's widths (points per point of size) and its single line height."""
    _cache: dict = {}

    def __init__(self, path: str | None, index: int = 0):
        self.path = path
        self.pil = None
        self.line = 1.15      # (single line spacing, per point of size)
        self.ascent = 0.9
        self.widths: dict = {}
        if path:
            try:
                from PIL import ImageFont
                self.pil = ImageFont.truetype(path, 1000, index=index, layout_engine=ImageFont.Layout.BASIC)
                self.line, self.ascent = _line_height(path, index)
            except Exception:   # noqa: BLE001 (an odd font file: average widths)
                self.pil = None

    @classmethod
    def get(cls, family: str, bold: bool, italic: bool) -> "Font":
        key = (family.lower(), bold, italic)
        if key not in cls._cache:
            idx = font_index()
            hit = None
            for fam in [family.lower(), *_like(family.lower())]:
                hit = idx.get((fam, bold, italic)) or idx.get((fam, bold, False)) or idx.get((fam, False, italic)) or idx.get((fam, False, False))
                if hit:
                    break
            if not hit:
                serif = any(h in family.lower() for h in SERIF_HINTS)
                for fam in (["times new roman", *_like("times new roman")] if serif else ["arial", *_like("arial")]):
                    hit = idx.get((fam, bold, italic)) or idx.get((fam, False, False))
                    if hit:
                        break
            cls._cache[key] = Font(*hit) if hit else Font(None)
        return cls._cache[key]

    def width(self, text: str) -> float:
        """The text's advance, per point of size."""
        w = self.widths.get(text)
        if w is None:
            if self.pil is not None:
                try:
                    w = self.pil.getlength(text) / 1000.0
                except Exception:   # noqa: BLE001
                    w = 0.5 * len(text)
            else:
                w = 0.5 * len(text)
            if len(self.widths) < 200_000:
                self.widths[text] = w
        return w


def _line_height(path: str, index: int) -> tuple[float, float]:
    """Word's single line for a font, per point of size: its ascender, descender and line gap (hhea),
    and its ascent."""
    with open(path, "rb") as fh:
        data = fh.read()
    off = 0
    if data[:4] == b"ttcf":
        off = struct.unpack(">I", data[12 + 4 * index:16 + 4 * index])[0]
    num = struct.unpack(">H", data[off + 4:off + 6])[0]
    tables = {}
    for k in range(num):
        tag, _cs, toff, ln = struct.unpack(">4sIII", data[off + 12 + 16 * k:off + 28 + 16 * k])
        tables[tag] = toff
    upm = struct.unpack(">H", data[tables[b"head"] + 18:tables[b"head"] + 20])[0]
    h = tables[b"hhea"]
    asc, desc, gap = struct.unpack(">hhh", data[h + 4:h + 10])
    if b"OS/2" in tables:
        o = tables[b"OS/2"]
        wasc, wdesc = struct.unpack(">HH", data[o + 74:o + 78])
        # (Word: the Windows ascent and descent, with the line gap that's left over)
        extra = max(0, asc - desc + gap - wasc - wdesc)
        return (wasc + wdesc + extra) / upm, wasc / upm
    return (asc - desc + gap) / upm, asc / upm


# 2. Styles: a paragraph's and a run's properties as Word works them out
@dataclass
class RunLook:
    font: str = "Times New Roman"
    size: float = 11.0
    bold: bool = False
    italic: bool = False
    caps: bool = False
    small_caps: bool = False
    hidden: bool = False
    script: str = ""        # "superscript", "subscript"
    spacing: float = 0.0    # (character spacing, points)

    def font_obj(self) -> Font:
        return Font.get(self.font, self.bold, self.italic)

    def shown_size(self) -> float:
        return self.size * (0.65 if self.script else 1.0)


@dataclass
class ParaLook:
    before: float = 0.0
    after: float = 0.0
    line: float = 240.0
    rule: str = "auto"
    left: float = 0.0
    right: float = 0.0
    first: float = 0.0     # (first line indent; negative: hanging)
    keep_next: bool = False
    keep_lines: bool = False
    widow: bool = True      # (Word applies Widow/Orphan control unless a style turns it off)
    page_break: bool = False
    contextual: bool = False
    style: str = ""
    justified: bool = False
    squeeze: bool = False   # (Word 2013's layout, compatibility mode 15: justified lines may squeeze their spaces)


class Styles:
    def __init__(self, styles_xml: bytes | None, theme_xml: bytes | None = None):
        self.by_id: dict = {}
        self.default_para = None
        self.default_char = None
        self.doc_ppr = None
        self.doc_rpr = None
        self.theme = {"minor": "Calibri", "major": "Calibri Light"}
        self.squeeze = False
        if theme_xml:
            try:
                t = ET.fromstring(theme_xml)
                for kind in ("minor", "major"):
                    el = t.find(f".//{q('a:' + kind + 'Font')}/{q('a:latin')}")
                    if el is not None and el.get("typeface"):
                        self.theme[kind] = el.get("typeface")
            except ET.ParseError:
                pass
        if not styles_xml:
            return
        root = ET.fromstring(styles_xml)
        dd = root.find(q("w:docDefaults"))
        if dd is not None:
            self.doc_ppr = dd.find(f"{q('w:pPrDefault')}/{q('w:pPr')}")
            self.doc_rpr = dd.find(f"{q('w:rPrDefault')}/{q('w:rPr')}")
        for st in root.findall(q("w:style")):
            sid = st.get(q("w:styleId"))
            self.by_id[sid] = st
            if st.get(q("w:default")) in ("1", "true"):
                if st.get(q("w:type")) == "paragraph":
                    self.default_para = sid
                elif st.get(q("w:type")) == "character":
                    self.default_char = sid

    def chain(self, sid: str | None) -> list:
        """A style and those it's based on, the base first."""
        out, seen = [], set()
        while sid and sid in self.by_id and sid not in seen:
            seen.add(sid)
            st = self.by_id[sid]
            out.insert(0, st)
            b = st.find(q("w:basedOn"))
            sid = b.get(q("w:val")) if b is not None else None
        return out

    def para_style(self, sid: str | None) -> str | None:
        return sid if sid in self.by_id else self.default_para

    def para_look(self, ppr) -> tuple[ParaLook, list]:
        """The paragraph's look and its rPr layers (for its runs), from the defaults, its style and its own pPr."""
        sid = None
        if ppr is not None:
            ps = ppr.find(q("w:pStyle"))
            sid = ps.get(q("w:val")) if ps is not None else None
        sid = self.para_style(sid)
        layers = [self.doc_ppr] + [s.find(q("w:pPr")) for s in self.chain(sid)] + [ppr]
        look = ParaLook(style=sid or "", squeeze=self.squeeze)
        for p in layers:
            if p is None:
                continue
            sp = p.find(q("w:spacing"))
            if sp is not None:
                if sp.get(q("w:before")) is not None:
                    look.before = _tw(sp, "before")
                if sp.get(q("w:after")) is not None:
                    look.after = _tw(sp, "after")
                if sp.get(q("w:line")) is not None:
                    look.line = float(sp.get(q("w:line")))
                    look.rule = sp.get(q("w:lineRule")) or "auto"
            ind = p.find(q("w:ind"))
            if ind is not None:
                for a, k in (("left", "left"), ("start", "left"), ("right", "right"), ("end", "right")):
                    if ind.get(q("w:" + a)) is not None:
                        setattr(look, k, _tw(ind, a))
                if ind.get(q("w:firstLine")) is not None:
                    look.first = _tw(ind, "firstLine")
                if ind.get(q("w:hanging")) is not None:
                    look.first = -_tw(ind, "hanging")
            jc = p.find(q("w:jc"))
            if jc is not None:
                look.justified = jc.get(q("w:val")) in ("both", "distribute")
            for name, attr in (("keepNext", "keep_next"), ("keepLines", "keep_lines"), ("widowControl", "widow"),
                               ("pageBreakBefore", "page_break"), ("contextualSpacing", "contextual")):
                el = p.find(q("w:" + name))
                if el is not None:
                    setattr(look, attr, _on(el))
        rlayers = [self.doc_rpr] + [s.find(q("w:rPr")) for s in self.chain(sid)]
        return look, rlayers

    def run_look(self, layers: list, rpr) -> RunLook:
        rstyle = None
        if rpr is not None:
            rs = rpr.find(q("w:rStyle"))
            rstyle = rs.get(q("w:val")) if rs is not None else None
        chain = self.chain(rstyle) if rstyle else (self.chain(self.default_char) if self.default_char else [])
        look = RunLook()
        for r in layers + [s.find(q("w:rPr")) for s in chain] + [rpr]:
            if r is None:
                continue
            f = r.find(q("w:rFonts"))
            if f is not None:
                name = f.get(q("w:ascii")) or f.get(q("w:hAnsi"))
                theme = f.get(q("w:asciiTheme")) or f.get(q("w:hAnsiTheme"))
                if name:
                    look.font = name
                elif theme:
                    look.font = self.theme["major" if theme.startswith("major") else "minor"]
            sz = r.find(q("w:sz"))
            if sz is not None and sz.get(q("w:val")):
                try:
                    look.size = float(sz.get(q("w:val"))) / 2
                except ValueError:
                    pass
            for name, attr in (("b", "bold"), ("i", "italic"), ("caps", "caps"), ("smallCaps", "small_caps"), ("vanish", "hidden")):
                el = r.find(q("w:" + name))
                if el is not None:
                    setattr(look, attr, _on(el))
            va = r.find(q("w:vertAlign"))
            if va is not None:
                look.script = "" if va.get(q("w:val")) == "baseline" else (va.get(q("w:val")) or "")
            sp = r.find(q("w:spacing"))
            if sp is not None:
                look.spacing = _tw(sp, "val")
        return look


# 3. A paragraph as pieces (text in one look, pictures, breaks), then as lines
@dataclass
class Piece:
    kind: str            # "text", "pic", "br", "page", "col", "tab", "math"
    text: str = ""
    look: RunLook | None = None
    w: float = 0.0       # (a picture's or an equation's size, points)
    h: float = 0.0


BREAK_AFTER = "-\u2013\u2014\u00ad\u200b"
JUSTIFIED_SPACE = 0.75


def _pieces(p, styles: Styles, layers: list) -> list[Piece]:
    """A paragraph's pieces in reading order, as shown with no markup (deleted text and comments left out)."""
    out: list[Piece] = []
    field = [0, 0]   # (0: shown, 1: inside a field's code; the pieces when its result started)

    def run(r):
        rpr = r.find(q("w:rPr"))
        look = styles.run_look(layers, rpr)
        for c in r:
            tag = c.tag
            if tag == q("w:fldChar"):
                t = c.get(q("w:fldCharType"))
                if t == "begin":
                    field[0] = 1
                elif t == "separate":
                    field[0], field[1] = 0, len(out)
                elif t == "end":
                    if field[0] or len(out) == field[1]:
                        out.append(Piece("text", "9", look))   # (a field shown with no result in the file: Word fills it in, PAGE)
                    field[0] = 0
                continue
            if field[0]:
                continue
            if tag == q("w:t"):
                if not look.hidden and c.text:
                    out.append(Piece("text", c.text, look))
            elif tag == q("w:tab") or tag == q("w:ptab"):
                out.append(Piece("tab", "", look))
            elif tag == q("w:br") or tag == q("w:cr"):
                t = c.get(q("w:type"))
                out.append(Piece("page" if t == "page" else "col" if t == "column" else "br", "", look))
            elif tag in (q("w:noBreakHyphen"),):
                out.append(Piece("text", "\u2011", look))
            elif tag == q("w:softHyphen"):
                out.append(Piece("text", "\u00ad", look))
            elif tag == q("w:sym"):
                out.append(Piece("text", "x", look))
            elif tag == q("w:footnoteReference") or tag == q("w:endnoteReference"):
                out.append(Piece("text", "1", RunLook(**{**look.__dict__, "script": "superscript"})))
            elif tag == q("w:pict"):
                out.append(Piece("text", "", look))   # (a rule or shape: a line of the run's size)
            elif tag == q("w:drawing"):
                inl = c.find(q("wp:inline"))
                if inl is not None:
                    ext = inl.find(q("wp:extent"))
                    if ext is not None:
                        out.append(Piece("pic", "", look, int(ext.get("cx", 0)) / 12700, int(ext.get("cy", 0)) / 12700))
            elif tag == q("mc:AlternateContent"):
                ch = c.find(q("mc:Choice"))
                if ch is not None:
                    fake = ET.Element(q("w:r"))
                    if rpr is not None:
                        fake.append(rpr)
                    for x in ch:
                        fake.append(x)
                    run(fake)

    def walk(el):
        for c in el:
            tag = c.tag
            if tag == q("w:r"):
                run(c)
            elif tag in (q("w:del"), q("w:moveFrom"), q("w:pPr"), q("m:oMathPara")):
                continue
            elif tag == q("m:oMath"):
                text = "".join(t.text or "" for t in c.iter(q("m:t")))
                look = styles.run_look(layers, None)
                tall = any(True for _ in c.iter(q("m:f"))) or any(True for _ in c.iter(q("m:nary")))
                out.append(Piece("math", text, look, look.font_obj().width(text) * look.size * 1.05,
                                 look.size * (2.2 if tall else 1.2)))
            elif tag == q("w:fldSimple") or tag in (q("w:hyperlink"), q("w:ins"), q("w:moveTo"), q("w:smartTag"), q("w:customXml"),
                                                    q("w:sdt"), q("w:sdtContent"), q("w:dir"), q("w:bdo")):
                walk(c)
    walk(p)
    return out


@dataclass
class Line:
    h: float
    kind: str = "text"   # "page", "col": a break after this line


def _font_line(look: RunLook) -> float:
    return look.font_obj().line * look.size


def lines_of(pieces: list[Piece], width: float, look: ParaLook, mark: RunLook) -> list[Line]:
    """The paragraph broken into lines as Word breaks it, each line's height."""
    words: list[list] = []   # [width, trailing space width, natural height, kind, pic height]
    # (justified text in Word 2013's layout: Word fits a line whose spaces, squeezed to three quarters,
    # fit; measured on Word's own line breaks. An older layout doesn't squeeze them)
    squeeze = JUSTIFIED_SPACE if look.justified and look.squeeze else 1.0
    cur = None

    def new_word():
        nonlocal cur
        cur = [0.0, 0.0, 0.0, "text", 0.0]
        words.append(cur)
    new_word()
    for pc in pieces:
        if pc.kind in ("br", "page", "col"):
            cur[3] = pc.kind
            new_word()
            continue
        if pc.kind == "pic":
            if cur[0] or cur[1]:
                new_word()
            cur[0], cur[4] = pc.w, pc.h
            cur[2] = max(cur[2], _font_line(pc.look))
            new_word()
            continue
        if pc.kind == "math":
            cur[0] += pc.w
            cur[2] = max(cur[2], pc.h * 1.0)
            continue
        if pc.kind == "tab":
            cur[0] += 36.0 - (cur[0] % 36.0) if cur[0] else 36.0
            continue
        lk = pc.look
        f = lk.font_obj()
        size = lk.shown_size()
        h = _font_line(RunLook(font=lk.font, size=lk.size, bold=lk.bold, italic=lk.italic))
        if not pc.text:
            cur[2] = max(cur[2], h)
            continue
        text = pc.text.upper() if lk.caps else pc.text
        # (split at spaces and after hyphens and dashes)
        for tok in re.findall(r"[^ \-\u2013\u2014\u00ad\u200b]*[\-\u2013\u2014\u00ad\u200b]?| +", text):
            if not tok:
                continue
            if tok[0] == " ":
                cur[1] += f.width(tok) * size * squeeze + lk.spacing * len(tok)
                new_word()
                continue
            if cur[1]:   # (a word after spaces in an earlier piece)
                new_word()
            sz = size * (0.8 if lk.small_caps and tok.islower() else 1.0)
            cur[0] += f.width(tok.replace("\u00ad", "")) * sz + lk.spacing * len(tok)
            cur[2] = max(cur[2], h)
            if tok[-1] in BREAK_AFTER:
                new_word()
    mult = look.line / 240.0 if look.rule == "auto" else 1.0
    base = _font_line(mark)

    def height(natural: float, pic: float) -> float:
        nat = max(natural, base if natural == 0 else 0)
        if pic:
            nat = max(nat, pic + 0.25 * base)
        if look.rule == "exact":
            return look.line / 20.0
        if look.rule == "atLeast":
            return max(look.line / 20.0, nat)
        return nat * mult if not pic else max(nat, nat - 0.25 * base + base * (mult - 1.0) + 0.25 * base)
    lines: list[Line] = []
    avail = width - look.left - look.right
    first = True
    x, nat, pic = 0.0, 0.0, 0.0
    started = False
    for wd in words:
        wdw, sp, h, kind, ph = wd
        room = avail - (look.first if first else 0.0)
        if started and wdw and x + wdw > room + 0.01:
            lines.append(Line(height(nat, pic)))
            first, x, nat, pic = False, 0.0, 0.0, 0.0
            room = avail
            # (a word longer than the line: broken where it reaches the edge)
            while wdw > room > 0 and not ph:
                lines.append(Line(height(h, ph)))
                wdw -= room
        if wdw or sp:
            started = True
        x += wdw + sp
        nat = max(nat, h)
        pic = max(pic, ph)
        if kind in ("br", "page", "col"):
            lines.append(Line(height(nat, pic), kind if kind != "br" else "text"))
            first, x, nat, pic = False, 0.0, 0.0, 0.0
            started = False
    if started or not lines:
        lines.append(Line(height(nat, pic)))
    return lines


# 4. The body as blocks: paragraphs, table rows, section ends
@dataclass
class Section:
    width: float = 612.0
    height: float = 792.0
    top: float = 72.0
    bottom: float = 72.0
    left: float = 72.0
    right: float = 72.0
    header: float = 36.0       # (the header's and footer's distance from the page's edge)
    footer: float = 36.0
    cols: int = 1
    gap: float = 36.0
    col_widths: list = field(default_factory=list)
    start: str = "nextPage"
    title_pg: bool = False
    refs: dict = field(default_factory=dict)   # {"header-default": part name, "footer-first": ...}
    heights: dict = field(default_factory=dict)  # {"header-default": points, ...}: filled in by Doc

    @property
    def text_width(self) -> float:
        return self.width - self.left - self.right

    def col_width(self, c: int = 0) -> float:
        if self.col_widths:
            return self.col_widths[min(c, len(self.col_widths) - 1)]
        return (self.text_width - (self.cols - 1) * self.gap) / self.cols

    def body_top(self, first: bool) -> float:
        """Where the text starts on a page: the top margin, or lower where the header reaches below it."""
        h = self.heights.get("header-first" if first and self.title_pg else "header-default", 0.0)
        return max(self.top, self.header + h)

    def body_bottom(self, first: bool) -> float:
        h = self.heights.get("footer-first" if first and self.title_pg else "footer-default", 0.0)
        return self.height - max(self.bottom, self.footer + h)


def section_of(sp, rels: dict | None = None) -> Section:
    s = Section()
    if sp is None:
        return s
    sz = sp.find(q("w:pgSz"))
    if sz is not None:
        s.width, s.height = _tw(sz, "w", 612.0), _tw(sz, "h", 792.0)
    mg = sp.find(q("w:pgMar"))
    if mg is not None:
        s.top, s.bottom = abs(_tw(mg, "top", 72.0)), abs(_tw(mg, "bottom", 72.0))
        s.left, s.right = _tw(mg, "left", 72.0) + _tw(mg, "gutter"), _tw(mg, "right", 72.0)
        s.header, s.footer = _tw(mg, "header", 36.0), _tw(mg, "footer", 36.0)
    cols = sp.find(q("w:cols"))
    if cols is not None:
        try:
            s.cols = max(1, int(cols.get(q("w:num")) or 1))
        except ValueError:
            s.cols = 1
        s.gap = _tw(cols, "space", 36.0)
        each = [_tw(c, "w") for c in cols.findall(q("w:col"))]
        if cols.get(q("w:equalWidth")) in ("0", "false") and len(each) == s.cols:
            s.col_widths = each
    t = sp.find(q("w:type"))
    if t is not None:
        s.start = t.get(q("w:val")) or "nextPage"
    s.title_pg = _on(sp.find(q("w:titlePg")))
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for kind in ("header", "footer"):
        for ref in sp.findall(q("w:" + kind + "Reference")):
            target = (rels or {}).get(ref.get(rid))
            if target:
                s.refs[f"{kind}-{ref.get(q('w:type')) or 'default'}"] = target
    return s


@dataclass
class Block:
    """A paragraph (or a table row) to lay out: its lines and how it's kept."""
    index: int                  # (its place among the body's elements)
    look: ParaLook
    pieces: list
    mark: RunLook
    lines_at: dict = field(default_factory=dict)   # {width: [Line]}
    row: bool = False           # (a table row: one unbreakable piece)
    row_h: float = 0.0
    empty_mark: bool = False    # (an empty section-break paragraph: no height)
    run_in: bool = False        # (its mark hidden: it runs into the next paragraph)

    def lines(self, width: float) -> list[Line]:
        if self.row:
            return [Line(self.row_h)]
        if self.empty_mark:
            return [Line(0.0)]
        key = round(width, 1)
        if key not in self.lines_at:
            self.lines_at[key] = lines_of(self.pieces, width, self.look, self.mark)
        return self.lines_at[key]

    def height(self, width: float) -> float:
        return self.look.before + sum(x.h for x in self.lines(width)) + self.look.after


def body_elements(document_xml: str) -> tuple[list[tuple[str, str]], int, int, str]:
    """The body's top-level elements [(name, XML)], where the body's inside starts and ends in the
    XML, and the document element's opening tag (its namespaces)."""
    from .exporting import _children
    b = re.search(r"<w:body\b[^>]*>", document_xml)
    e = document_xml.rfind("</w:body>")
    root = re.search(r"<w:document\b[^>]*>", document_xml).group(0)
    return _children(document_xml[b.end():e]), b.end(), e, root


def parse_element(xml: str, root: str):
    """One element of the body, parsed (with the document's namespaces)."""
    wrapper = root.replace("<w:document", "<w:wrap", 1)
    return ET.fromstring(wrapper + xml + "</w:wrap>")[0]


class Doc:
    """A .docx's body ready to lay out: blocks, sections and which body element each came from.
    parts: the file's other parts by name (word/styles.xml, the theme, the headers and footers and
    word/_rels/document.xml.rels)."""

    def __init__(self, document_xml: str, parts: dict | None = None):
        parts = parts or {}
        self.xml = document_xml
        self.styles = Styles(parts.get("word/styles.xml"), parts.get("word/theme/theme1.xml"))
        # (the layout Word uses: its own since Word 2013, compatibility mode 15, or an older one)
        mode = re.search(rb'w:val="(\d+)"\s+w:name="compatibilityMode"|w:name="compatibilityMode"[^>]*w:val="(\d+)"', parts.get("word/settings.xml") or b"")
        self.styles.squeeze = bool(mode) and int(mode.group(1) or mode.group(2)) >= 15
        self.elements, self.body_start, self.body_end, self.root = body_elements(document_xml)
        self.parsed: dict = {}
        self.blocks: dict[int, list[Block]] = {}   # {element index: its blocks (a table: its rows)}
        rels = {}
        raw = parts.get("word/_rels/document.xml.rels")
        if raw:
            for m in re.finditer(rb"<Relationship\b[^>]*>", raw):
                tag = m.group(0).decode("utf-8", "replace")
                i, t = re.search(r'Id="([^"]+)"', tag), re.search(r'Target="([^"]+)"', tag)
                if i and t:
                    rels[i.group(1)] = "word/" + t.group(1).lstrip("/").removeprefix("word/")
        self.section_at: dict[int, Section] = {}   # {element index ending a section: that section}
        self.final = Section()
        for i, (name, x) in enumerate(self.elements):
            if name == "sectPr":
                self.final = section_of(parse_element(x, self.root), rels)
            elif name == "p" and "<w:sectPr" in x:
                ppr = self.element(i).find(q("w:pPr"))
                sp = ppr.find(q("w:sectPr")) if ppr is not None else None
                if sp is not None:
                    self.section_at[i] = section_of(sp, rels)
        # (headers and footers: a section without its own takes the one before's)
        heights: dict = {}
        before: dict = {}
        for s in [self.section_at[j] for j in sorted(self.section_at)] + [self.final]:
            refs = {**before, **s.refs}
            for key, part in refs.items():
                if part not in heights:
                    heights[part] = self._part_height(parts.get(part), s.text_width)
                s.heights[key] = heights[part]
            before = refs

    def _part_height(self, xml: bytes | None, width: float) -> float:
        """A header's or footer's height: its paragraphs laid out across the text's width."""
        if not xml:
            return 0.0
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return 0.0
        h = 0.0
        for p in root.iter(q("w:p")):
            b = self._para(p, -1)
            if not b.pieces and h:
                pass
            h += b.height(width)
        return h

    def frame_height(self, elements, width: float) -> float:
        return sum(b.height(width) for i in elements for b in self.blocks_of(i, width))

    def frames(self) -> list:
        """The document's own frames (paragraphs with the same w:framePr, one after another), each
        anchored to the paragraph after it."""
        out = []
        i, n = 0, len(self.elements)
        while i < n:
            name, x = self.elements[i]
            fp = re.search(r"<w:framePr\b[^>]*/>", x) if name == "p" else None
            if not fp:
                i += 1
                continue
            group = [i]
            j = i + 1
            while j < n and (self.elements[j][0] not in ("p", "tbl") or
                             (self.elements[j][0] == "p" and (re.search(r"<w:framePr\b[^>]*/>", self.elements[j][1]) or [None])[0] == fp.group(0))):
                if self.elements[j][0] == "p":
                    group.append(j)
                j += 1
            el = ET.fromstring(fp.group(0).replace("<w:framePr", f'<w:framePr xmlns:w="{W}"', 1))
            width = _tw(el, "w", self.section_for(i).text_width)
            align = el.get(q("w:yAlign")) or "top"
            span = (el.get(q("w:hAnchor")) or "page") != "text" or width > self.section_for(i).col_width() + 1
            h = self.frame_height(group, width) + _tw(el, "vSpace")
            out.append(Frame(j if j < n else n - 1, tuple(group), h, "bottom" if align == "bottom" else "top", span))
            i = j
        return out

    def section_for(self, i: int) -> Section:
        for j in sorted(self.section_at):
            if j >= i:
                return self.section_at[j]
        return self.final

    def element(self, i: int):
        if i not in self.parsed:
            self.parsed[i] = parse_element(self.elements[i][1], self.root)
        return self.parsed[i]

    def style_of(self, i: int) -> str:
        name, x = self.elements[i]
        if name != "p":
            return ""
        m = re.search(r'<w:pStyle w:val="([^"]+)"', x)
        return m.group(1) if m else ""

    def blocks_of(self, i: int, width: float = 0.0) -> list[Block]:
        if i in self.blocks:
            return self.blocks[i]
        name = self.elements[i][0]
        out: list[Block] = []
        if name == "p":
            out = [self._para(self.element(i), i)]
        elif name == "tbl":
            out = self._table(self.element(i), i, width)
        elif name == "sdt":
            for c in self.element(i).iter(q("w:p")):
                out.append(self._para(c, i))
        self.blocks[i] = out
        return out

    def _para(self, p, i: int) -> Block:
        ppr = p.find(q("w:pPr"))
        look, layers = self.styles.para_look(ppr)
        mrpr = ppr.find(q("w:rPr")) if ppr is not None else None
        mark = self.styles.run_look(layers, mrpr)
        pieces = _pieces(p, self.styles, layers)
        b = Block(i, look, pieces, mark)
        has_sect = ppr is not None and ppr.find(q("w:sectPr")) is not None
        if has_sect and not any(pc.kind != "text" or pc.text.strip() for pc in pieces):
            b.empty_mark = True
        if mrpr is not None and _on(mrpr.find(q("w:vanish"))) and not has_sect:
            b.run_in = True
        if p.find(f".//{q('m:oMathPara')}") is not None:
            # (a displayed equation: a line about twice the text's, each)
            n = len(p.findall(f".//{q('m:oMathPara')}"))
            b.pieces = b.pieces + [Piece("math", "", mark, 0.0, _font_line(mark) * 1.8)] * n
        return b

    def _table(self, t, i: int, width: float) -> list[Block]:
        grid = [_tw(g, "w") for g in t.findall(f"{q('w:tblGrid')}/{q('w:gridCol')}")]
        rows = []
        for tr in t.findall(q("w:tr")):
            h = 0.0
            col = 0
            cells = tr.findall(q("w:tc"))
            for tc in cells:
                span = 1
                tcp = tc.find(q("w:tcPr"))
                if tcp is not None and tcp.find(q("w:gridSpan")) is not None:
                    try:
                        span = int(tcp.find(q("w:gridSpan")).get(q("w:val")) or 1)
                    except ValueError:
                        span = 1
                cw = sum(grid[col:col + span]) if grid[col:col + span] else width / max(1, len(cells))
                col += span
                h = max(h, sum(self._para(p, i).height(max(20.0, cw - 10.8)) for p in tc.findall(q("w:p"))))
            trh = tr.find(f"{q('w:trPr')}/{q('w:trHeight')}")
            if trh is not None:
                h = max(h, _tw(trh, "val"))
            rows.append(Block(i, ParaLook(), [], RunLook(), row=True, row_h=h + 1.0))
        return rows


# 5. The pages: blocks placed in columns, page by page, with frames at a page's or column's top or bottom
@dataclass
class Frame:
    """A floating figure (Word's frame) to lay out: anchored before body element `anchor`, made of the
    body elements `elements` (not in the text's flow), `height` points tall (with the space between it
    and the text), at the page's "top" or "bottom", across the page (span) or in its column."""
    anchor: int
    elements: tuple
    height: float
    align: str = "top"
    span: bool = True
    page_was: int | None = None   # (the page it went to when chosen)


@dataclass
class Placed:
    page: int
    col: int
    y: float      # (from the page's top edge, points)


@dataclass
class Result:
    at: dict = field(default_factory=dict)          # {element index: Placed (its first line)}
    pages: int = 0
    frame_page: dict = field(default_factory=dict)  # {frame number: page it went to}
    gaps: list = field(default_factory=list)        # [(frame number, page left short, empty points)]
    slack: dict = field(default_factory=dict)       # {frame number: points of text more that would still fit before it}
    fill: dict = field(default_factory=dict)        # {(page, column): its lowest text, points from the top}
    bottoms: dict = field(default_factory=dict)     # {page: the text's bottom on that page}


class _State:
    __slots__ = ("k", "line", "page", "col", "y", "sec", "region_top", "page_sec", "page_first", "first_on_col",
                 "prev_after", "prev_style", "started", "balance")

    def __init__(self):
        self.k = 0             # (the block being placed, and its first line still to place)
        self.line = 0
        self.page = 1
        self.col = 0
        self.y = 0.0           # (from the page's top edge)
        self.sec = None        # (the section being placed)
        self.region_top = 0.0  # (the top of this section's columns on this page)
        self.page_sec = None   # (the section the page started in: its margins, header and footer)
        self.page_first = True  # (the page is its section's first: a "different first page" header)
        self.first_on_col = True
        self.prev_after = 0.0
        self.prev_style = ""
        self.started = -1      # (the block whose section start has been made)
        self.balance = None    # (columns balanced: their bottom on this page)

    def copy(self) -> "_State":
        s = _State.__new__(_State)
        for a in self.__slots__:
            setattr(s, a, getattr(self, a))
        return s


class Pages:
    """The document laid out as Word lays it out (estimated), with frames."""

    def __init__(self, doc: Doc):
        self.doc = doc

    def flow(self, skip: set) -> list:
        """The blocks in the text's flow [(block, its section, "start:<type>" for a section's first)]."""
        flow = []
        pending = None
        n = len(self.doc.elements)
        ranges, last = [], -1
        for j in sorted(self.doc.section_at):
            ranges.append((last + 1, j, self.doc.section_at[j]))
            last = j
        ranges.append((last + 1, n - 1, self.doc.final))
        for lo, hi, sec in ranges:
            first = True
            for i in range(lo, hi + 1):
                if i in skip or self.doc.elements[i][0] not in ("p", "tbl", "sdt"):
                    continue
                for b in self.doc.blocks_of(i, sec.col_width()):
                    if pending is not None and not b.row:
                        # (a heading run into its paragraph: one paragraph, its first line laid out as
                        # the heading's, whose Keep lines together then holds all of it)
                        from dataclasses import replace
                        look = replace(b.look, keep_lines=b.look.keep_lines or pending.look.keep_lines,
                                       before=pending.look.before)
                        b = Block(b.index, look, pending.pieces + b.pieces, b.mark)
                        pending = None
                    if b.run_in:
                        pending = b
                        continue
                    flow.append((b, sec, ("start:" + sec.start) if first else ""))
                    first = False
            if first:
                flow.append((None, sec, "start:" + sec.start))
        return flow

    def layout(self, frames: list | None = None, skip: set | tuple = (), pad: dict | None = None) -> Result:
        """Laid out with these frames (None: the document's own, Word's frames in it), leaving out the
        body elements in skip (figures still to be placed). pad: {element: points} more (or less) space
        before an element, to see what a line or two of error in the estimate would do."""
        frames = self.doc.frames() if frames is None else list(frames)
        skip = set(skip)
        for f in frames:
            skip.update(f.elements)
        flow = self.flow(skip)
        if pad:
            # (a block of that height, nothing in it, just before the element: the text before it
            # longer or shorter by that much)
            out = []
            for item in flow:
                b = item[0]
                if b is not None and b.index in pad and not any(o[0] is not None and o[0].index == b.index for o in out[-1:]):
                    out.append((Block(-2, ParaLook(widow=False), [], RunLook(), row=True, row_h=pad[b.index]), item[1], ""))
                out.append(item)
            flow = out
        return _Layout(flow, frames).run()


class _Layout:
    """One layout run (Pages.layout)."""

    def __init__(self, flow: list, frames: list):
        self.flow = flow
        self.frames = frames
        self.res = Result()
        self.span: dict = {}     # {page: {"top": h, "bottom": h}}
        self.colf: dict = {}     # {(page, col): {...}}
        self.page_snap: dict = {}
        self.region_snap = None  # (the state where the current columns started on this page)
        self.placed: set = set()
        self.recording = True    # (where each block lands is written down: not in trial runs)
        index_at = {}
        for k, (b, _s, _f) in enumerate(flow):
            if b is not None and b.index not in index_at:
                index_at[b.index] = k
        self.anchors: dict = {}
        for n_, f in enumerate(frames):
            k = index_at.get(f.anchor)
            if k is None:
                k = next((index_at[i] for i in sorted(index_at) if i > f.anchor), len(flow) - 1)
            self.anchors.setdefault(k, []).append(n_)

    # Geometry
    def page_top(self, s: _State) -> float:
        """The text's top on this page in this column: below the header, and below frames at the top
        (frames sit from the top margin down, over the room a tall header takes)."""
        f = self.span.get(s.page, {}).get("top", 0.0) + self.colf.get((s.page, s.col), {}).get("top", 0.0)
        t = s.page_sec.body_top(s.page_first)
        return max(t, s.page_sec.top + f) if f else t

    def top(self, s: _State) -> float:
        return max(self.page_top(s), s.region_top)

    def bottom(self, s: _State) -> float:
        f = self.span.get(s.page, {}).get("bottom", 0.0) + self.colf.get((s.page, s.col), {}).get("bottom", 0.0)
        b = s.page_sec.body_bottom(s.page_first)
        if f:
            b = min(b, s.page_sec.height - s.page_sec.bottom - f)
        if s.balance is not None:
            b = min(b, s.balance)
        return b

    def new_page(self, s: _State, sec_start: Section | None = None) -> None:
        if self.recording:
            self.res.fill[(s.page, s.col)] = s.y
            self.res.bottoms[s.page] = self.bottom(s)
        s.page += 1
        s.col = 0
        s.balance = None
        if sec_start is not None:
            s.sec = sec_start
            s.page_first = True
        else:
            s.page_first = False
        s.page_sec = s.sec
        s.region_top = 0.0
        s.y = self.top(s)
        s.first_on_col = True
        s.prev_after = 0.0
        if s.page not in self.page_snap:
            self.page_snap[s.page] = s.copy()
        self.region_snap = s.copy()

    def next_column(self, s: _State) -> None:
        if s.col + 1 < s.sec.cols:
            if self.recording:
                self.res.fill[(s.page, s.col)] = s.y
            s.col += 1
            s.y = self.top(s)
            # (the top of a column suppresses space before only at the page's top, not below a
            # section that ends part way down the page)
            s.first_on_col = s.y <= self.page_top(s) + 0.01
            s.prev_after = 0.0
        else:
            self.new_page(s)

    def need(self, k: int) -> float:
        """What block k must have together in one column: itself (Keep lines together, or its first
        lines under Widow/Orphan control) and, kept with the next, the next's."""
        total, first = 0.0, True
        while k < len(self.flow):
            b, sec, _ = self.flow[k]
            if b is None:
                return total
            ls = b.lines(sec.col_width())
            if b.look.keep_lines or b.row or len(ls) <= (3 if b.look.widow else 1):
                h = sum(x.h for x in ls)
            else:
                h = sum(x.h for x in ls[:2 if b.look.widow else 1])
            total += (0.0 if first else b.look.before) + h
            if not b.look.keep_next or k + 1 >= len(self.flow) or self.flow[k + 1][2]:
                return total
            total += b.look.after
            first = False
            k += 1
        return total

    def put_frame(self, n_: int, s: _State) -> None:
        f = self.frames[n_]
        where = self.span if f.span else self.colf
        slot = where.setdefault(s.page if f.span else (s.page, s.col), {})
        slot[f.align] = slot.get(f.align, 0.0) + f.height
        self.res.frame_page[n_] = s.page
        self.placed.add(n_)

    def take_frame(self, n_: int, page: int, col: int) -> None:
        f = self.frames[n_]
        where = self.span if f.span else self.colf
        slot = where.get(page if f.span else (page, col), {})
        slot[f.align] = slot.get(f.align, 0.0) - f.height
        self.res.frame_page.pop(n_, None)
        self.placed.discard(n_)

    # The run
    def run(self) -> Result:
        flow = self.flow
        s = _State()
        if not flow:
            return self.res
        s.sec = s.page_sec = flow[0][1]
        s.y = self.top(s)
        self.page_snap[1] = s.copy()
        self.region_snap = s.copy()
        s = self.advance(s, len(flow), None)
        self.res.fill[(s.page, s.col)] = s.y
        self.res.bottoms[s.page] = self.bottom(s)
        self.res.pages = s.page
        return self.res

    def advance(self, s: _State, until: int, page_limit: int | None) -> _State | None:
        """Place blocks from s up to block `until` (its first line not placed). page_limit: stop and
        give None if the text goes past that page (a replay of one page)."""
        flow = self.flow
        guard = 0
        while s.k < until:
            guard += 1
            if guard > 400_000:
                break
            if page_limit is not None and s.page > page_limit:
                return None
            k = s.k
            b, sec, flag = flow[k]
            # A section's start: a new page or column, or (continuous) below the columns above, balanced
            if flag and s.line == 0 and s.started != k:
                s.started = k
                kind = flag.split(":", 1)[1]
                if k == 0:
                    s.sec = s.page_sec = sec
                    s.page_first = True
                    s.y = self.top(s)
                elif kind in ("nextPage", "evenPage", "oddPage"):
                    if page_limit is not None:
                        return None
                    self.new_page(s, sec)
                elif kind == "nextColumn" and s.sec.cols > 1:
                    s.sec = sec
                    self.next_column(s)
                else:
                    if s.sec.cols > 1:
                        s.y = self.balanced(s, k)
                    s.sec = sec
                    s.col = 0
                    s.region_top = s.y
                    s.balance = None
                    self.region_snap = s.copy()
                    # (space before still counts below the section above, unless that's the page's top)
                    s.first_on_col = s.y <= self.page_top(s) + 0.01
                if b is None:
                    s.k += 1
                    continue
            # Frames anchored here
            if s.line == 0 and k in self.anchors and page_limit is None:
                todo = [n_ for n_ in self.anchors[k] if n_ not in self.placed]
                if todo:
                    s = self.frames_at(s, k, todo)
            # Page break before
            if s.line == 0 and b.look.page_break and not s.first_on_col:
                if page_limit is not None:
                    return None
                self.new_page(s)
            s = self.place(s, k, b, page_limit)
            if s is None:
                return None
        return s

    def place(self, s: _State, k: int, b: Block, page_limit) -> _State | None:
        ls = b.lines(s.sec.col_width(s.col))
        top, bottom = self.top(s), self.bottom(s)
        if s.line == 0:
            same = b.look.contextual and s.prev_style == b.look.style
            # (Word keeps space before at the top of a page or column, measured on Word's pages)
            space = b.look.before if s.first_on_col else (0.0 if same else s.prev_after + b.look.before)
            want = self.need(k)
            if not s.first_on_col and s.y + space + want > bottom + 0.01 and want <= bottom - top + 0.01:
                if page_limit is not None and s.col + 1 >= s.sec.cols:
                    return None
                self.next_column(s)
                return s
            s.y += space
            if self.recording:
                self.res.at[b.index] = Placed(s.page, s.col, s.y)
        n = len(ls)
        i = s.line
        fit, y = i, s.y
        while fit < n and (y + ls[fit].h <= bottom + 0.01 or (fit == i and s.first_on_col)):
            y += ls[fit].h
            fit += 1
            if ls[fit - 1].kind in ("page", "col"):
                break
        broke = fit > i and ls[fit - 1].kind in ("page", "col")
        if fit < n and not broke:
            if b.look.widow and not b.row:
                if fit - i == 1 and i == 0 and n > 1 and not s.first_on_col:
                    fit = i
                elif n - fit == 1 and fit - i >= 2:
                    fit -= 1
                elif n - fit == 1 and fit - i == 1 and i == 0 and not s.first_on_col:
                    fit = i
            if (b.look.keep_lines or b.row) and i == 0 and not s.first_on_col:
                fit = i
        s.y += sum(x.h for x in ls[i:fit])
        if fit >= n:
            s.k += 1
            s.line = 0
            s.prev_after = b.look.after
            s.prev_style = b.look.style
            s.first_on_col = False
            if broke and ls[-1].kind == "page":
                if page_limit is not None:
                    return None
                self.new_page(s)
            elif broke and ls[-1].kind == "col":
                self.next_column(s)
            return s
        s.line = fit
        if page_limit is not None and s.col + 1 >= s.sec.cols:
            return None
        if broke and ls[fit - 1].kind == "page":
            self.new_page(s)
        else:
            self.next_column(s)
        return s

    def balanced(self, s: _State, k: int) -> float:
        """Where columns end when Word balances them above a continuous section break: the shortest
        column height that still holds the text from where the columns started on this page."""
        snap = self.region_snap
        if snap is None or snap.page != s.page:
            return s.y
        lo, hi = 0.0, self.bottom(s) - snap.y
        if hi <= 0:
            return s.y
        best = s.y
        for _ in range(14):
            mid = (lo + hi) / 2
            t = snap.copy()
            t.balance = snap.y + mid
            got = self.advance_quiet(t, k)
            if got is not None:
                hi = mid
                best = max(snap.y + mid if got.col > 0 else got.y, got.y)
            else:
                lo = mid
        if best != s.y:
            # (the balanced columns again, where each block now starts written down)
            t = snap.copy()
            t.balance = snap.y + hi
            saved = self.region_snap
            self.advance(t, k, t.page)
            self.region_snap = saved
        return best

    def advance_quiet(self, t: _State, k: int) -> _State | None:
        saved = (self.recording, self.region_snap)
        self.recording = False
        try:
            return self.advance(t, k, t.page)
        finally:
            self.recording, self.region_snap = saved

    def frames_at(self, s: _State, k: int, todo: list) -> _State:
        """Frames anchored before block k: on this page if, with them in place, the text before the
        anchor and the anchor's first lines still fit on it (the page laid out again from its start);
        else Word ends the page at the anchor and they go to the next page."""
        p = s.page
        here = s.copy()
        for n_ in todo:
            self.put_frame(n_, s)
        snap = self.page_snap.get(p)
        again = None
        if snap is not None:
            t = snap.copy()
            t.y = self.top(t)
            saved = (self.recording, self.region_snap)
            self.recording = False
            t = self.advance(t, k, p)
            if t is not None:
                need = self.need(k)
                space = self.flow[k][0].look.before + (0.0 if t.first_on_col else t.prev_after)
                while t is not None and t.y + space + need > self.bottom(t) + 0.01:
                    if t.col + 1 < t.sec.cols and need <= self.bottom(t) - self.top(t):
                        t.col += 1
                        t.y = self.top(t)
                        t.first_on_col = True
                        space = self.flow[k][0].look.before
                    else:
                        t = None
            self.recording, self.region_snap = saved
            again = t
        if again is not None and again.page == p:
            spare = self.bottom(again) - again.y - self.need(k)
            spare += (again.sec.cols - 1 - again.col) * max(0.0, self.bottom(again) - self.top(again))
            for n_ in todo:
                self.res.slack[n_] = spare
            # (the page's text again, for the record: where each block now starts)
            t = snap.copy()
            t.y = self.top(t)
            self.advance(t, k, p)
            return again
        # No room: the text stops at the anchor; the frames go to the next page
        for n_ in todo:
            self.take_frame(n_, p, here.col)
        s = here
        left = self.bottom(s) - s.y + (s.sec.cols - 1 - s.col) * max(0.0, self.bottom(s) - self.top(s))
        self.new_page(s)
        for n_ in todo:
            self.put_frame(n_, s)
            self.res.gaps.append((n_, p, max(0.0, left)))
            self.res.slack[n_] = -left
        s.y = self.top(s)
        self.page_snap[s.page] = s.copy()
        # (a frame that leaves no room for the anchor's first lines: alone on its page, the text
        # going on from the next)
        if s.y + self.flow[k][0].look.before + self.need(k) > self.bottom(s) + 0.01:
            self.new_page(s)
        return s


def estimate(path: str) -> tuple[Doc, Pages]:
    """A .docx file's body, ready to lay out."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        doc = z.read("word/document.xml").decode("utf-8")
        parts = {n: z.read(n) for n in names if n.startswith("word/") and n.endswith((".xml", ".rels")) and n != "word/document.xml"}
    d = Doc(doc, parts)
    return d, Pages(d)


if __name__ == "__main__":   # (python -m prose.wordpages file.docx: where each paragraph starts)
    d, pg = estimate(sys.argv[1])
    r = pg.layout()
    for i, (name, x) in enumerate(d.elements):
        if i in r.at:
            t = re.sub(r"<[^>]+>", "", x)[:50]
            print(i, r.at[i].page, r.at[i].col, round(r.at[i].y), t)
    print("pages", r.pages)
