"""The sample document (Help ▸ Sample Document, and the first time prose opens): a short made-up
paper with a feature in each section, its figure drawn by Typst at its true size, its references and
a co-author's comment and changes; and it typesets."""
import os


def walk(x, out):
    if isinstance(x, dict):
        if "t" in x:
            out.append(x)
        for v in x.values():
            walk(v, out)
    elif isinstance(x, list):
        for v in x:
            walk(v, out)
    return out


def test_sample_document(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import prose.app.api
    importlib.reload(prose.app.api)
    api = prose.app.api.Api()
    res = api.sample_document()
    assert res["name"] == "Welcome to prose" and res["path"] is None and res["settings"]["journal"] == "nature"
    nodes = walk(res["pandoc"]["blocks"], [])
    kinds = {n["t"] for n in nodes}
    assert {"Figure", "Table", "Math", "CodeBlock", "Note", "Cite"} <= kinds
    spans = [n for n in nodes if n["t"] == "Span"]
    classes = {c for s in spans for c in s["c"][0][1]}
    assert {"insertion", "deletion", "comment-start", "comment-end"} <= classes
    image = next(n for n in nodes if n["t"] == "Image")
    kv = dict(image["c"][0][2])
    asset = image["c"][2][0].split("/", 1)[1]
    assert os.path.isfile(os.path.join(api.workspace(res["docId"]).assets, asset)), "its figure, drawn by Typst"
    # (its alt text: pandoc keeps a Markdown alt="…" as the picture's description, which the editor reads)
    described = " ".join(n["c"] for n in walk(image["c"][1], []) if n["t"] == "Str")
    assert abs(float(kv["width"].rstrip("mm")) - 89) < 0.5 and described.startswith("Bar chart:")
    assert [r["id"] for r in res["references"]] == ["darwin1859", "watson1953"]
    thread = res["review"]["comments"]["sample-c1"]["thread"]
    assert [m["author"] for m in thread] == ["Sam Rivera", "Matthew Davis"]
    words = {n["c"] for n in walk(res["pandoc"]["meta"], []) if n["t"] == "Str"}
    assert {"Welcome", "prose", "Sample", "University", "Davis", "Rivera"} <= words
    api.close_all()
