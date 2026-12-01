"""Draw prose's icon: one large old keyboard key, its top printed with a sheet of paper and a yellow
pencil laid down across it, in soft warm-grey lines. Two appearances: light (the key on paper white,
paler and cooler than it, so it stands off it) and dark (the key in a keyboard's dark well). At the
small sizes (below about 48 pixels) the sheet's writing lines are left out and the lines are bolder,
so it still reads.

    python tools/make_icon.py        # writes prose/ui/icons/prose-{light,dark}.png (1024 px) and
                                     # prose-key-{light,dark}.png (128 px, the small sizes' drawing)

(Until 16 Nov 2026 the icon was five keys spelling "prose"; Matthew chose this one that day.)

The icon is kept as pictures: the installers on every system, and the running app, read those
(prose/icon.py). This also writes the Mac's Icon Composer document, packaging/macos/prose.icon,
which labapp's tools/make_mac_icon.py compiles into packaging/macos/Assets.car: with that in the
app, macOS 26 and later draw the icon light or dark with the system. Its layer keeps the key inside
the margins mosaic's panels keep (0.2-0.8 of the canvas): drawn out to 0.1-0.9, Stage Manager showed
prose's icon as a blank tile. Run this again only to change the design.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

# The key is the same in both: old keyboard putty, a darker skirt
KEY = {"skirt": (198, 189, 163, 255), "edge": (148, 139, 114, 255), "top": (232, 225, 203, 255), "rim": (211, 203, 178, 255),
       "dish": (240, 234, 215, 255)}
LOOK = {
    # dark: the keyboard's dark well
    "dark": {"tile": (58, 62, 70, 255), "outline": (30, 32, 38, 255), "shadow": 120},
    # light: paper white, cooler and paler than the key, so it stands off it
    "light": {"tile": (250, 249, 246, 255), "outline": (206, 203, 195, 255), "shadow": 70},
}
# What's printed on the key: soft, a warm grey-brown rather than black
INK = (96, 90, 78, 255)
WRITING = (150, 143, 128, 255)
PAPER = (252, 250, 243, 255)
PENCIL = {"body": (242, 204, 96, 255), "facet": (226, 184, 80, 255), "wood": (232, 205, 160, 255),
          "band": (190, 190, 184, 255), "eraser": (232, 160, 168, 255)}
KEY_WIDTH = 0.6          # of the canvas: the key spans 0.2-0.8
PENCIL_ANGLE = -22       # degrees: laid down across the page, point to the lower left


def tile(s, look):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = round(s * 0.09)
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=round(s * 0.2), fill=look["tile"], outline=look["outline"], width=max(2, round(s * 0.012)))
    return im


def keycap(im, cx, cy, w, look):
    """The key, with its shadow; returns its top's box (where the symbol goes)."""
    box = (cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle((box[0], box[1] + w * 0.06, box[2], box[3] + w * 0.06), radius=w * 0.14, fill=(0, 0, 0, look["shadow"]))
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(w * 0.05)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(box, radius=w * 0.14, fill=KEY["skirt"], outline=KEY["edge"], width=max(1, round(w * 0.012)))
    inset, lift = w * 0.13, w * 0.05
    top = (box[0] + inset, box[1] + inset - lift, box[2] - inset, box[3] - inset - lift)
    d.rounded_rectangle(top, radius=w * 0.1, fill=KEY["top"], outline=KEY["rim"], width=max(1, round(w * 0.012)))
    d.rounded_rectangle((top[0] + w * 0.03, top[1] + w * 0.03, top[2] - w * 0.03, top[1] + w * 0.2), radius=w * 0.08, fill=KEY["dish"])
    return top


def _turn(points, cx, cy, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in points]


def paper_and_pencil(im, top, small=False):
    """A sheet with a folded corner (its writing left out when small), and a pencil laid across it
    with a soft shadow under it."""
    x0, y0, x1, y1 = top
    W, H = x1 - x0, y1 - y0
    lw = max(2, round(W * (0.04 if small else 0.024)))
    d = ImageDraw.Draw(im)
    px0, py0, px1, py1 = x0 + W * 0.24, y0 + H * 0.13, x0 + W * 0.76, y0 + H * 0.85
    fold = W * 0.12
    d.polygon([(px0, py0), (px1 - fold, py0), (px1, py0 + fold), (px1, py1), (px0, py1)], fill=PAPER, outline=INK, width=lw)
    d.line([(px1 - fold, py0), (px1 - fold, py0 + fold), (px1, py0 + fold)], fill=INK, width=lw, joint="curve")
    if not small:
        for k in range(5):
            yy = py0 + H * (0.22 + k * 0.1)
            d.line([(px0 + W * 0.07, yy), (px1 - W * (0.08 if k < 4 else 0.22), yy)], fill=WRITING, width=max(1, round(lw * 0.8)))
    cx, cy = x0 + W * 0.52, y0 + H * 0.65
    L, T = W * 0.78, W * (0.14 if small else 0.115)
    body = [(cx - L * 0.32, cy - T / 2), (cx + L * 0.38, cy - T / 2), (cx + L * 0.38, cy + T / 2), (cx - L * 0.32, cy + T / 2)]
    tip = [(cx - L * 0.32, cy - T / 2), (cx - L * 0.5, cy), (cx - L * 0.32, cy + T / 2)]
    lead = [(cx - L * 0.44, cy - T * 0.17), (cx - L * 0.5, cy), (cx - L * 0.44, cy + T * 0.17)]
    # (the metal band and the eraser wide enough that their colours show inside the outline)
    band = [(cx + L * 0.38, cy - T / 2), (cx + L * 0.45, cy - T / 2), (cx + L * 0.45, cy + T / 2), (cx + L * 0.38, cy + T / 2)]
    eraser = [(cx + L * 0.45, cy - T / 2), (cx + L * 0.55, cy - T / 2), (cx + L * 0.55, cy + T / 2), (cx + L * 0.45, cy + T / 2)]
    turn = lambda p: _turn(p, cx, cy, PENCIL_ANGLE)  # noqa: E731
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon(turn([(x, y + T * 0.45) for x, y in body[:1] + eraser[1:3] + body[3:] + tip[1:2]]), fill=(0, 0, 0, 45))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(T * 0.35)))
    d = ImageDraw.Draw(im)
    d.polygon(turn(body), fill=PENCIL["body"], outline=INK, width=lw)
    if not small:
        d.line(turn([(cx - L * 0.32, cy), (cx + L * 0.38, cy)]), fill=PENCIL["facet"], width=max(1, round(lw * 0.6)))
    d.polygon(turn(tip), fill=PENCIL["wood"], outline=INK, width=lw)
    d.polygon(turn(lead), fill=INK)
    thin = max(1, round(lw * 0.6))
    d.polygon(turn(band), fill=PENCIL["band"], outline=INK, width=thin)
    d.polygon(turn(eraser), fill=PENCIL["eraser"], outline=INK, width=thin)


