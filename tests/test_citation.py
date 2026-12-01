"""How to cite prose: CITATION.cff (GitHub and Zenodo read it), its copy that Help > Cite prose
reads, .zenodo.json and the add-your-paper form; the reference copied by prose itself."""
import json
import os

from prose import __version__
from prose._labapp import citation
from prose.app.api import Api

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_citation_file_and_its_copy_agree_with_the_version():
    assert read("CITATION.cff") == read("prose", "data", "CITATION.cff")
    cff = citation.read_cff(read("CITATION.cff"))
    assert cff["version"] == __version__ and cff["title"] == "prose" and cff["license"] == "MIT"
    assert cff["authors"] == [{"family-names": "Davis", "given-names": "Matthew", "orcid": "https://orcid.org/0009-0004-8933-349X"}]
    assert f"Davis, M. ({cff['date-released'][:4]}). *prose* (Version {__version__}) [Computer software]." in read("README.md")


def test_zenodo_record_and_paper_form():
    z = json.loads(read(".zenodo.json"))
    assert z["title"] == "prose" and z["upload_type"] == "software" and z["creators"] == [{"name": "Davis, Matthew", "orcid": "0009-0004-8933-349X"}]
    assert "version" not in z   # (Zenodo takes each release's tag)
    assert "name: Add a paper that used prose" in read(".github", "ISSUE_TEMPLATE", "paper.yml")
    assert "issues/new?template=paper.yml" in read("README.md")


def test_help_cite_copies_the_reference(monkeypatch):
    monkeypatch.setenv("PROSE_SMOKE", "1")   # (the copy stays in prose, not on the clipboard)
    api = Api()
    c = api.citation()
    assert c["apa"].startswith("Davis, M. (") and f"prose (Version {__version__}) [Computer software]" in c["apa"]
    assert c["bibtex"].startswith("@software{Davis_prose_") and c["ris"].startswith("TY  - COMP")
    assert api.copy_text(c["apa"], c["apa_html"]) is True
    assert api.copied_text() == {"text": c["apa"], "html": c["apa_html"]} and "<i>prose</i>" in c["apa_html"]
