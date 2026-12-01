"""prose's icon: one large old keyboard key with a sheet of paper and a pencil laid across it, in
two appearances, light (the key on paper white) and dark (the key in a keyboard's dark well). Below
48 pixels the sheet's writing lines are left out and its lines are bolder, so it still reads.

The pictures are in ui/icons (drawn by tools/make_icon.py).
The installers make the app's icon from them (packaging/macos/make_app.py and the Windows and Linux
scripts: the light one), and on a Mac the running app's Dock icon follows the system's appearance
(app/window.py, through _labapp/mac/dockicon.py).
"""
from __future__ import annotations

import io
import os

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "icons")
SMALL = 48   # px: below this, the one key


def draw_icon(size: int, appearance: str = "light"):
    """The icon at a size, as a PIL image."""
    from PIL import Image
    appearance = "dark" if appearance == "dark" else "light"
    name = f"prose-key-{appearance}.png" if size < SMALL else f"prose-{appearance}.png"
    with Image.open(os.path.join(ICONS, name)) as im:
        return im.convert("RGBA").resize((size, size), Image.LANCZOS)


def png(size: int = 512, appearance: str = "light") -> bytes:
    out = io.BytesIO()
    draw_icon(size, appearance).save(out, "PNG")
    return out.getvalue()
