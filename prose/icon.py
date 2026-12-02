"""prose's icon: Kehan Zhao's art, a stack of pages with a pencil across the front one (used with
permission: THIRD_PARTY_NOTICES.md). On a Mac it sits on a rounded tile, in two appearances, light
(paper white) and dark (a dark slate); on Windows and Linux it's the art on its own, as the artist
made it ("plain"). Below 48 pixels the tiled ones show the art bigger on the tile, so it still reads.

The pictures are in ui/icons (prose-art.png is the artist's file; the tiled ones are made from it
by tools/make_icon.py). The installers make the app's icon from them (packaging/macos/make_app.py:
the light one; the Windows and Linux scripts: the plain one), and on a Mac the running app's Dock
icon follows the system's appearance (app/window.py, through _labapp/mac/dockicon.py).
"""
from __future__ import annotations

import io
import os

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "icons")
FILES = {"light": "prose-light.png", "dark": "prose-dark.png", "plain": "prose-art.png"}
SMALL = 48   # px: below this, the art bigger on the tile (prose-small-light.png, -dark.png)


def draw_icon(size: int, appearance: str = "light"):
    """The icon at a size, as a PIL image: "light" or "dark" (on its tile), or "plain" (the art alone)."""
    from PIL import Image
    name = FILES.get(appearance, FILES["light"])
    if size < SMALL and appearance != "plain":
        name = name.replace("prose-", "prose-small-")
    with Image.open(os.path.join(ICONS, name)) as im:
        return im.convert("RGBA").resize((size, size), Image.LANCZOS)


def draw_plain(size: int):
    """The art alone, for the Windows and Linux installers."""
    return draw_icon(size, "plain")


def png(size: int = 512, appearance: str = "light") -> bytes:
    out = io.BytesIO()
    draw_icon(size, appearance).save(out, "PNG")
    return out.getvalue()
