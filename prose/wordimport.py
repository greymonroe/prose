"""Tidying a Word file as it comes in (File ▸ Import Word Document), beyond what pandoc reads:

- Comment replies. Word keeps each reply as a comment of its own, tied to the one it answers in
  word/commentsExtended.xml (by the paragraph ids of their last paragraphs), and pandoc reads
  them as separate comments on the same words. Here they become replies in the first comment's
  thread, oldest first, and a thread Word marks done comes in resolved.
- Empty headings. Blank lines with a heading style, common in Google Docs, are dropped.
- Highlights, font colours and capitals. pandoc reads every highlight as yellow and no colours, so
  a copy of the file goes to pandoc with each such run marked (text pandoc keeps), and the marks
  become the document's own (mark_looks, looks_from_marks).
"""
from __future__ import annotations

import re
import zipfile

MARKERS = ("comment-start", "comment-end")


def _kv(span) -> dict:
    return dict(span["c"][0][2])


def _comment_id(span) -> str | None:
    kv = _kv(span)
    return kv.get("comment-id") or kv.get("id") or span["c"][0][0] or None


def comment_parents(docx_path: str) -> tuple[dict, set]:
    """({reply's comment id: the thread's first comment id}, ids of threads marked done)."""
    with zipfile.ZipFile(docx_path) as z:
        names = set(z.namelist())
        if "word/comments.xml" not in names or "word/commentsExtended.xml" not in names:
            return {}, set()
        comments = z.read("word/comments.xml").decode("utf-8", "replace")
        extended = z.read("word/commentsExtended.xml").decode("utf-8", "replace")
    by_para = {}
    for m in re.finditer(r'<w:comment\b([^>]*)>(.*?)</w:comment>', comments, re.S):
        cid = re.search(r'\bw:id="([^"]+)"', m.group(1))
        paras = re.findall(r'<w:p\b[^>]*\bw14:paraId="([0-9A-Fa-f]+)"', m.group(2))
        if cid and paras:
            by_para[paras[-1].upper()] = cid.group(1)   # (Word ties a comment to its last paragraph)
    parent, done = {}, set()
    for m in re.finditer(r"<w15:commentEx\b([^>]*?)/?>", extended):
        attrs = dict(re.findall(r'w15:(\w+)="([^"]*)"', m.group(1)))
        cid = by_para.get(attrs.get("paraId", "").upper())
        if cid is None:
            continue
        up = by_para.get(attrs.get("paraIdParent", "").upper())
        if up is not None and up != cid:
            parent[cid] = up
        if attrs.get("done") == "1":
            done.add(cid)

    def root(c: str) -> str:
        seen = set()
        while c in parent and c not in seen:
            seen.add(c)
            c = parent[c]
        return c
    return {c: root(c) for c in parent}, done


def _walk_lists(node, visit) -> None:
    if isinstance(node, list):
        visit(node)
        for v in node:
            _walk_lists(v, visit)
    elif isinstance(node, dict):
        for v in node.values():
            if isinstance(v, (list, dict)):
                _walk_lists(v, visit)


def thread_replies(docx_path: str, pandoc: dict, stringify) -> dict:
    """Replies into their threads: their markers come out of the text (in place), and the threads
    come back as the document's comments ({id: {"thread": [...], "resolved"}}) for those with
    replies or marked done. stringify: pandoc inlines -> text (as the editor reads comments)."""
    parents, done = comment_parents(docx_path)
    if not parents and not done:
        return {}
    said: dict[str, dict] = {}

    def collect(lst):
        for el in lst:
            if isinstance(el, dict) and el.get("t") == "Span" and "comment-start" in el["c"][0][1]:
                cid = _comment_id(el)
                if cid is not None:
                    kv = _kv(el)
                    said[cid] = {"author": kv.get("author") or "", "date": kv.get("date") or "", "text": stringify(el["c"][1])}
    _walk_lists(pandoc.get("blocks", []), collect)

    def strip(lst):
        lst[:] = [el for el in lst if not (isinstance(el, dict) and el.get("t") == "Span"
                                           and any(k in MARKERS for k in el["c"][0][1]) and _comment_id(el) in parents)]
    _walk_lists(pandoc.get("blocks", []), strip)
    threads: dict[str, dict] = {}
    for child, first in sorted(parents.items(), key=lambda kv: said.get(kv[0], {}).get("date", "")):
        if first in said and child in said:
            t = threads.setdefault(first, {"thread": [said[first]], "resolved": first in done})
            t["thread"].append(said[child])
    for cid in done:
        if cid in said and cid not in parents:
            threads.setdefault(cid, {"thread": [said[cid]], "resolved": True})
    return threads


