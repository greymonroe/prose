"""Excel workbooks without an Excel library: the zip of XML files a .xlsx is.

write() makes a one-sheet workbook (a supplementary table a journal takes as a spreadsheet); read()
reads a sheet's cells as text (a table R wrote, linked into a document), numbers as Excel shows
them at its default format. Enough of the format for both, nothing more.
"""
from __future__ import annotations

import re
import zipfile
from xml.sax.saxutils import escape

_NUM = re.compile(r"^-?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$")


def _col(n: int) -> str:
    """Excel's column name for a 0-based index: A, B, … Z, AA…"""
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def write(path: str, rows: list[list], sheet: str = "Sheet1", header: bool = True) -> None:
    """A workbook of one sheet: rows of cells (text; numbers stay numbers), the first row bold
    when header."""
    sheet = re.sub(r"[\[\]:*?/\\]", "-", sheet)[:31] or "Sheet1"
    out_rows = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{_col(c)}{r}"
            style = ' s="1"' if header and r == 1 else ""
            text = "" if value is None else str(value)
            if text and _NUM.match(text.replace(",", "")) and not (header and r == 1) and not re.match(r"^0\d", text):
                cells.append(f'<c r="{ref}"{style}><v>{text.replace(",", "")}</v></c>')
            elif text:
                cells.append(f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{escape(text)}</t></is></c>')
        out_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="{escape(sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '</styleSheet>',
        "xl/worksheets/sheet1.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(out_rows)}</sheetData></worksheet>',
    }
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    import os
    os.replace(tmp, path)


def _text(el, ns: str) -> str:
    return "".join(t.text or "" for t in el.iter(f"{{{ns}}}t"))


def sheets(path: str) -> list[str]:
    """A workbook's sheet names, in order."""
    import xml.etree.ElementTree as ET
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.iter(f"{{{ns}}}sheet")]


def read(path: str, sheet: str | int = 0) -> list[list[str]]:
    """A sheet's cells as rows of text (empty cells as ""), by name or position."""
    import posixpath
    import xml.etree.ElementTree as ET
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        entries = list(wb.iter(f"{{{ns}}}sheet"))
        if not entries:
            return []
        entry = entries[sheet] if isinstance(sheet, int) else next((e for e in entries if e.get("name") == sheet), entries[0])
        rid = entry.get(f"{{{rel_ns}}}id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next((r.get("Target") for r in rels if r.get("Id") == rid), "worksheets/sheet1.xml")
        target = target.lstrip("/")
        part = target if target.startswith("xl/") else posixpath.normpath(posixpath.join("xl", target))
        shared = []
        if "xl/sharedStrings.xml" in names:
            sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [_text(si, ns) for si in sst.iter(f"{{{ns}}}si")]
        root = ET.fromstring(z.read(part))
    out: list[list[str]] = []
    for row in root.iter(f"{{{ns}}}row"):
        cells: dict[int, str] = {}
        for c in row.iter(f"{{{ns}}}c"):
            ref = c.get("r") or ""
            letters = re.match(r"[A-Z]+", ref)
            col = 0
            for ch in (letters.group(0) if letters else ""):
                col = col * 26 + ord(ch) - 64
            col = max(0, col - 1) if letters else len(cells)
            t = c.get("t")
            v = c.find(f"{{{ns}}}v")
            if t == "s" and v is not None:
                text = shared[int(v.text)] if v.text and int(v.text) < len(shared) else ""
            elif t == "inlineStr":
                text = _text(c, ns)
            elif t == "b" and v is not None:
                text = "TRUE" if v.text == "1" else "FALSE"
            else:
                text = v.text if v is not None and v.text is not None else ""
                if text and _NUM.match(text) and "." in text and len(text.split(".")[1]) > 10:
                    text = f"{float(text):.10g}"   # (a float's binary digits as Excel shows them)
            cells[col] = text
        width = max(cells) + 1 if cells else 0
        out.append([cells.get(i, "") for i in range(width)])
    return out
