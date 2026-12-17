import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from lega import api, push
from lega.sim import load_network

# Made for this test only.
KEY = base64.urlsafe_b64encode(bytes(range(1, 33))).rstrip(b"=").decode()
STOP, TRIP = "P00017", "1-R07"


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def subscription(endpoint="https://fcm.googleapis.com/fcm/send/abc"):
    point = (
        ec.generate_private_key(ec.SECP256R1())
        .public_key()
        .public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    )
    return {"endpoint": endpoint, "keys": {"p256dh": b64(point), "auth": b64(bytes(16))}}


@pytest.fixture
def on(monkeypatch):
    """Push turned on, over a fresh network with buses on the road."""
    network = load_network(seed=7)
    network.run(3600)
    monkeypatch.setattr(push, "PRIVATE_KEY", KEY)
    monkeypatch.setattr(push, "network", network)
    push.waiting.clear()
    yield network
    push.waiting.clear()


def stop_on_the_way(network) -> str:
    """A stop a few along corridor 1, so buses can be more than 2 stops away from it."""
    return network.corridor(TRIP).stops[8]["id"]


def post(stop, **changes):
    body = {"subscription": subscription(), "stop_id": stop, "trip_id": TRIP} | changes
    return TestClient(api.app).post("/api/push/subscribe", json=body)


def test_push_is_off_without_a_key(monkeypatch):
    monkeypatch.setattr(push, "PRIVATE_KEY", "")
    assert TestClient(api.app).get("/api/push/key").status_code == 404
    assert post(STOP).status_code == 404


def test_the_server_only_posts_to_known_push_services(on):
    for endpoint in (
        "http://fcm.googleapis.com/x",
        "https://localhost/x",
        "https://169.254.169.254/latest",
        "https://fcm.googleapis.com.evil.example/x",
    ):
        res = post(stop_on_the_way(on), subscription=subscription(endpoint))
        assert res.status_code == 422, endpoint
    assert not push.waiting
    assert post("nope").status_code == 404


def test_one_notification_for_the_next_bus_to_come_close(on):
    stop = stop_on_the_way(on)
    assert post(stop).status_code == 204
    passed = next(iter(push.waiting.values())).passed
    ready = []
    for _ in range(600):
        on.run(5)
        ready += push.due()
    assert len(ready) == 1
    bus = ready[0][1]
    assert bus["stops_away"] <= 2 and bus["bus_id"] not in passed
    assert not push.waiting
    assert "Simulated data" in push.message(*ready[0])["body"]


def test_a_request_expires(on):
    assert post(stop_on_the_way(on)).status_code == 204
    w = next(iter(push.waiting.values()))
    w.passed |= {b.bus_id for c in on.corridors for b in c.buses}
    assert push.due(now=w.until + 1) == []
    assert not push.waiting


def test_the_message_is_encrypted_and_signed_for_the_push_service(on, monkeypatch):
    sent = {}

    class Accepted:
        status_code, text = 201, ""

    def fake_post(url, data=None, headers=None, **_):
        sent.update(url=url, data=data, headers=headers)
        return Accepted()

    monkeypatch.setattr("pywebpush.requests.post", fake_post)
    body = {"subscription": subscription(), "stop_id": STOP, "trip_id": TRIP}
    bus = {"bus_id": "1-R07-001", "route": "1", "direction": "Toward Kota", "stops_away": 2}
    push.deliver([(push.Request(**body), bus | {"levels": {"bus": "STANDING"}})])
    assert sent["url"] == body["subscription"]["endpoint"]
    assert sent["headers"]["authorization"].startswith("vapid ")
    assert b"Standing" not in sent["data"]
    assert len(push.public_key(KEY)) == 87
    assert json.dumps(sent["headers"])
