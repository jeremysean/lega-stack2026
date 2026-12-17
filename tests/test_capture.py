import dataclasses
import random
from datetime import datetime, timezone

import pytest

from lega.capture import CaptureWorker, ClipSource, FrameBankSource
from lega.framebank import BANK, FrameBank
from lega.models import Phase
from lega.registry import default_registry
from lega.sim import CORRIDOR_1, Corridor, StopEvent, load_config

START = datetime(2026, 12, 11, 7, 0, tzinfo=timezone.utc)


class CountingSource:
    """Each frame's bytes are the number of heads it shows, so the counter below is exact."""

    def __init__(self):
        self.asked: list[int] = []

    def grab(self, expected_heads: int) -> bytes:
        self.asked.append(expected_heads)
        return str(expected_heads).encode()


def exact_worker(source=None) -> CaptureWorker:
    return CaptureWorker(source or CountingSource(), lambda b: int(b), "fake@0", START)


def departure(model_id: str, women: int, mixed: int, phase: Phase = "departure") -> StopEvent:
    return StopEvent(
        phase=phase,
        vehicle=default_registry().vehicle("1-R07-001", model_id),
        trip_id="1-R07",
        stop_id="G00027",
        stop_sequence=3,
        women=women,
        mixed=mixed,
        trip_started_s=0,
        time_s=600,
    )


def test_departure_in_reading_out_no_file_written(no_file_writes):
    readings = []
    worker = exact_worker()
    corridor = Corridor(
        load_config(CORRIDOR_1), seed=2, on_departure=[lambda d: readings.append(worker.capture(d))]
    )
    corridor.run(3600)
    assert len(readings) > 50
    assert {r.tier for r in readings} == {"T2", "T3"}
    for r in readings:
        assert r.simulated
        assert r.trip_id == "1-R07"
        assert r.phase == "departure"
        assert r.model_version == "fake@0"


def test_each_stop_gives_an_arrival_and_a_departure_reading():
    readings = []
    worker = exact_worker()
    handler = [lambda d: readings.append(worker.capture(d))]
    corridor = Corridor(load_config(CORRIDOR_1), seed=2, on_arrival=handler, on_departure=handler)
    corridor.run(3600)
    visits: dict[tuple[str, int], list[str]] = {}
    for r in readings:
        visits.setdefault((r.vehicle_id, r.stop_sequence), []).append(r.phase)
    complete = [phases for phases in visits.values() if len(phases) == 2]
    assert len(complete) > 50
    assert all(phases == ["arrival", "departure"] for phases in complete)
    # The first stop has no arrival (the bus is new and empty). A bus still dwelling when the
    # run ends has its arrival but not yet its departure.
    for (_, seq), phases in visits.items():
        if len(phases) == 1:
            assert phases == (["departure"] if seq == 0 else ["arrival"])


def test_arrival_counts_riders_before_anyone_alights():
    events = []
    corridor = Corridor(
        load_config(CORRIDOR_1),
        seed=2,
        on_arrival=[events.append],
        on_departure=[events.append],
    )
    corridor.run(3600)
    last_departure = {}
    for e in events:
        key = (e.vehicle.vehicle_id, e.stop_sequence - 1)
        if e.phase == "arrival" and key in last_departure:
            prev = last_departure[key]
            assert (e.women, e.mixed) == (prev.women, prev.mixed)
            assert e.time_s > prev.time_s
        if e.phase == "departure":
            last_departure[(e.vehicle.vehicle_id, e.stop_sequence)] = e
    assert last_departure


def test_reading_keeps_the_event_phase():
    assert (
        exact_worker().capture(departure("zhongtong_lck6180gc", 3, 5, "arrival")).phase == "arrival"
    )


def test_t2_spreads_the_bus_over_its_cameras():
    source = CountingSource()
    r = exact_worker(source).capture(departure("zhongtong_lck6180gc", 20, 60))
    # older_articulated: 2 cameras, visibility 0.6, so each sees 24 of 80.
    assert source.asked == [24, 24]
    assert (r.tier, r.confidence, r.passengers, r.level, r.areas) == (
        "T2",
        "medium",
        80,
        "CROWDED",
        (),
    )
    assert r.measured_at == datetime(2026, 12, 11, 7, 10, tzinfo=timezone.utc)


def test_tier_without_cameras_is_refused():
    d = departure("zhongtong_lck6180gc", 20, 60)
    d = dataclasses.replace(d, vehicle=dataclasses.replace(d.vehicle, tier="T1"))
    with pytest.raises(ValueError, match="tier T1"):
        exact_worker().capture(d)


def test_t3_reads_each_area():
    source = CountingSource()
    r = exact_worker(source).capture(departure("skywell_njl6126bev", 20, 20))
    # new_single: 6 cameras at visibility 0.95, 1 on the women's area (15 of 65 places) and 5 on the mixed area.
    assert source.asked == [19, 4, 4, 4, 4, 3]
    women, mixed = r.areas
    assert (women.area, women.passengers, women.level) == ("women", 20, "FULL")
    assert (mixed.area, mixed.passengers, mixed.level) == ("mixed", 20, "SEATS_AVAILABLE")
    assert (r.passengers, r.confidence, r.profile_version) == (40, "high", "example_new_single")