def drop_empty_headings(pandoc: dict, stringify) -> int:
    """Headings with no text (and no comment on them) come out. Returns how many."""
    def empty(b) -> bool:
        if b.get("t") != "Header" or stringify(b["c"][2]).strip():
            return False
        has_marker = []
        _walk_lists(b["c"][2], lambda lst: has_marker.extend(
            el for el in lst if isinstance(el, dict) and el.get("t") == "Span" and any(k in MARKERS for k in el["c"][0][1])))
        return not has_marker
    before = len(pandoc.get("blocks", []))
    pandoc["blocks"] = [b for b in pandoc.get("blocks", []) if not empty(b)]
    return before - len(pandoc["blocks"])


# Highlights, font colours and capitals ------------------------------------------------------------
LOOK_START, LOOK_MID, LOOK_END = "\ue020", "\ue021", "\ue022"
HIGHLIGHT_HEX = {"yellow": "FFFF00", "green": "00FF00", "cyan": "00FFFF", "magenta": "FF00FF", "blue": "0000FF", "red": "FF0000",
                 "darkBlue": "000080", "darkCyan": "008080", "darkGreen": "008000", "darkMagenta": "800080", "darkRed": "800000",
                 "darkYellow": "808000", "darkGray": "808080", "lightGray": "C0C0C0", "black": "000000"}


def nearest_highlight(hex6: str) -> str | None:
    """Word's highlight colour nearest a shading (Google Docs' highlights are shadings), by hue as the
    editor takes them (colors.js highlightForHex), or None for white."""
    import colorsys
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, sat = colorsys.rgb_to_hls(r, g, b)
    if sat < 0.15:
        return None if l > 0.93 else "lightGray" if l > 0.6 else "darkGray" if l > 0.3 else "black"
    hues = [(0, "red", "darkRed"), (60, "yellow", "darkYellow"), (120, "green", "darkGreen"), (180, "cyan", "darkCyan"),
            (240, "blue", "darkBlue"), (300, "magenta", "darkMagenta")]
    deg = h * 360
    _, bright, dark = min(hues, key=lambda c: min(abs(c[0] - deg), 360 - abs(c[0] - deg)))
    return dark if l < 0.3 else bright


def _look_of(rpr: str) -> str:
    parts = []
    h = re.search(r'<w:highlight w:val="(\w+)"', rpr)
    shd = re.search(r'<w:shd\b[^>]*w:fill="([0-9A-Fa-f]{6})"', rpr)
    if h and h.group(1) in HIGHLIGHT_HEX:
        parts.append(f"highlight={h.group(1)}")
    elif shd and nearest_highlight(shd.group(1)):
        parts.append(f"highlight={nearest_highlight(shd.group(1))}")
    c = re.search(r'<w:color w:val="([0-9A-Fa-f]{6})"', rpr)
    if c and c.group(1).upper() != "000000":
        parts.append(f"color={c.group(1).upper()}")
    if re.search(r'<w:caps(?:\s*/>|\s+w:val="(?:1|true|on)"\s*/>)', rpr):
        parts.append("caps=true")
    return ";".join(parts)


