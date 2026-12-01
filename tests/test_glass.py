"""Liquid Glass (View ▸ Glass): text over the glass stays readable. prose's see-through colours
(prose/ui/css/glass.css) over the worst the Mac's glass shows behind a window (_labapp/glass.py
WORST: the light glass over black, the dark glass over white) keep 4.5:1 for every text colour
on the ribbon, panes and status bar, at every level, light and dark; pop-ups too, over the glass
and over the page. And the app's side of it: set_glass hands the level to labapp."""
import re
from pathlib import Path

import pytest

from prose._labapp import glass

UI = Path(__file__).resolve().parents[1] / "prose" / "ui" / "css"
APP_CSS = (UI / "app.css").read_text(encoding="utf-8")
GLASS_CSS = (UI / "glass.css").read_text(encoding="utf-8")


def tokens(selector: str) -> dict:
    """The --name: #hex colours in app.css's block for a selector."""
    block = re.search(re.escape(selector) + r" \{(.*?)\n\}", APP_CSS, re.S).group(1)
    return {k: v for k, v in re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,6})\s*;", block)}


LIGHT = tokens(":root")
DARK = {**LIGHT, **tokens(':root[data-theme="dark"]')}


def amounts(level: str, dark: bool) -> tuple[float, float]:
    """(chrome, pop-up) amounts, 0-1, from glass.css."""
    sel = (r':root\[data-theme="dark"\]' if dark else ":root") + rf'\[data-glass="{level}"\]'
    m = re.search(sel + r" \{ --glass-a: (\d+)%; --glass-pop-a: (\d+)%; \}", GLASS_CSS)
    if m is None and dark:
        return amounts(level, False)
    return int(m.group(1)) / 100, int(m.group(2)) / 100


def contrast_amounts() -> tuple[float, float]:
    m = re.search(r':root\[data-glass-contrast="more"\]:not\(\[data-glass="off"\]\) \{ --glass-a: (\d+)%; --glass-pop-a: (\d+)%; \}', GLASS_CSS)
    return int(m.group(1)) / 100, int(m.group(2)) / 100


def css_amount(pattern: str) -> float:
    return int(re.search(pattern, GLASS_CSS).group(1)) / 100


def inks(t: dict) -> dict:
    """The text colours on glass: ink, and the greys taken part of the way to it (glass.css)."""
    two = css_amount(r"--ink-2: color-mix\(in srgb, var\(--glass-ink-2\) (\d+)%")
    three = css_amount(r"--ink-3: color-mix\(in srgb, var\(--glass-ink-3\) (\d+)%")
    return {"ink": t["ink"], "ink-2": glass.mix(t["ink-2"], t["ink"], two), "ink-3": glass.mix(t["ink-3"], t["ink"], three)}


def shaded(colour: str, dark: bool) -> tuple:
    """A chrome colour as it is on glass: a shade darker in Dark (glass.css --glass-shade)."""
    shade = css_amount(r':root\[data-theme="dark"\] \{ --glass-shade: (\d+)%; \}') if dark else 1.0
    return glass.mix(colour, "#000000", shade)


CASES = [(level, dark) for level in ("subtle", "standard", "clear", "contrast") for dark in (False, True)]


@pytest.mark.parametrize("level,dark", CASES)
def test_chrome_text_over_glass(level, dark):
    t = DARK if dark else LIGHT
    a = contrast_amounts()[0] if level == "contrast" else amounts(level, dark)[0]
    for panel in ("chrome", "chrome-2", "surface", "surface-2"):
        for name, ink in inks(t).items():
            got = glass.worst_contrast(ink, shaded(t[panel], dark), a, dark)
            assert got >= 4.5, f"{name} on {panel} at {level} ({'dark' if dark else 'light'}): {got:.2f}"


@pytest.mark.parametrize("level,dark", CASES)
def test_popup_text_over_glass_and_page(level, dark):
    t = DARK if dark else LIGHT
    a = contrast_amounts()[1] if level == "contrast" else amounts(level, dark)[1]
    worst = [glass.WORST[(m, "dark" if dark else "light")] for m in ("glass", "vibrancy")] + [0, 255]
    for panel in ("menu", "surface", "chrome"):
        for name, ink in inks(t).items():
            for back in worst:
                got = glass.contrast(ink, glass.mix(t[panel], (back,) * 3, a))
                assert got >= 4.5, f"{name} on a {panel} pop-up at {level} over {back}: {got:.2f}"


def test_levels_go_from_most_to_least_colour():
    for dark in (False, True):
        a = [amounts(level, dark)[0] for level in ("subtle", "standard", "clear")]
        assert a == sorted(a, reverse=True) and a[-1] < 0.75, a


def test_set_glass_hands_the_level_to_labapp(monkeypatch):
    from prose.app.api import Api
    got = {}

    def fake_apply(window, level, titlebar=None):
        got.update(window=window, level=level, titlebar=titlebar)
        return glass.state(level, {"reduceTransparency": False, "increaseContrast": False}, "glass")
    monkeypatch.setattr(glass, "apply", fake_apply)
    monkeypatch.setattr(glass, "watch", lambda cb: got.setdefault("watched", cb))
    api = Api.__new__(Api)
    api._windows, api._caller = {"1": "window one"}, type("C", (), {"win": "1"})()
    st = api.set_glass("clear", [243, 243, 245, 0.4])
    assert got["window"] == "window one" and got["level"] == "clear" and got["titlebar"] == [243, 243, 245, 0.4]
    assert st["effective"] == "clear" and st["material"] == "glass" and callable(got["watched"])


def test_set_glass_falls_back_to_the_page_imitation(monkeypatch):
    from prose.app.api import Api

    def broken(*a, **k):
        raise RuntimeError("no glass here")
    monkeypatch.setattr(glass, "apply", broken)
    monkeypatch.setattr(glass, "watch", lambda cb: None)
    api = Api.__new__(Api)
    api._windows, api._caller = {"1": object()}, type("C", (), {"win": "1"})()
    assert api.set_glass("standard")["material"] == "css"
