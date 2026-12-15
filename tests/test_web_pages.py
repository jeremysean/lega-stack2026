import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
SCRIPTS = [*WEB.glob("*.js"), *WEB.glob("components/*.js")]


def test_every_script_import_resolves():
    for script in SCRIPTS:
        for target in re.findall(
            r"""(?:from|import)\s+["'](\.[^"']+)["']""", script.read_text(encoding="utf-8")
        ):
            assert (script.parent / target).is_file(), f"{script.name} imports {target}"


def test_every_component_tag_in_use_is_defined():
    defined = {
        tag
        for script in SCRIPTS
        for tag in re.findall(
            r'customElements\.define\("([\w-]+)"', script.read_text(encoding="utf-8")
        )
    }
    for page in [*WEB.glob("*.html"), *SCRIPTS]:
        for tag in re.findall(
            r"(?:<|createElement\(\")(lega-[\w-]+)", page.read_text(encoding="utf-8")
        ):
            assert tag in defined, f"{page.name} uses <{tag}>, which no script defines"


def test_the_bus_stop_screen_loads_its_script_as_a_module():
    assert '<script type="module" src="halte.js"></script>' in (WEB / "halte.html").read_text(
        encoding="utf-8"
    )


def test_a_page_with_a_picker_loads_it_as_a_module():
    # A classic page script cannot import, so the page loads picker.js itself or through a module script.
    for page in WEB.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        if "<lega-picker" in html:
            assert 'type="module"' in html, page.name


def test_every_page_class_has_rules_in_the_stylesheet():
    # A rebuild of one screen once dropped the rules of the passenger view and left the page unstyled.
    css = (WEB / "style.css").read_text(encoding="utf-8")
    for page in WEB.glob("*.html"):
        body = re.search(r'<body class="([^"]+)"', page.read_text(encoding="utf-8"))
        assert body, page.name
        for name in set(body.group(1).split()) - {"screen"}:
            assert f"body.{name}" in css, (
                f"{page.name} has body.{name}, which style.css never styles"
            )
