"""Make templates/ucdavis_dissertation/reference.docx (the Word styles for a UC Davis dissertation)
from prose's US Letter reference: 1 inch margins, Times New Roman 12 pt double-spaced (captions,
footnotes and the bibliography single), chapters (Heading 1) on a new page, headings black and
bold in Times New Roman, the contents' headings centred, a centred Dedication style, and page
numbers centred at the bottom. Run it again after changing it: python tools/make_thesis_reference.py"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from prose.exporting import style_run_props  # noqa: E402  (run properties in Word's order)

SRC = os.path.join(ROOT, "prose", "templates", "word", "reference-letter.docx")
OUT = os.path.join(ROOT, "prose", "templates", "ucdavis_dissertation", "reference.docx")
TIMES = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>'
DEDICATION = ('<w:style w:type="paragraph" w:customStyle="1" w:styleId="Dedication"><w:name w:val="Dedication"/>'
              '<w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:jc w:val="center"/></w:pPr></w:style>')

FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
          '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
          '<w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')


# Word's order for a paragraph's properties (an element out of order makes Word call the file damaged)
ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr", "suppressLineNumbers",
         "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
         "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
         "suppressOverlap", "jc", "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle",
         "rPr", "sectPr", "pPrChange"]


def put(style: str, name: str, attrs: dict) -> str:
    """Set one paragraph property of a style: merged into the element it has, else added in
    Word's order (its w:pPr made where it has none)."""
    style = re.sub(r"<w:pPr\s*/>", "<w:pPr></w:pPr>", style)
    if "<w:pPr>" not in style:
        m = re.search(r"<w:rPr\b", style)
        style = (style[:m.start()] + "<w:pPr></w:pPr>" + style[m.start():]) if m else style.replace("</w:style>", "<w:pPr></w:pPr></w:style>", 1)
    ppr = re.search(r"<w:pPr>(.*?)</w:pPr>", style, re.S)
    inner = ppr.group(1)
    old = re.search(rf"<w:{name}\b([^>]*?)\s*/>", inner)
    have = dict(re.findall(r'(w:\w+)="([^"]*)"', old.group(1))) if old else {}
    have.update(attrs)
    el = f"<w:{name}" + "".join(f' {k}="{v}"' for k, v in have.items()) + "/>"
    if old:
        inner = inner.replace(old.group(0), el, 1)
    else:
        later = ORDER[ORDER.index(name) + 1:]
        m = re.search(r"<w:(" + "|".join(later) + r")\b", inner)
        inner = (inner[:m.start()] + el + inner[m.start():]) if m else inner + el
    return style[:ppr.start(1)] + inner + style[ppr.end(1):]


def main() -> None:
    with zipfile.ZipFile(SRC) as z:
        items = {n: z.read(n) for n in z.namelist()}
    styles = items["word/styles.xml"].decode("utf-8")

    def edit(sid, fn):
        nonlocal styles
        m = re.search(rf'<w:style w:type="paragraph"[^>]*w:styleId="{sid}"[^>]*>.*?</w:style>', styles, re.S)
        if m:
            styles = styles[:m.start()] + fn(m.group(0)) + styles[m.end():]
    edit("Normal", lambda st: put(st, "spacing", {"w:line": "480", "w:lineRule": "auto"}))
    edit("Heading1", lambda st: put(st, "pageBreakBefore", {}))
    for sid in ("Caption", "ImageCaption", "TableCaption", "FootnoteText", "Bibliography", "Compact"):
        edit(sid, lambda st: put(st, "spacing", {"w:line": "240", "w:lineRule": "auto"}))
    # Headings black and bold in the text's font (not Word's theme blue and heading font); the
    # contents' and lists' headings centred in 14 pt, as the class has them
    bold = {"b": "<w:b/>", "bCs": "<w:bCs/>"}
    for sid in ("Heading1", "Heading2", "Heading3", "Heading4", "Title", "Subtitle", "TOCHeading"):
        edit(sid, lambda st: style_run_props(st, {"rFonts": TIMES, "color": '<w:color w:val="000000"/>'}))
    for sid in ("Heading1", "Heading2", "Heading4"):
        edit(sid, lambda st: style_run_props(st, bold))
    edit("Heading3", lambda st: style_run_props(st, {**bold, "i": "<w:i/>", "iCs": "<w:iCs/>"}))
    edit("TOCHeading", lambda st: style_run_props(put(st, "jc", {"w:val": "center"}),
                                                  {**bold, "sz": '<w:sz w:val="28"/>', "szCs": '<w:szCs w:val="28"/>'}))
    # The dedication (a page of its own, centred)
    if 'w:styleId="Dedication"' not in styles:
        styles = styles.replace("</w:styles>", DEDICATION + "</w:styles>", 1)
    items["word/styles.xml"] = styles.encode("utf-8")
    # A footer with the page number, centred; 1 inch margins
    items["word/footer1.xml"] = FOOTER.encode("utf-8")
    rels = items["word/_rels/document.xml.rels"].decode("utf-8")
    rels = rels.replace("</Relationships>", '<Relationship Id="rIdProseFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/></Relationships>')
    items["word/_rels/document.xml.rels"] = rels.encode("utf-8")
    ct = items["[Content_Types].xml"].decode("utf-8")
    if "footer1.xml" not in ct:
        ct = ct.replace("</Types>", '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
    items["[Content_Types].xml"] = ct.encode("utf-8")
    doc = items["word/document.xml"].decode("utf-8")
    doc = re.sub(r"<w:sectPr>.*?</w:sectPr>",
                 '<w:sectPr><w:footerReference w:type="default" r:id="rIdProseFooter"/><w:pgSz w:w="12240" w:h="15840"/>'
                 '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>',
                 doc, count=1, flags=re.S)
    if 'xmlns:r=' not in doc[:2000]:
        doc = doc.replace("<w:document ", '<w:document xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ', 1)
    items["word/document.xml"] = doc.encode("utf-8")
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in items.items():
            z.writestr(n, data)
    print(OUT)


if __name__ == "__main__":
    main()
