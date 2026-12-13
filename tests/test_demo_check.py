import http.client

from lega.demo_check import Http, run

GOOD = {
    "/api/health": (200, {"ok": True, "last_ok_ago_s": 0.4, "failed_ticks": 0, "last_error": None}),
    "/api/stops": (200, [{"id": "G00034"}]),
    "/api/stops/G00034/arrivals": (
        200,
        {"simulated": True, "sim_ok": True, "stop": {"name": "Bundaran HI"}, "arrivals": [{}]},
    ),
    "/api/fleet?trip=1-R07": (200, {"route": "1", "buses": [{}]}),
}


class Fake(Http):
    def __init__(self, responses):
        super().__init__("http://test")
        self.responses = responses

    def get_json(self, path):
        return self.responses[path]

    def first_event(self, path):
        return {"arrivals": []}


def check(responses, monkeypatch):
    monkeypatch.setattr("lega.demo_check.urllib.request.urlopen", _page)
    lines: list[str] = []
    return run(Fake(responses), "G00034", "1-R07", out=lines.append), lines


class _page:
    status = 200

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_every_check_passes_on_a_healthy_app(monkeypatch):
    ok, lines = check(GOOD, monkeypatch)
    assert ok
    assert lines[-1] == "ALL PASS"


def test_a_stalled_simulator_fails_the_run(monkeypatch):
    stalled = GOOD | {
        "/api/health": (503, {"ok": False, "last_ok_ago_s": 30.0, "failed_ticks": 60}),
    }
    ok, lines = check(stalled, monkeypatch)
    assert not ok
    assert any(line.startswith("FAIL health") for line in lines)
    assert lines[-1] == "NOT READY"


def test_an_empty_board_fails_the_run(monkeypatch):
    board = dict(GOOD["/api/stops/G00034/arrivals"][1], arrivals=[])
    ok, lines = check(GOOD | {"/api/stops/G00034/arrivals": (200, board)}, monkeypatch)
    assert not ok
    assert "FAIL arrivals: no bus with a reading yet" in lines


def test_a_missing_operator_token_says_how_to_fix_it(monkeypatch):
    ok, lines = check(GOOD | {"/api/fleet?trip=1-R07": (401, {"detail": "x"})}, monkeypatch)
    assert not ok
    assert any(line.startswith("FAIL fleet") and "LEGA_OPERATOR_TOKEN" in line for line in lines)


def test_the_token_goes_in_a_bearer_header(monkeypatch):
    sent = []

    class Resp(_page):
        def read(self):
            return b"{}"

    def urlopen(req, timeout):
        sent.append(req)
        return Resp()

    monkeypatch.setattr("lega.demo_check.urllib.request.urlopen", urlopen)
    Http("http://test", token="t").get_json("/api/fleet")
    Http("http://test").get_json("/api/stops")
    assert sent[0].get_header("Authorization") == "Bearer t"
    assert sent[1].get_header("Authorization") is None


def test_a_down_app_is_not_called_a_stalled_simulator(monkeypatch):
    ok, lines = check(GOOD | {"/api/health": (502, None)}, monkeypatch)
    assert not ok
    assert "FAIL health: HTTP 502" in lines


def test_several_platforms_are_each_checked(monkeypatch):
    many = GOOD | {"/api/stops": (200, [{"id": "G00034"}, {"id": "G00035"}])}
    many["/api/stops/G00034,G00035/arrivals"] = many["/api/stops/G00034/arrivals"]
    lines: list[str] = []
    monkeypatch.setattr("lega.demo_check.urllib.request.urlopen", _page)
    assert run(Fake(many), "G00034,G00035", "1-R07", out=lines.append)
    assert not run(Fake(many), "G00034,G00099", "1-R07", out=lines.append)
    assert "FAIL stops: stop G00099 is not listed" in lines


def test_a_cut_stream_is_a_failed_check_not_a_crash(monkeypatch):
    class Cut(Fake):
        def first_event(self, path):
            raise http.client.IncompleteRead(b"")

    lines: list[str] = []
    monkeypatch.setattr("lega.demo_check.urllib.request.urlopen", _page)
    assert not run(Cut(GOOD), "G00034", "1-R07", out=lines.append)
    assert lines[-1] == "NOT READY"


def test_an_html_error_page_keeps_the_status(monkeypatch):
    import io
    import urllib.error

    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, io.BytesIO(b"<html>"))

    monkeypatch.setattr("lega.demo_check.urllib.request.urlopen", urlopen)
    assert Http("http://test").get_json("/api/health") == (502, None)