def test_engine_undercount_lowers_the_level():
    worker = CaptureWorker(CountingSource(), lambda b: int(b) - 5, "fake@0", START)
    r = worker.capture(departure("mb_oh1626", 10, 40))  # SB 65: 50 passengers is CROWDED
    assert (r.passengers, r.level) == (40, "STANDING")


def test_frame_bank_source_reads_a_frame_near_the_expected_count(tmp_path):
    images = tmp_path / "img"
    images.mkdir()
    for n in (3, 12, 30):
        (images / f"{n}.jpg").write_bytes(str(n).encode())
    bank = FrameBank(
        {"image_dir": "img", "frames": [{"file": f"{n}.jpg", "heads": n} for n in (3, 12, 30)]},
        tmp_path,
    )
    source = FrameBankSource(bank, random.Random(0))
    assert source.grab(10) == b"12"
    assert source.grab(99) == b"30"


def test_real_engine_on_the_frame_bank():
    pytest.importorskip("ultralytics")
    pytest.importorskip("lega_engine")
    bank = FrameBank.load(BANK)
    if not (bank.image_dir / bank.frames[0].file).exists():
        pytest.skip("frame bank images are not downloaded")
    from lega.capture import engine_counter

    count, version = engine_counter()
    worker = CaptureWorker(FrameBankSource(bank, random.Random(0)), count, version, START)
    r = worker.capture(departure("zhongtong_lck6180gc", 20, 60))
    assert r.model_version.startswith("lega_bus_best.pt@")
    assert 50 <= r.passengers <= 110


def write_clip(path, seconds: int, fps: int = 10):
    """Each second of the clip is one flat grey level: 20 x the second, so a frame tells its time."""
    import cv2
    import numpy as np

    video = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (64, 48))
    for i in range(seconds * fps):
        video.write(np.full((48, 64, 3), 20 * (i // fps), np.uint8))
    video.release()


def second_of(jpeg: bytes) -> int:
    import cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_GRAYSCALE)
    return round(float(image.mean()) / 20)


def test_clip_source_grabs_after_the_settle_time(tmp_path):
    clip = tmp_path / "bus.avi"
    write_clip(clip, 12)
    source = ClipSource(clip, [0.5, 2.5])
    assert [second_of(source.grab(0)) for _ in range(3)] == [8, 10, 8]


def test_the_api_grabs_from_the_clip_in_the_environment(tmp_path, monkeypatch):
    from lega import api

    clip = tmp_path / "bus.avi"
    write_clip(clip, 12)
    monkeypatch.setattr(api, "CLIP", str(clip))
    monkeypatch.setenv("LEGA_DOOR_CLOSE", "0.5,2.5")
    source = api._frame_source()
    assert isinstance(source, ClipSource)
    assert [second_of(source.grab(0)) for _ in range(3)] == [8, 10, 8]


def test_clip_source_rejects_a_door_close_too_late(tmp_path):
    clip = tmp_path / "bus.avi"
    write_clip(clip, 12)
    with pytest.raises(ValueError, match="past the clip end"):
        ClipSource(clip, [5])


def test_departure_from_a_clip_gives_a_reading(tmp_path):
    clip = tmp_path / "bus.avi"
    write_clip(clip, 12)
    worker = CaptureWorker(ClipSource(clip, [1]), second_of, "fake@0", START)
    r = worker.capture(departure("skywell_njl6126bev", 20, 20))
    assert r.phase == "departure" and r.passengers > 0


def test_no_capture_at_the_last_stop_of_a_regular_trip():
    cfg = load_config(CORRIDOR_1)
    stops = []
    record = [lambda d: stops.append(d.stop_id)]
    Corridor(cfg, seed=2, on_arrival=record, on_departure=record).run(7200)
    assert stops
    if not cfg.get("loop", False):
        assert cfg["stops"][-1]["id"] not in stops


@pytest.mark.parametrize(
    ("phase", "next_event"), [("arrival", (0, "departure")), ("departure", (1, "arrival"))]
)
def test_a_failing_handler_leaves_the_corridor_running(phase, next_event):
    seen: list[tuple[str, int, str]] = []
    failed: list[tuple[StopEvent, int]] = []

    def flaky(e: StopEvent) -> None:
        if not failed and e.stop_sequence > 0:
            failed.append((e, len(seen)))
            raise RuntimeError("camera down")

    record = [lambda e: seen.append((e.vehicle.vehicle_id, e.stop_sequence, e.phase))]
    hooks = {"on_arrival": record, "on_departure": record}
    hooks["on_" + phase] = [flaky, *record]
    corridor = Corridor(load_config(CORRIDOR_1), seed=2, **hooks)
    with pytest.raises(RuntimeError):
        corridor.run(3600)
    corridor.run(600)
    bad, at = failed[0]
    # The bus carries on from the failed event: no stop skipped, no event repeated.
    later = [(seq, ph) for bus, seq, ph in seen[at:] if bus == bad.vehicle.vehicle_id]
    offset, ph = next_event
    assert later[0] == (bad.stop_sequence + offset, ph)
