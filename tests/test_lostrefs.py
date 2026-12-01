"""A cross-reference whose figure is gone (the Word file's placeholder deleted, the real figure put in
as a new one) stands for the figure that has the number it had (prose-xref-numbers, kept with the
document by the editor): the pages, Word and LaTeX show it and link it, not ??."""
import re

from prose import pandoc_io


def doc(numbers):
    """Two figures (fig-real1, fig-real2) and references to fig-place2, which is gone."""
    def ref(target):
        return {"t": "Cite", "c": [[{"citationId": target, "citationPrefix": [], "citationSuffix": [],
                                     "citationMode": {"t": "AuthorInText"}, "citationNoteNum": 0, "citationHash": 0}],
                                   [{"t": "Str", "c": f"@{target}"}]]}

    def figure(fid, legend):
        img = {"t": "Image", "c": [["", [], [["width", "80mm"]]], [], ["missing.png", ""]]}
        return {"t": "Figure", "c": [[fid, [], []], [None, [{"t": "Plain", "c": [{"t": "Str", "c": legend}]}]],
                                     [{"t": "Plain", "c": [img]}]]}
    meta = {"prose-xref-numbers": {"t": "MetaMap", "c": {k: {"t": "MetaString", "c": v} for k, v in numbers.items()}}} if numbers else {}
    return {"pandoc-api-version": [1, 23, 1], "meta": meta, "blocks": [
        {"t": "Para", "c": [{"t": "Str", "c": "Layers"}, {"t": "Space"}, {"t": "Str", "c": "differ"}, {"t": "Space"},
                            {"t": "Str", "c": "("}, ref("fig-place2"), {"t": "Str", "c": "a)."}]},
        figure("fig-real1", "First."), figure("fig-real2", "Second.")]}


def test_pages_and_latex_follow_the_number_it_had():
    typ = pandoc_io.json_to_typst(doc({"fig-place2": "fig:2"}), "nature", {})
    assert re.search(r"#ref\(<fig-real2>, supplement: \[Fig\.\]\);a\)", typ), typ[typ.find("Layers"):][:200]
    tex = pandoc_io.json_to_latex(doc({"fig-place2": "fig:2"}), "nature", {})
    assert "\\ref{fig-real2}" in tex


def test_word_shows_it_and_nothing_had_that_number_shows_qq(tmp_path):
    out = tmp_path / "w.docx"
    pandoc_io.json_to_docx(doc({"fig-place2": "fig:2"}), str(out), "nature")
    import zipfile
    xml = zipfile.ZipFile(out).read("word/document.xml").decode()
    assert "Fig. 2" in xml and "??" not in xml
    # A number no figure has now, or none kept: ?? as before
    for numbers in ({"fig-place2": "fig:7"}, {}):
        typ = pandoc_io.json_to_typst(doc(numbers), "nature", {})
        assert "(??a)." in typ.replace("\\", ""), typ[typ.find("Layers"):][:120]


def gone(d, there):
    """The deletion record prose keeps (prose-xref-gone): the figures there when fig-place2 went."""
    d["meta"]["prose-xref-gone"] = {"t": "MetaMap", "c": {"fig-place2": {"t": "MetaList", "c": [
        {"t": "MetaInlines", "c": [{"t": "Str", "c": f}]} for f in there]}}}
    return d


def test_a_figure_there_when_it_was_deleted_never_stands_for_it(tmp_path):
    """fig-real2 was there when fig-place2 was deleted (it renumbered into Fig. 2): the reference shows
    ?? in the pages, LaTeX and Word. fig-real2 put in after the deletion: it shows Fig. 2, as with no
    record (a document saved before prose kept them)."""
    import zipfile
    numbers = {"fig-place2": "fig:2"}
    survivor = gone(doc(numbers), ["fig-real1", "fig-real2"])
    assert "(??a)." in pandoc_io.json_to_typst(survivor, "nature", {}).replace("\\", "")
    assert "\\ref{fig-real2}" not in pandoc_io.json_to_latex(survivor, "nature", {})
    out = tmp_path / "s.docx"
    pandoc_io.json_to_docx(survivor, str(out), "nature")
    assert "??a" in zipfile.ZipFile(out).read("word/document.xml").decode()
    replaced, plain = gone(doc(numbers), ["fig-real1"]), doc(numbers)
    assert pandoc_io.json_to_typst(replaced, "nature", {}) == pandoc_io.json_to_typst(plain, "nature", {})
    assert "\\ref{fig-real2}" in pandoc_io.json_to_latex(replaced, "nature", {})
    words = []
    for k, x in enumerate((replaced, plain)):
        out = tmp_path / f"w{k}.docx"
        pandoc_io.json_to_docx(x, str(out), "nature")
        words.append(zipfile.ZipFile(out).read("word/document.xml").decode())
    assert words[0] == words[1] and "Fig.\u00a02a" in words[0] and "??" not in words[0]
