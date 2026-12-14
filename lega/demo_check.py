"""Check a running Lega app before a rehearsal or the pitch (#27).

Run:  python -m lega.demo_check [http://localhost:8000] [--stop G00034] [--trip 1-R07]
Env:  LEGA_OPERATOR_TOKEN  the server's operator token, sent to /api/fleet (#32)

Each check prints PASS or FAIL with a reason. The exit code is 0 only when every check passes,
so a rehearsal starts only on a clean run. Uses the standard library only.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

TIMEOUT_S = 5.0


class CheckFailed(Exception):
    pass


class Http:
    """The two calls the checks need, against a base URL."""

    def __init__(self, base: str, timeout: float = TIMEOUT_S, token: str = ""):
        self.base, self.timeout, self.token = base.rstrip("/"), timeout, token

    def get_json(self, path: str) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        req = urllib.request.Request(self.base + path, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"null")
            except ValueError:  # a proxy's HTML error page
                return e.code, None

    def first_event(self, path: str) -> Any:
        """The data of the first Server-Sent Event on `path`."""
        with urllib.request.urlopen(self.base + path, timeout=self.timeout) as r:
            for raw in r:
                line = raw.decode("utf-8").strip()
                if line.startswith("data:"):
                    return json.loads(line[5:])
        raise CheckFailed("stream closed before the first event")


@dataclass
class Check:
    name: str
    run: Callable[[Http], str]


def _expect(ok: bool, reason: str) -> None:
    if not ok:
        raise CheckFailed(reason)


def checks(stop: str, trip: str) -> list[Check]:
    def health(h: Http) -> str:
        status, body = h.get_json("/api/health")
        _expect(status != 503, f"HTTP 503, simulator stalled: {body}")
        _expect(status == 200, f"HTTP {status}")
        return f"last good tick {body['last_ok_ago_s']} s ago, {body['failed_ticks']} failed ticks"

    def stops(h: Http) -> str:
        status, body = h.get_json("/api/stops")
        _expect(status == 200, f"HTTP {status}")
        listed = {s["id"] for s in body}
        missing = [i for i in stop.split(",") if i not in listed]
        _expect(not missing, f"stop {', '.join(missing)} is not listed")
        return f"{len(body)} platforms, {stop} listed"

    def arrivals(h: Http) -> str:
        status, body = h.get_json(f"/api/stops/{stop}/arrivals")
        _expect(status == 200, f"HTTP {status}")
        _expect(body.get("simulated") is True, "board is not marked simulated")
        _expect(body.get("sim_ok") is True, "board says the simulator is stalled")
        _expect(len(body["arrivals"]) > 0, "no bus with a reading yet")
        return f"{len(body['arrivals'])} arrivals at {body['stop']['name']}"

    def fleet(h: Http) -> str:
        status, body = h.get_json(f"/api/fleet?trip={trip}")
        _expect(status != 401, "HTTP 401, set LEGA_OPERATOR_TOKEN to the server's token")
        _expect(status == 200, f"HTTP {status}")
        _expect(len(body["buses"]) > 0, f"no buses on {trip}")
        return f"{len(body['buses'])} buses on route {body['route']}"

    def stream(h: Http) -> str:
        board = h.first_event(f"/api/stops/{stop}/stream")
        _expect("arrivals" in board, "event has no arrivals")
        return "first event received"

    def pages(h: Http) -> str:
        for page in ("/halte.html", "/dashboard.html"):
            with urllib.request.urlopen(h.base + page, timeout=h.timeout) as r:
                _expect(r.status == 200, f"{page} HTTP {r.status}")
        return "bus stop screen and dashboard load"

    return [
        Check("health", health),
        Check("stops", stops),
        Check("arrivals", arrivals),
        Check("fleet", fleet),
        Check("stream", stream),
        Check("pages", pages),
    ]


def _attempt(c: Check, h: Http) -> tuple[bool, str]:
    try:
        return True, c.run(h)
    except (CheckFailed, OSError, KeyError, ValueError, TypeError, http.client.HTTPException) as e:
        return False, str(e) or type(e).__name__


def run(h: Http, stop: str, trip: str, out=print) -> bool:
    ok = True
    for c in checks(stop, trip):
        passed, detail = _attempt(c, h)
        ok &= passed
        out(f"{'PASS' if passed else 'FAIL'} {c.name}: {detail}")
    out("ALL PASS" if ok else "NOT READY")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base", nargs="?", default="http://localhost:8000")
    ap.add_argument(
        "--stop", default="G00034", help="platform the demo opens (default Bundaran HI)"
    )
    ap.add_argument("--trip", default="1-R07", help="route the dashboard opens")
    args = ap.parse_args()
    h = Http(args.base, token=os.getenv("LEGA_OPERATOR_TOKEN", ""))
    sys.exit(0 if run(h, args.stop, args.trip) else 1)


if __name__ == "__main__":
    main()