def prose_icon(size, appearance="light", small=False):
    """The icon on its rounded tile, drawn four times as big and scaled down, for smooth edges."""
    s = size * 4
    look = LOOK[appearance]
    im = tile(s, look)
    top = keycap(im, s / 2, s / 2 + s * 0.015, s * KEY_WIDTH, look)
    paper_and_pencil(im, top, small)
    return im.resize((size, size), Image.LANCZOS)


def key_layer(size=1024):
    """The key alone, on a clear ground: the layer of the Mac's Icon Composer document
    (packaging/macos/prose.icon), where macOS draws the tile itself, paper white or the dark well."""
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    top = keycap(im, s / 2, s / 2 + s * 0.015, s * KEY_WIDTH, {"shadow": 95})
    paper_and_pencil(im, top)
    return im.resize((size, size), Image.LANCZOS)


def icon_document(folder):
    """prose.icon: the key over a tile that's paper white in Light mode and the dark well in Dark."""
    import json
    os.makedirs(os.path.join(folder, "Assets"), exist_ok=True)
    old = os.path.join(folder, "Assets", "keys.png")   # (the five keys' layer, before 16 Nov 2026)
    if os.path.exists(old):
        os.remove(old)
    key_layer().save(os.path.join(folder, "Assets", "key.png"), optimize=True)
    srgb = lambda c: "srgb:" + ",".join(f"{v / 255:.5f}" for v in c[:3]) + ",1.00000"   # noqa: E731
    doc = {"fill-specializations": [{"value": {"solid": srgb(LOOK["light"]["tile"])}},
                                    {"appearance": "dark", "value": {"solid": srgb(LOOK["dark"]["tile"])}}],
           "groups": [{"layers": [{"image-name": "key.png", "name": "key", "glass": False}],
                       "shadow": {"kind": "none", "opacity": 0.5}, "translucency": {"enabled": False, "value": 0.5}}],
           "supported-platforms": {"squares": ["macOS"]}}
    with open(os.path.join(folder, "icon.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prose", "ui", "icons")
    os.makedirs(out, exist_ok=True)
    for appearance in ("light", "dark"):
        prose_icon(1024, appearance).save(os.path.join(out, f"prose-{appearance}.png"), optimize=True)
        prose_icon(128, appearance, small=True).save(os.path.join(out, f"prose-key-{appearance}.png"), optimize=True)
        print(appearance, "written")
    # (the Mac's own form of it: compile with labapp's tools/make_mac_icon.py into packaging/macos/Assets.car)
    icon_document(os.path.join(os.path.dirname(out), os.pardir, os.pardir, "packaging", "macos", "prose.icon"))
    print("packaging/macos/prose.icon written")
