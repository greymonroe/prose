"""Pictures that come in by pasting: fetched from where the pasted HTML points (Word's own copies
on this Mac, Google's links, or inside the page), and turned into a kind prose places (PDF, PNG,
JPEG; others become PNG)."""
from __future__ import annotations

import base64
import io
import os
import urllib.parse
import urllib.request

MAX_BYTES = 60 * 1024 * 1024
READABLE = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".webp", ".pdf", ".emf", ".emz", ".wmf"}


class PictureError(Exception):
    """Why a pasted picture couldn't be had, in words for the person pasting."""


def sniff(data: bytes) -> str | None:
    """A picture's kind from its first bytes: ".pdf", ".png", ".jpg", ".gif", ".tiff", ".webp",
    ".bmp", ".emf", or None."""
    head = data[:64]
    if head.startswith(b"%PDF"):
        return ".pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8"):
        return ".jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tiff"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head[:2] == b"BM":
        return ".bmp"
    if len(head) >= 44 and head[40:44] == b" EMF":
        return ".emf"
    if head[:2] == b"\x1f\x8b":
        return ".emz"
    return None


def fetch(src: str, timeout: float = 20.0) -> bytes:
    """The bytes of a picture from a data:, file: or http(s): address."""
    if not src:
        raise PictureError("the copy didn't include it; copy the picture on its own")
    if src.startswith("data:"):
        header, _, payload = src.partition(",")
        try:
            return base64.b64decode(payload) if ";base64" in header else urllib.parse.unquote_to_bytes(payload)
        except ValueError as exc:
            raise PictureError("its data was damaged") from exc
    url = urllib.parse.urlparse(src)
    if url.scheme == "file":
        path = urllib.request.url2pathname(url.path)
        if os.path.splitext(path)[1].lower() not in READABLE:
            raise PictureError("it isn't a picture file")
        try:
            with open(path, "rb") as fh:
                data = fh.read(MAX_BYTES + 1)
        except FileNotFoundError as exc:
            raise PictureError("Word's copy of it is gone; copy it again") from exc
        except PermissionError as exc:
            raise PictureError("macOS didn't let prose read Word's copy of it") from exc
    elif url.scheme in ("http", "https"):
        req = urllib.request.Request(src, headers={"User-Agent": "prose"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read(MAX_BYTES + 1)
        except OSError as exc:
            raise PictureError(f"it couldn't be downloaded: {getattr(exc, 'reason', exc)}") from exc
    else:
        raise PictureError("the copy didn't include it; copy the picture on its own")
    if len(data) > MAX_BYTES:
        raise PictureError("it's bigger than 60 MB")
    return data


def placeable(data: bytes, size_pt: tuple[float, float] | None = None) -> tuple[bytes, str]:
    """(bytes, extension) prose can place: PDF, PNG and JPEG as they are, others as PNG (at the
    size size_pt gives, in points, when it's known)."""
    kind = sniff(data)
    if kind in (".pdf", ".png", ".jpg"):
        return data, kind
    if kind in (".emf", ".emz"):
        raise PictureError("it's a Windows drawing (EMF), which prose can't read; save it as PDF or PNG and use Insert ▸ Picture")
    if kind is None:
        raise PictureError("it isn't a picture prose can read")
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.seek(0)
            dpi = im.info.get("dpi", (96, 96))[0] or 96
            if size_pt and size_pt[0] > 0:
                dpi = im.size[0] * 72 / size_pt[0]
            frame = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P", "PA") else "RGB")
            out = io.BytesIO()
            frame.save(out, "PNG", dpi=(dpi, dpi))
    except OSError as exc:
        raise PictureError("it isn't a picture prose can read") from exc
    return out.getvalue(), ".png"
