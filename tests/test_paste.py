"""Pasting pictures: fetched from where pasted HTML points (inside it, Word's files, the web),
turned into a kind prose places, at the size they were shown at; and the Mac's clipboard read
for a paste (a private clipboard here, never the real one)."""
import base64
import io
import os
import sys

import pytest

from prose import pictures


def png_bytes(w=240, h=160, dpi=None):
    from PIL import Image
    im = Image.new("RGB", (w, h), (43, 95, 199))
    out = io.BytesIO()
    im.save(out, "PNG", **({"dpi": (dpi, dpi)} if dpi else {}))
    return out.getvalue()


def other_bytes(fmt, w=120, h=80):
    from PIL import Image
    im = Image.new("RGB", (w, h), (200, 30, 30))
    out = io.BytesIO()
    im.save(out, fmt)
    return out.getvalue()


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    w = prose.workspace.Workspace()
    yield w
    w.close()


def test_kinds_are_told_by_their_bytes():
    assert pictures.sniff(png_bytes()) == ".png"
    assert pictures.sniff(other_bytes("JPEG")) == ".jpg"
    assert pictures.sniff(other_bytes("GIF")) == ".gif"
    assert pictures.sniff(other_bytes("TIFF")) == ".tiff"
    assert pictures.sniff(b"%PDF-1.7\n...") == ".pdf"
    assert pictures.sniff(b"\x01\x00\x00\x00" + b"\x00" * 36 + b" EMF" + b"\x00" * 20) == ".emf"
    assert pictures.sniff(b"hello") is None


def test_fetch_from_data_and_file_addresses(tmp_path):
    data = png_bytes()
    assert pictures.fetch("data:image/png;base64," + base64.b64encode(data).decode()) == data
    f = tmp_path / "clip_image001.png"
    f.write_bytes(data)
    assert pictures.fetch(f.as_uri()) == data
    with pytest.raises(pictures.PictureError, match="gone"):
        pictures.fetch((tmp_path / "missing.png").as_uri())
    with pytest.raises(pictures.PictureError, match="isn't a picture file"):
        pictures.fetch((tmp_path / "notes.txt").as_uri())
    with pytest.raises(pictures.PictureError, match="didn't include it"):
        pictures.fetch("")


def test_other_kinds_become_png_and_emf_is_explained():
    data, ext = pictures.placeable(other_bytes("GIF"))
    assert ext == ".png" and pictures.sniff(data) == ".png"
    # A TIFF from the clipboard 120 px wide shown 60 pt wide: 144 dpi in its PNG
    from PIL import Image
    data, ext = pictures.placeable(other_bytes("TIFF"), size_pt=(60.0, 40.0))
    with Image.open(io.BytesIO(data)) as im:
        assert round(im.info["dpi"][0]) == 144
    with pytest.raises(pictures.PictureError, match="EMF"):
        pictures.placeable(b"\x01\x00\x00\x00" + b"\x00" * 36 + b" EMF" + b"\x00" * 20)


def test_a_pasted_picture_takes_the_size_it_was_shown_at(ws):
    info = ws.add_picture_bytes(png_bytes(), width=63.5, height=42.33)
    assert info["original"] == "" and info["asset"].endswith(".png")
    assert (info["width"], info["height"]) == (63.5, 42.33)
    assert os.path.isfile(os.path.join(ws.assets, info["asset"]))
    # Without a size: its own (300 dpi when it doesn't say), and the same picture is stored once
    own = ws.add_picture_bytes(png_bytes())
    assert own["asset"] == info["asset"] and abs(own["width"] - 240 / 300 * 25.4) < 0.01
    # Only the width known: the height follows the picture's shape
    w_only = ws.add_picture_bytes(png_bytes(), width=100)
    assert abs(w_only["height"] - 100 * 160 / 240) < 0.01


@pytest.mark.skipif(sys.platform != "darwin", reason="the Mac's clipboard")
def test_the_clipboard_read_for_a_paste(tmp_path):
    import AppKit

    from prose.app import macpaste
    pb = AppKit.NSPasteboard.pasteboardWithName_("prose-test-paste")
    try:
        # Word's HTML, as it left it
        pb.clearContents()
        html = '<html xmlns:o="urn:schemas-microsoft-com:office:office"><body><p class=MsoNormal>Hi <img src="file:///tmp/clip_image001.png"></p></body></html>'
        pb.setData_forType_(AppKit.NSData.dataWithBytes_length_(html.encode(), len(html.encode())), "public.html")
        snap = macpaste._read(pb)
        assert snap["html"] == html and snap["picture"] is None
        # A picture alone (a screenshot): its bytes and its size in points
        pb.clearContents()
        data = png_bytes(dpi=144)
        pb.setData_forType_(AppKit.NSData.dataWithBytes_length_(data, len(data)), "public.png")
        snap = macpaste._read(pb)
        assert snap["html"] is None and snap["picture"]["ext"] == ".png" and snap["picture"]["data"] == data
        assert abs(snap["picture"]["size_pt"][0] - 120) < 0.5
        # A figure file copied in Finder
        pdf = tmp_path / "figure 1.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        pb.clearContents()
        pb.writeObjects_([AppKit.NSURL.fileURLWithPath_(str(pdf))])
        snap = macpaste._read(pb)
        assert snap["files"] == [str(pdf)]
    finally:
        pb.releaseGlobally()


def test_pictures_the_page_was_handed(tmp_path, monkeypatch):
    """Windows and Linux (no clipboard reader of prose's own): the pictures a paste hands the page,
    placed through Python: a figure file copied in Explorer at its true size, a screenshot (the page
    names it image.png) as a pasted picture, and anything else said."""
    monkeypatch.setenv("PROSE_CACHE", str(tmp_path / "cache"))
    import importlib

    import prose.constants
    importlib.reload(prose.constants)
    import prose.workspace
    importlib.reload(prose.workspace)
    import prose.app.api
    importlib.reload(prose.app.api)
    api = prose.app.api.Api()
    doc = api.new_document()["docId"]
    url = lambda data, kind: f"data:{kind};base64," + base64.b64encode(data).decode()   # noqa: E731
    fig = png_bytes(600, 300, dpi=300)   # (a figure: 50.8 x 25.4 mm at 300 dpi)
    got = api.paste_files(doc, [{"name": "figure 1.png", "type": "image/png", "data": url(fig, "image/png")},
                                {"name": "image.png", "type": "image/png", "data": url(png_bytes(), "image/png")}])
    assert len(got["pictures"]) == 2 and "error" not in got
    assert abs(got["pictures"][0]["width"] - 50.8) < 0.5 and got["pictures"][0]["original"] is None
    assert os.path.isfile(os.path.join(api.workspace(doc).assets, got["pictures"][1]["asset"]))
    assert not [f for f in os.listdir(api.workspace(doc).dir) if f.startswith("paste-")], "no temporary file left"
    bad = api.paste_files(doc, [{"name": "notes.docx", "type": "", "data": url(b"PK", "application/zip")}])
    assert bad["pictures"] == [] and "not “notes.docx”" in bad["error"]
    api.close_all()
