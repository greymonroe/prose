"""prose's icon (prose/icon.py): one keyboard key with paper and a pencil, in a light and a dark
appearance, drawn bolder at small sizes; the installers' icon and, on a Mac, the Dock icon that
follows the system."""
import os
import sys

import pytest

from prose import icon


def test_the_icon_has_a_light_and_a_dark_appearance():
    light, dark = icon.draw_icon(256), icon.draw_icon(256, "dark")
    assert light.size == dark.size == (256, 256) and light.getpixel((0, 0))[3] == 0   # (clear corners)
    tile = (128, 40)                                    # (the tile, above the key)
    assert sum(light.getpixel(tile)[:3]) > 720 and sum(dark.getpixel(tile)[:3]) < 230
    key = (79, 154)                                     # (the key's top, left of the paper: the same putty in both)
    assert light.getpixel(key)[:3] == dark.getpixel(key)[:3] and 600 < sum(light.getpixel(key)[:3]) < 700
    # The key stands off the light tile: the tile is paler than it is
    assert sum(light.getpixel(tile)[:3]) - sum(light.getpixel(key)[:3]) > 60
    assert icon.png(64, "dark")[:8] == b"\x89PNG\r\n\x1a\n"


def test_small_sizes_are_drawn_bolder():
    big, small = icon.draw_icon(64), icon.draw_icon(32)
    assert small.size == (32, 32) and big.size == (64, 64)
    # (the key's putty top and the paper's white both still show at 32 px)
    assert 600 < sum(small.getpixel((10, 19))[:3]) < 700
    assert max(sum(small.getpixel((x, y))[:3]) for x in range(12, 20) for y in range(8, 14)) > 735
    for name in ("prose-light.png", "prose-dark.png", "prose-key-light.png", "prose-key-dark.png"):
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
