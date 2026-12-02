"""Make prose's icon from Kehan Zhao's art: a stack of pages in orange, sky blue and green, with a
vermilion pencil across the front page (prose/ui/icons/prose-art.png, 1024 px, as the artist made
it; used with permission, see THIRD_PARTY_NOTICES.md). The gaps between the pages and around the
pencil are clear in the art, so they show whatever is behind it.

    python tools/make_icon.py        # writes prose/ui/icons/prose-{light,dark}.png (1024 px: the art
                                     # on prose's rounded tile, paper white or a dark slate),
                                     # prose-small-{light,dark}.png (128 px: the small sizes') and
                                     # packaging/macos/prose.icon (the Mac's Icon Composer document)

Where each is used (prose/icon.py): on a Mac, the app's icon for older systems and the running
app's Dock icon are the tiled pictures (light or dark with the system); on macOS 26 and later the
system draws the tile itself from prose.icon, which labapp's tools/make_mac_icon.py compiles into
packaging/macos/Assets.car. Windows and Linux use the art on its own, as the artist made it.

The art sits in the middle 0.6 of the canvas (0.2-0.8), the margins mosaic's panels keep: drawn out
to 0.1-0.9, Stage Manager once showed prose's icon as a blank tile. Run this again only to change
the design. Below 48 pixels (prose/icon.py) the art fills more of the tile, 0.74 of the canvas, so
it still reads at 16 and 32 pixels (Finder's list view on older Macs).

(Until 2 Dec 2026 the icon was a keyboard key with paper and a pencil, drawn here; before 16 Nov
2026, five keys spelling "prose". Both are in this file's history.)
"""
import json
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "prose", "ui", "icons")
ART = os.path.join(ICONS, "prose-art.png")

LOOK = {
    # dark: a dark slate
    "dark": {"tile": (58, 62, 70, 255), "outline": (30, 32, 38, 255)},
    # light: paper white
    "light": {"tile": (250, 249, 246, 255), "outline": (206, 203, 195, 255)},
}
ART_WIDTH = 0.6          # of the canvas: the art's widest extent spans 0.2-0.8
SMALL_ART_WIDTH = 0.74   # below 48 px: 0.13-0.87, about nine tenths of the tile


def tile(s, look):
    """prose's rounded tile, as macOS draws an app's (0.09 in from each edge)."""
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = round(s * 0.09)
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=round(s * 0.2), fill=look["tile"], outline=look["outline"], width=max(2, round(s * 0.012)))
    return im


def art_layer(size=1024, width=ART_WIDTH):
    """The art alone, on a clear ground, scaled so its widest extent spans width of the canvas and
    centred on it: the layer that goes on the tile."""
    with Image.open(ART) as im:
        art = im.convert("RGBA")
    art = art.crop(art.getchannel("A").getbbox())
    scale = size * width / max(art.size)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(art, ((size - art.width) // 2, (size - art.height) // 2))
    return out


def prose_icon(size, appearance="light", width=ART_WIDTH):
    """The art on its rounded tile, the tile drawn four times as big and scaled down, for smooth edges."""
    s = size * 4
    im = tile(s, LOOK[appearance]).resize((size, size), Image.LANCZOS)
    im.alpha_composite(art_layer(size, width))
    return im


def icon_document(folder):
    """prose.icon: the art over a tile that's paper white in Light mode and a dark slate in Dark."""
    os.makedirs(os.path.join(folder, "Assets"), exist_ok=True)
    art_layer().save(os.path.join(folder, "Assets", "art.png"), optimize=True)
    srgb = lambda c: "srgb:" + ",".join(f"{v / 255:.5f}" for v in c[:3]) + ",1.00000"   # noqa: E731
    doc = {"fill-specializations": [{"value": {"solid": srgb(LOOK["light"]["tile"])}},
                                    {"appearance": "dark", "value": {"solid": srgb(LOOK["dark"]["tile"])}}],
           "groups": [{"layers": [{"image-name": "art.png", "name": "art", "glass": False}],
                       "shadow": {"kind": "none", "opacity": 0.5}, "translucency": {"enabled": False, "value": 0.5}}],
           "supported-platforms": {"squares": ["macOS"]}}
    with open(os.path.join(folder, "icon.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")


if __name__ == "__main__":
    for appearance in ("light", "dark"):
        prose_icon(1024, appearance).save(os.path.join(ICONS, f"prose-{appearance}.png"), optimize=True)
        prose_icon(128, appearance, SMALL_ART_WIDTH).save(os.path.join(ICONS, f"prose-small-{appearance}.png"), optimize=True)
        print(appearance, "written")
    # (the README's picture of it: the light one, cut to its tile)
    light = prose_icon(1024, "light")
    light.crop(light.getchannel("A").getbbox()).resize((256, 256), Image.LANCZOS).save(
        os.path.join(ROOT, "docs", "images", "icon.png"), optimize=True)
    print("docs/images/icon.png written")
    # (the Mac's own form of it: compile with labapp's tools/make_mac_icon.py into packaging/macos/Assets.car)
    icon_document(os.path.join(ROOT, "packaging", "macos", "prose.icon"))
    print("packaging/macos/prose.icon written")
