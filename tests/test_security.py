import re
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from lega import api
from lega.api import WEB, app
from lega.security import RateLimit


def script_src(resp) -> str:
    return re.search(r"script-src ([^;]*)", resp.headers["content-security-policy"]).group(1)


@pytest.mark.parametrize("path", ["/halte.html", "/api/stops", "/api/levels", "/nope.html"])
def test_every_response_has_security_headers(path):
    resp = TestClient(app).get(path)
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in resp.headers["content-security-policy"]
    assert "geolocation=(self)" in resp.headers["permissions-policy"]


@pytest.mark.parametrize("page", ["index.html", "pin.html", "app.html", "halte.html"])
def test_pages_without_inline_scripts_forbid_them(page):
    client = TestClient(app)
    assert script_src(client.get(f"/{page}")) == "'self'"
    assert script_src(client.get("/")) == "'self'"
    assert "'unsafe-inline'" in script_src(client.get("/dashboard.html"))


@pytest.mark.parametrize("page", ["index.html", "pin.html", "app.html", "halte.html"])
def test_pages_with_a_strict_policy_have_no_inline_script(page):
    html = (WEB / page).read_text(encoding="utf-8")
    assert "<script>" not in html
    assert not re.search(r"\son[a-z]+=", html)


def test_operator_monitor_is_not_indexed():
    client = TestClient(app)
    assert client.get("/dashboard.html").headers["x-robots-tag"] == "noindex"
    assert "x-robots-tag" not in client.get("/pin.html").headers


def test_missing_page_gets_the_404_page_and_api_keeps_json():
    client = TestClient(app)
    page = client.get("/no-such-page")
    assert page.status_code == 404
    assert "Page not found" in page.text
    assert "Concept for Transjakarta. Not affiliated." in page.text
    api_404 = client.get("/api/stops/NOPE/arrivals")
    assert api_404.status_code == 404
    assert api_404.json()["detail"].startswith("unknown stop")


def test_privacy_page_is_linked_from_the_pinned_page():
    client = TestClient(app)
    privacy = client.get("/privacy.html")
    assert privacy.status_code == 200
    assert "never sent to our server" in privacy.text
    assert 'href="privacy.html"' in client.get("/pin.html").text


def test_every_local_link_in_the_web_pages_resolves():
    client = TestClient(app)
    for page in WEB.glob("*.html"):
        for link in re.findall(
            r'(?:href|src)="(?!https?:)([^"#:]+)', page.read_text(encoding="utf-8")
        ):
            path = "/" + link.split("?")[0].lstrip("/")
            assert client.get(path).status_code == 200, f"{page.name} links to missing {link}"


def test_cross_origin_reads_need_a_listed_origin():
    resp = TestClient(app).get("/api/stops", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in resp.headers


def test_stream_connects_are_rate_limited_per_ip(monkeypatch):
    limit = RateLimit(3)
    monkeypatch.setitem(app.dependency_overrides, api.sse_connects, limit)
    client = TestClient(app)
    # An unknown stop answers 404 at once, so no stream stays open, but each try still counts.
    codes = [client.get("/api/stops/NOPE/stream").status_code for _ in range(4)]
    assert codes == [404, 404, 404, 429]
    assert client.get("/api/stops/NOPE/stream").headers["retry-after"] == "60"


def from_ip(ip: str) -> SimpleNamespace:
    return SimpleNamespace(client=SimpleNamespace(host=ip))


def test_rate_limit_counts_each_ip_on_its_own():
    limit = RateLimit(1)
    limit(from_ip("10.0.0.1"))
    with pytest.raises(HTTPException) as e:
        limit(from_ip("10.0.0.1"))
    assert e.value.status_code == 429
    limit(from_ip("10.0.0.2"))


def test_rate_limit_forgets_requests_older_than_a_minute(monkeypatch):
    limit = RateLimit(1)
    now = [1000.0]
    monkeypatch.setattr("lega.security.time.monotonic", lambda: now[0])
    limit(from_ip("10.0.0.1"))
    with pytest.raises(HTTPException):
        limit(from_ip("10.0.0.1"))
    now[0] += 61
    limit(from_ip("10.0.0.1"))


def test_only_the_operator_monitor_may_load_map_tiles():
    client = TestClient(app)
    monitor = client.get("/dashboard.html").headers["content-security-policy"]
    assert "https://tile.openstreetmap.org" in monitor
    for page in ["/", "/app.html", "/pin.html", "/halte.html", "/no-such-page"]:
        assert "openstreetmap" not in client.get(page).headers["content-security-policy"]