def _mark_runs(xml: str) -> tuple[str, int]:
    n = 0

    def fix(m):
        nonlocal n
        run = m.group(0)
        rpr = re.search(r"<w:rPr>(.*?)</w:rPr>", run, re.S)
        look = _look_of(rpr.group(1)) if rpr else ""
        if not look or "<w:t" not in run:
            return run
        n += 1
        return (f'<w:r><w:t xml:space="preserve">{LOOK_START}{look}{LOOK_MID}</w:t></w:r>{run}'
                f'<w:r><w:t xml:space="preserve">{LOOK_END}</w:t></w:r>')
    return re.sub(r"<w:r\b(?:\s[^>]*)?>.*?</w:r>", fix, xml, flags=re.S), n


def mark_looks(src: str, dst: str) -> int:
    """A copy of a Word file with each run that has a highlight, a font colour or capitals marked
    (deleted text left alone). Returns how many runs; with none, nothing is written."""
    with zipfile.ZipFile(src) as z:
        infos = z.infolist()
        files = {i.filename: z.read(i.filename) for i in infos}
    total = 0
    for name in ("word/document.xml", "word/footnotes.xml", "word/endnotes.xml"):
        if name not in files:
            continue
        parts = re.split(r"(<w:del\b.*?</w:del>)", files[name].decode("utf-8"), flags=re.S)
        for i in range(0, len(parts), 2):
            parts[i], k = _mark_runs(parts[i])
            total += k
        files[name] = "".join(parts).encode("utf-8")
    if total:
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            for i in infos:
                z.writestr(i, files[i.filename])
    return total


_INLINE = {"Str", "Emph", "Underline", "Strong", "Strikeout", "Superscript", "Subscript", "SmallCaps", "Quoted", "Cite",
           "Code", "Space", "SoftBreak", "LineBreak", "Math", "RawInline", "Link", "Image", "Note", "Span"}
_MARK = re.compile(f"({LOOK_START}[^{LOOK_MID}]*{LOOK_MID}|{LOOK_END})")


def _looks_in(inlines: list) -> list:
    tokens = []
    for el in inlines:
        if isinstance(el, dict) and el.get("t") == "Str" and (LOOK_START in el["c"] or LOOK_END in el["c"]):
            for piece in _MARK.split(el["c"]):
                if piece.startswith(LOOK_START):
                    tokens.append(("start", piece[1:-1]))
                elif piece == LOOK_END:
                    tokens.append(("end", None))
                elif piece:
                    tokens.append(("el", {"t": "Str", "c": piece}))
        else:
            tokens.append(("el", el))
    out, stack = [], []
    for kind, value in tokens:
        if kind == "start":
            stack.append((value, []))
        elif kind == "end":
            if not stack:
                continue
            look, items = stack.pop()
            kv = [kv.split("=", 1) for kv in look.split(";") if "=" in kv]
            # (pandoc's own "mark" for the highlight, inside: the colour here is the one)
            content = []
            for it in items:
                if isinstance(it, dict) and it.get("t") == "Span" and it["c"][0][1] == ["mark"] and not it["c"][0][2]:
                    content.extend(it["c"][1])
                else:
                    content.append(it)
            span = {"t": "Span", "c": [["", [], kv], content]}
            (stack[-1][1] if stack else out).append(span)
        else:
            (stack[-1][1] if stack else out).append(value)
    while stack:   # (a mark with no end: its text as it was)
        _, items = stack.pop()
        (stack[-1][1] if stack else out).extend(items)
    return out


def looks_from_marks(node) -> None:
    """The marked runs (mark_looks) in pandoc's reading of the copy as Spans the editor reads
    (highlight, color, caps), in place."""
    if isinstance(node, dict):
        for v in node.values():
            looks_from_marks(v)
    elif isinstance(node, list):
        for v in node:
            looks_from_marks(v)
        if node and all(isinstance(x, dict) and x.get("t") in _INLINE for x in node) and \
                any(x.get("t") == "Str" and (LOOK_START in x["c"] or LOOK_END in x["c"]) for x in node):
            node[:] = _looks_in(node)
