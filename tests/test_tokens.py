import json
import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"
TOKENS = (WEB / "tokens.css").read_text(encoding="utf-8")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
# A meta attribute cannot read a token, so it repeats the screen colour and a test keeps them equal.
THEME_COLOUR = re.compile(r'<meta name="theme-color" content="(#[0-9a-fA-F]{6})">')
LEVELS = ["seats", "standing", "crowded", "full"]


def scope(selector: str) -> dict[str, str]:
    block = re.search(rf"^{re.escape(selector)} \{{(.*?)^\}}", TOKENS, re.S | re.M)
    assert block, selector
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block.group(1)))


DARK = scope(":root")
LIGHT = DARK | scope("body.dash, body.halte, body.app")


def colour(name: str, tokens: dict[str, str]) -> str:
    value = tokens[name]
    ref = re.fullmatch(r"var\(--([\w-]+)\)", value)
    return colour(ref.group(1), tokens) if ref else value


def luminance(hex_colour: str) -> float:
    rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg: str, bg: str, tokens: dict[str, str]) -> float:
    lighter, darker = sorted(
        (luminance(colour(fg, tokens)), luminance(colour(bg, tokens))), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


# Level words on the bus stop screen are 100 px or more, so 4.5:1 is the floor for large text and
# red stops at 6:1 to keep its hue. The other three reach the 7:1 the plan asks for.
DARK_MIN = {"seats": 7, "standing": 7, "crowded": 7, "full": 6, "nodata": 7}


@pytest.mark.parametrize("level", DARK_MIN)
def test_level_text_on_the_bus_stop_screen(level):
    assert contrast(f"level-{level}-fg", "surface-screen", DARK) >= DARK_MIN[level]


@pytest.mark.parametrize("level", [*LEVELS, "nodata"])
@pytest.mark.parametrize("surface", ["surface-ops", "surface-ops-card"])
def test_level_colours_on_the_light_monitor(level, surface):
    assert contrast(f"level-{level}-fg", surface, LIGHT) >= 4.5
    assert contrast(f"level-{level}", surface, LIGHT) >= 3


@pytest.mark.parametrize(
    ("fg", "bg", "minimum"),
    [
        ("text", "surface-screen-raised", 7),
        ("text-muted", "surface-screen", 7),
        ("text-muted", "surface-screen-raised", 4.5),
        ("area-women", "surface-screen", 7),
        ("area-women-fg", "area-women", 7),
        ("text", "badge", 4.5),
        ("danger-fg", "danger-bg", 4.5),
        ("notice-fg", "notice-bg", 7),
    ],
)
def test_pairs_on_dark_surfaces(fg, bg, minimum):
    assert contrast(fg, bg, DARK) >= minimum


@pytest.mark.parametrize(
    ("fg", "bg", "minimum"),
    [
        ("ink", "surface-ops", 7),
        ("text-muted-ops", "surface-ops", 4.5),
        ("line-strong-ops", "surface-ops", 3),
    ],
)
def test_pairs_on_light_surfaces(fg, bg, minimum):
    assert contrast(fg, bg, LIGHT) >= minimum


@pytest.mark.parametrize("level", [*LEVELS, "nodata"])
def test_the_digit_in_a_bus_dot_on_the_light_monitor(level):
    # The dot is filled with the level's text colour and the digit is the colour-free cue.
    assert contrast("text", f"level-{level}-fg", LIGHT) >= 4.5


def test_the_light_monitor_overrides_every_level_colour():
    # A level colour written once in the dark block and read on the light page would be too pale.
    light = scope("body.dash, body.halte, body.app")
    for level in [*LEVELS, "nodata"]:
        assert f"level-{level}" in light and f"level-{level}-fg" in light


def test_no_page_writes_a_raw_colour():
    for page in [*WEB.glob("*.css"), *WEB.glob("*.html")]:
        if page.name != "tokens.css":
            text = THEME_COLOUR.sub("", page.read_text(encoding="utf-8"))
            assert not HEX.findall(text), page.name


def test_theme_colour_meta_matches_the_top_of_the_page():
    # The passenger view and the pinned page open with the blue header band, the dark pages with their screen surface.
    for page in WEB.glob("*.html"):
        want = (
            DARK["brand-blue"] if page.name in {"app.html", "pin.html"} else DARK["surface-screen"]
        )
        for colour in THEME_COLOUR.findall(page.read_text(encoding="utf-8")):
            assert colour == want, page.name


@pytest.mark.parametrize("manifest", ["app.webmanifest", "pin.webmanifest"])
def test_manifest_colours_match_the_light_pages(manifest):
    data = json.loads((WEB / manifest).read_text(encoding="utf-8"))
    assert data["theme_color"] == DARK["brand-blue"]
    assert data["background_color"] == LIGHT["surface-board"]


def test_theme_colour_pattern_matches_the_tag_in_the_passenger_view():
    assert THEME_COLOUR.findall('<meta name="theme-color" content="#121a2b">') == ["#121a2b"]


@pytest.mark.parametrize("level", [*LEVELS, "nodata"])
def test_chip_text_on_its_tint(level):
    assert contrast(f"chip-{level}-fg", f"chip-{level}-bg", DARK) >= 4.5


@pytest.mark.parametrize(
    ("fg", "bg", "minimum"),
    [
        ("brand-blue", "surface-board", 7),
        ("text", "brand-blue", 7),
        ("text", "ticker-dark", 7),
        ("text-muted", "ticker-dark", 4.5),
        ("text", "route-red", 4.5),
        ("eta", "surface-ops", 4.5),
        ("ink", "surface-board", 7),
        ("text-muted-ops", "surface-ops", 4.5),
    ],
)
def test_bus_stop_screen_pairs(fg, bg, minimum):
    assert contrast(fg, bg, LIGHT) >= minimum


@pytest.mark.parametrize("line", [*range(1, 15), "other"])
def test_route_badge_text_on_its_colour(line):
    assert contrast(f"route-{line}-fg", f"route-{line}", LIGHT) >= 4.5


def test_font_files_exist():
    files = re.findall(r'url\("([^"]+)"\)', TOKENS)
    assert files
    for name in files:
        assert (WEB / name).is_file(), name
