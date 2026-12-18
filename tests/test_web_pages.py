import gzip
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
    css = (WEB / "style.css").read_text(encoding="utf-8") + (WEB / "landing.css").read_text(
        encoding="utf-8"
    )
    for page in WEB.glob("*.html"):
        body = re.search(r'<body class="([^"]+)"', page.read_text(encoding="utf-8"))
        assert body, page.name
        for name in set(body.group(1).split()) - {"screen"}:
            assert f"body.{name}" in css, (
                f"{page.name} has body.{name}, which style.css never styles"
            )


def _assets(page: Path) -> set[Path]:
    # Follows what a browser fetches: page links and scripts, CSS imports and fonts, script imports.
    found: set[Path] = set()
    todo = [page]
    while todo:
        file = todo.pop()
        text = file.read_text(encoding="utf-8")
        if file.suffix == ".html":
            refs = re.findall(r"""(?:src|href)="([^"#:]+\.(?:css|js|svg))""", text)
        elif file.suffix == ".css":
            refs = re.findall(r"""(?:url\(|@import url\()["']?([^"')]+)""", text)
        else:
            refs = [r[2:] for r in re.findall(r"""from\s+["'](\./[^"']+)""", text)]
        for ref in refs:
            asset = (file.parent / ref).resolve()
            if asset not in found:
                found.add(asset)
                if asset.suffix in {".css", ".js"}:
                    todo.append(asset)
    return found


def test_the_landing_page_files_exist_and_it_links_the_four_screens():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for ref in re.findall(r"""(?:src|href)="((?:img/)?[\w./-]+\.(?:css|js|svg|webp|png))""", html):
        assert (WEB / ref).is_file(), f"index.html links {ref}"
    for screen in ("halte.html", "app.html", "pin.html", "dashboard.html"):
        assert f'href="{screen}' in html


def test_the_pinned_page_loads_the_modules_for_the_elements_its_script_writes():
    page = (WEB / "pin.html").read_text(encoding="utf-8")
    script = (WEB / "pin.js").read_text(encoding="utf-8")
    for element, module in [("lega-route-badge", "route-badge"), ("lega-bus-card", "bus-card")]:
        assert element in script + page
        assert f'src="components/{module}.js"' in page, element


def test_the_pinned_page_stays_under_50_kb_as_the_proxy_serves_it():
    # Plan section 16. The proxy gzips text (docs/deploy-aws.md). Fonts are already compressed.
    size = len(gzip.compress((WEB / "pin.html").read_bytes()))
    for asset in _assets(WEB / "pin.html"):
        data = asset.read_bytes()
        size += len(data) if asset.suffix == ".woff2" else len(gzip.compress(data))
    assert size <= 50_000, f"the pinned page transfers {size} bytes"


def test_the_monitor_opens_with_a_skip_link_to_the_alert_queue():
    body = (WEB / "dashboard.html").read_text(encoding="utf-8").split("<body", 1)[1]
    first = re.search(r"<(?:a|button|input|select|textarea)\b[^>]*>", body)
    assert first and 'href="#queue-title"' in first.group(0)
    assert re.search(r'<h2 id="queue-title" tabindex="-1">Alert queue</h2>', body)


def test_map_dots_off_the_selected_route_show_the_level_by_fill_not_colour_alone():
    page = (WEB / "dashboard.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert page.count("On other routes the dot fills like the bars") == 3
    assert re.search(r'class: "wedge"', page)
    for level, share in [("l1", "25%"), ("l2", "50%"), ("l3", "75%"), ("l4", "100%")]:
        assert re.search(rf"\.map-bus\.{level}, \.osm-bus\.{level} {{[^}}]*--share: {share}", css)
    assert ".osm-bus.pie {" in css and ".map-bus.pie circle {" in css
