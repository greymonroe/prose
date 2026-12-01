"""Fonts in the typeset pages: each style's font with free look-alikes after it (Liberation, Tinos,
TeX Gyre…), so a computer without Times New Roman or Arial (Linux, mostly) sets the pages in fonts
that take the same room; and the Font menu offers a font this computer can show itself or through
a look-alike."""
import pytest
import typst

from prose import fonts, journals, pandoc_io


def test_font_lists_for_typst():
    assert fonts.typst_list("Arial").startswith('"Arial", "Helvetica", "Liberation Sans"')
    assert fonts.typst_list("Times New Roman").split(", ")[:3] == ['"Times New Roman"', '"Times"', '"Liberation Serif"']
    assert fonts.typst_list("Odd Font") == '"Odd Font"'
    assert fonts.typst_list('Quote"Me') == '"Quote\\"Me"', "a quote can't end the string"
    v = journals.typst_variables("nature", False, {"normal": {"font": "Arial"}, "h1": {"font": "Courier New"}})
    assert v["normal-font"] == "Arial" and v["normal-fonts"].startswith('"Arial", "Helvetica"')
    assert '"Liberation Mono"' in v["h1-fonts"]


def test_font_menu_counts_look_alikes():
    linux = {"liberation serif", "liberation sans", "liberation mono", "dejavu sans", "carlito"}
    got = fonts.available(linux)
    assert {"Times New Roman", "Arial", "Helvetica", "Courier New", "Calibri", "Verdana"} <= set(got)
    assert "Cambria" not in got and "Palatino" not in got, "no look-alike installed for these"
    assert fonts.available(set()) == []


@pytest.mark.parametrize("key", ["nature", "general", "ucdavis_dissertation", "cover_letter"])
def test_templates_typeset_with_font_lists(tmp_path, key):
    """Each Typst template, with a font of the document's own in every style, still typesets."""
    doc = {"pandoc-api-version": [1, 23, 1], "meta": {"title": {"t": "MetaInlines", "c": [{"t": "Str", "c": "Fonts"}]}},
           "blocks": [{"t": "Header", "c": [1, ["", [], []], [{"t": "Str", "c": "Heading"}]]},
                      {"t": "Para", "c": [{"t": "Str", "c": "Text."}]},
                      {"t": "BlockQuote", "c": [{"t": "Para", "c": [{"t": "Str", "c": "Quoted."}]}]}]}
    styles = {k: {"font": f} for k, f in (("normal", "Arial"), ("title", "Georgia"), ("h1", "Calibri"), ("h2", "Times New Roman"),
                                          ("h3", "Palatino"), ("quote", "Courier New"))}
    variables = journals.typst_variables(key, False, styles)
    src = tmp_path / "main.typ"
    src.write_text(pandoc_io.json_to_typst(doc, key, variables), encoding="utf-8")
    pdf = typst.compile(str(src), root=str(tmp_path), format="pdf")
    assert pdf[:5] == b"%PDF-"


@pytest.mark.parametrize("key", ["nature", "cell", "plos_genetics", "general", "ucdavis_dissertation"])
def test_titles_and_headings_never_hyphenated(tmp_path, key):
    """The title (with its authors) and the headings are set without breaking a word with a hyphen,
    though the text under them is justified and hyphenated. (pdfium reads a line-break hyphen as
    U+FFFE.)"""
    import pypdfium2 as pdfium

    def inl(text):
        out = []
        for i, w in enumerate(text.split()):
            out += ([{"t": "Space"}] if i else []) + [{"t": "Str", "c": w}]
        return out
    long = "Characterisation of transcriptional heterogeneity and developmental instability in grafted sunflower seedlots under prolonged environmental perturbation"
    doc = {"pandoc-api-version": [1, 23, 1], "meta": {"title": {"t": "MetaInlines", "c": inl(long)}},
           "blocks": [{"t": "Header", "c": [1, ["", [], []], inl(long)]}, {"t": "Para", "c": inl("Text.")}]}
    src = tmp_path / "main.typ"
    src.write_text(pandoc_io.json_to_typst(doc, key, journals.typst_variables(key, False, {})), encoding="utf-8")
    pdf = pdfium.PdfDocument(typst.compile(str(src), root=str(tmp_path), format="pdf"))
    text = "".join(page.get_textpage().get_text_range() for page in pdf)
    assert "developmental" in text and "￾" not in text


def _widest_gaps(pdf_bytes, word):
    """For each line starting with `word`: its widest gap between words, over the height of the
    word's capital (justified, a line's spaces stretch or shrink to fill it)."""
    import pypdfium2 as pdfium
    out = []
    for page in pdfium.PdfDocument(pdf_bytes):
        tp = page.get_textpage()
        text, at = tp.get_text_range(), 0
        while (i := text.find(word, at)) >= 0:
            at = i + 1
            cap = tp.get_charbox(i)[3] - tp.get_charbox(i)[1]
            words, cur, j = [], [], i
            while j < len(text) and text[j] not in "\r\n":
                if text[j] == " ":
                    words, cur = words + ([cur] if cur else []), []
                else:
                    cur.append(tp.get_charbox(j))
                j += 1
            words += [cur] if cur else []
            out.append(max(b[0][0] - a[-1][2] for a, b in zip(words, words[1:])) / cap)
    return out


@pytest.mark.parametrize("key", ["nature", "plos_genetics", "general", "ucdavis_dissertation"])
def test_headings_ragged_unless_justified_by_hand(tmp_path, key):
    """A long heading isn't justified (without hyphens its first line would stretch to the margin,
    wide gaps between its words): it's set as one aligned left by hand, ragged as the title is. One
    justified by hand (the alignment buttons) keeps a rule that justifies it, which Typst follows
    where it justifies a heading at all (on Nature's and General's pages for this one, not always)."""
    def inl(text):
        out = []
        for i, w in enumerate(text.split()):
            out += ([{"t": "Space"}] if i else []) + [{"t": "Str", "c": w}]
        return out
    long = "Characterisation of transcriptional heterogeneity and developmental instability in grafted sunflower seedlots under prolonged environmental perturbation"
    head = {"t": "Header", "c": [2, ["", [], []], inl(long)]}
    by_hand = lambda how: {"t": "Div", "c": [["", ["prose-align"], [["align", how]]], [head]]}   # noqa: E731

    def typeset(block):
        doc = {"pandoc-api-version": [1, 23, 1], "meta": {"title": {"t": "MetaInlines", "c": inl("Roots")}},
               "blocks": [block, {"t": "Para", "c": inl("Text " * 80)}]}
        src = tmp_path / "main.typ"
        src.write_text(pandoc_io.json_to_typst(doc, key, journals.typst_variables(key, False, {})), encoding="utf-8")
        got = _widest_gaps(typst.compile(str(src), root=str(tmp_path), format="pdf"), "Characterisation")
        assert len(got) == 1
        return src.read_text(encoding="utf-8"), got[0]
    _, ragged = typeset(by_hand("left"))   # (a scoped "#set par(justify: false)": ragged, whatever the template says)
    assert abs(typeset(head)[1] - ragged) < 0.02, "a heading is set as one aligned left"
    src, justified = typeset(by_hand("justify"))
    assert "#show heading: set par(justify: true)" in src
    if key in ("nature", "general"):
        assert abs(justified - ragged) > 0.04, "one justified by hand is justified"
