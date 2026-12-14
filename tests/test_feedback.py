import io
import json

import pytest
from fastapi.testclient import TestClient

from lega import feedback
from lega.api import app
from lega.security import RateLimit

ANSWER = {"vehicle_id": "1-R07-044", "stop_id": "G00027", "level": "STANDING", "right": True}


@pytest.fixture
def log_lines(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(feedback.log.handlers[0], "stream", stream)
    return lambda: [json.loads(line) for line in stream.getvalue().splitlines()]


def test_answer_is_counted_and_logged_without_the_ip(log_lines):
    client = TestClient(app)
    before = client.get("/api/feedback").json()
    assert client.post("/api/feedback", json=ANSWER).status_code == 204
    assert client.post("/api/feedback", json=ANSWER | {"right": False}).status_code == 204
    after = client.get("/api/feedback").json()
    assert after == {"right": before["right"] + 1, "wrong": before["wrong"] + 1}
    lines = log_lines()
    assert [line["right"] for line in lines] == [True, False]
    assert lines[0].keys() == {"time", "vehicle_id", "stop_id", "level", "right"}


@pytest.mark.parametrize(
    "body",
    [
        ANSWER | {"level": "EMPTY"},
        ANSWER | {"right": "maybe"},
        ANSWER | {"comment": "free text"},
        ANSWER | {"vehicle_id": ""},
        ANSWER | {"stop_id": "x" * 65},
        {k: v for k, v in ANSWER.items() if k != "right"},
    ],
)
def test_only_a_yes_or_no_on_a_known_level_is_accepted(body):
    assert TestClient(app).post("/api/feedback", json=body).status_code == 422


def test_answers_are_rate_limited_per_ip(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, feedback.posts, RateLimit(2))
    client = TestClient(app)
    codes = [client.post("/api/feedback", json=ANSWER).status_code for _ in range(3)]
    assert codes == [204, 204, 429]
