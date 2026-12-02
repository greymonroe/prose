"""prose's icon (prose/icon.py): Kehan Zhao's art, a stack of pages with a pencil, on a rounded tile
in a light and a dark appearance on a Mac, and on its own ("plain") on Windows and Linux; the
installers' icon and, on a Mac, the Dock icon that follows the system."""
import os
import sys

import pytest

from prose import icon

GREEN = (0, 158, 115)   # (the front page, in the art)


def test_the_icon_has_a_light_and_a_dark_appearance():
    light, dark = icon.draw_icon(256), icon.draw_icon(256, "dark")
    assert light.size == dark.size == (256, 256) and light.getpixel((0, 0))[3] == 0   # (clear corners)
    tile = (128, 40)                                    # (the tile, above the art)
    assert sum(light.getpixel(tile)[:3]) > 720 and sum(dark.getpixel(tile)[:3]) < 230
    page = (128, 140)                                   # (the front page: the same green in both)
    assert light.getpixel(page)[:3] == dark.getpixel(page)[:3] == GREEN
    assert icon.png(64, "dark")[:8] == b"\x89PNG\r\n\x1a\n"


def test_the_gaps_in_the_art_show_the_tile():
    """The art's gaps between the pages are clear, so each tile shows through them: paper white in
    light, the dark slate in dark."""
    from PIL import Image
    with Image.open(os.path.join(icon.ICONS, "prose-art.png")) as art:
        assert art.size == (1024, 1024) and art.getpixel((300, 500))[3] == 0   # (between the blue and green pages)
    light, dark = icon.draw_icon(1024), icon.draw_icon(1024, "dark")
    gap = (512 + round((300 - 531) * 0.6 * 1024 / 890), 512 + round((500 - 533) * 0.6 * 1024 / 890))
    assert light.getpixel(gap)[:3] == light.getpixel((512, 140))[:3]
    assert dark.getpixel(gap)[:3] == dark.getpixel((512, 140))[:3]


def test_windows_and_linux_get_the_art_on_its_own():
    plain = icon.draw_plain(256)
    assert plain.size == (256, 256) and plain.getpixel((128, 40))[3] == 0   # (no tile behind it)
    assert plain.getpixel((128, 128))[:3] == GREEN
    for name in ("prose-light.png", "prose-dark.png", "prose-art.png"):
        assert os.path.isfile(os.path.join(icon.ICONS, name))


def test_small_sizes_show_the_art_bigger_on_the_tile():
    """Below 48 px the art fills about nine tenths of the tile (0.74 of the canvas, not 0.6), so it
    still reads in Finder's list view."""
    def art_width(im):
        tile = im.getpixel((im.width // 2, round(im.height * 0.12)))[:3]   # (the tile above the art)
        cols = [x for x in range(im.width) for y in range(im.height)
                if im.getpixel((x, y))[3] > 200 and sum(abs(a - b) for a, b in zip(im.getpixel((x, y))[:3], tile)) > 120]
        return (max(cols) - min(cols) + 1) / im.width
    assert 0.55 < art_width(icon.draw_icon(64)) < 0.65
    assert 0.68 < art_width(icon.draw_icon(32)) < 0.8 and 0.68 < art_width(icon.draw_icon(32, "dark")) < 0.8
    for name in ("prose-small-light.png", "prose-small-dark.png"):
        assert os.path.isfile(os.path.join(icon.ICONS, name))


@pytest.mark.skipif(sys.platform != "darwin", reason="a Mac's Dock")
def test_the_dock_icon_is_the_one_for_the_systems_appearance(monkeypatch):
    import AppKit

    from prose._labapp.mac import dockicon
    AppKit.NSApplication.sharedApplication()
    shown = []
    monkeypatch.setattr(dockicon, "_state", {"light": icon.png(64), "dark": icon.png(64, "dark")})
    monkeypatch.setattr(dockicon, "_image", lambda data: shown.append(data) or None)
    monkeypatch.setattr(dockicon, "is_dark", lambda: True)
    assert dockicon.apply() == "dark" and shown[-1] == dockicon._state["dark"]
    monkeypatch.setattr(dockicon, "is_dark", lambda: False)
    assert dockicon.apply() == "light" and shown[-1] == dockicon._state["light"]


@pytest.mark.skipif(sys.platform != "darwin", reason="a Mac's app")
def test_the_app_carries_the_icon_macos_draws_light_or_dark_by_itself(tmp_path):
    """packaging/macos/Assets.car (compiled from prose.icon by labapp's tools/make_mac_icon.py) goes
    into the app with CFBundleIconName, beside the drawn .icns older Macs use."""
    import json
    import os
    import plistlib
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    doc = json.load(open(os.path.join(root, "packaging", "macos", "prose.icon", "icon.json")))
    assert [f.get("appearance") for f in doc["fill-specializations"]] == [None, "dark"]
    for layer in doc["groups"][0]["layers"]:
        assert os.path.isfile(os.path.join(root, "packaging", "macos", "prose.icon", "Assets", layer["image-name"]))
    subprocess.run([sys.executable, os.path.join(root, "packaging", "macos", "make_app.py"), "--dest", str(tmp_path), "--no-register"],
                   check=True, capture_output=True)
    app = tmp_path / "prose.app" / "Contents"
    info = plistlib.load(open(app / "Info.plist", "rb"))
    assert info["CFBundleIconName"] == "prose" and info["CFBundleIconFile"] == "prose"
    assert (app / "Resources" / "Assets.car").read_bytes() == open(os.path.join(root, "packaging", "macos", "Assets.car"), "rb").read()
    assert (app / "Resources" / "prose.icns").is_file()
