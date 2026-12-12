"""Turn head detections from one or more cabin cameras into a crowding level per zone.

Camera profile (JSON, one per bus model; see profiles/):
  zones:   floor polygons in metres (x = along the bus from the front, y = across), with standing area
  cameras: per camera, >=4 image<->floor point pairs on the plane at head height, and the zones it owns
  levels:  density thresholds (persons per m2) -> level. PLACEHOLDER until Lega proposal reference [11].
Only counts leave this module; frames are never stored.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .coverage import Layout, RecallCurve, SeatsFirst, tj_level
from .detect import Head

LEVELS = ["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]


def fit_homography(image_pts: list, floor_pts: list) -> np.ndarray:
    if len(image_pts) < 4 or len(image_pts) != len(floor_pts):
        raise ValueError("need at least 4 matching image/floor points")
    H, _ = cv2.findHomography(np.asarray(image_pts, np.float32), np.asarray(floor_pts, np.float32))
    if H is None:
        raise ValueError("points are degenerate (e.g. collinear); cannot fit homography")
    return H


def to_floor(H: np.ndarray, pts: list[tuple[float, float]]) -> np.ndarray:
    if not pts:
        return np.empty((0, 2), np.float32)
    return cv2.perspectiveTransform(np.asarray(pts, np.float32).reshape(-1, 1, 2), H).reshape(-1, 2)


def inside(polygon: list, point) -> bool:
    return (
        cv2.pointPolygonTest(
            np.asarray(polygon, np.float32), (float(point[0]), float(point[1])), False
        )
        >= 0
    )


@dataclass
class Profile:
    raw: dict
    homographies: dict[str, np.ndarray] = field(default_factory=dict)
    seats_first: SeatsFirst | None = None
    x_offset_m: float = 0.0  # profile floor x plus this = coverage layout x

    @classmethod
    def load(cls, path: str | Path) -> Profile:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        p = cls(raw)
        for name, cam in raw["cameras"].items():
            pts = cam["head_plane_points"]
            p.homographies[name] = fit_homography(pts["image"], pts["floor_m"])
        if "coverage" in raw:
            cfg, base = raw["coverage"], Path(path).parent
            layout = Layout.load(base / cfg["layout"])
            missing = set(raw["zones"]) - set(layout.zones)
            if missing:
                raise ValueError(f"zones not in layout {layout.name}: {sorted(missing)}")
            p.seats_first = SeatsFirst(layout, RecallCurve.load(base / cfg["recall_curve"]))
            p.x_offset_m = cfg.get("x_offset_m", 0.0)
        return p

    @property
    def zones(self) -> dict:
        return self.raw["zones"]

    def level(self, density: float) -> str:
        t = self.raw["levels_persons_per_m2"]
        for name in ("SEATS_AVAILABLE", "STANDING", "CROWDED"):
            if density <= t[name]:
                return name
        return "FULL"


def _zone_rows(profile: Profile, heads_by_camera: dict[str, list[Head]]) -> tuple[dict, dict, int]:
    points: dict[str, list] = {z: [] for z in profile.zones}
    unowned = 0
    per_camera = {}
    for cam_name, heads in heads_by_camera.items():
        cam = profile.raw["cameras"][cam_name]
        floor = to_floor(profile.homographies[cam_name], [h.center for h in heads])
        per_camera[cam_name] = len(heads)
        for pt in floor:
            zone = next((z for z in cam["owns"] if inside(profile.zones[z]["polygon_m"], pt)), None)
            if zone is None:
                unowned += 1  # outside this camera's floor: counted by another camera, or noise
            else:
                points[zone].append(pt)

    rows = {}
    for z, pts in points.items():
        row: dict[str, Any] = {"heads": len(pts)}
        if profile.seats_first:
            xy = np.reshape(pts, (-1, 2)) + [profile.x_offset_m, 0.0]
            e = profile.seats_first.zone_estimate(z, xy)
            row |= {
                "passengers": e.passengers,
                "seated": e.seated,
                "standing": e.standing,
                "seats_full": e.seats_full,
            }
        rows[z] = row
    return rows, per_camera, unowned


def _finish(profile: Profile, rows: dict) -> tuple[dict, dict]:
    if profile.seats_first:
        return _finish_tj(profile, rows)
    zones = {}
    for z, cfg in profile.zones.items():
        heads, area = rows[z]["heads"], cfg["standing_area_m2"]
        zones[z] = {
            "group": cfg["group"],
            "heads": heads,
            "area_m2": area,
            "persons_per_m2": round(heads / area, 2),
            "level": profile.level(heads / area),
        }
    # Combine zones of the same group (e.g. two mixed zones seen by front and rear cameras).
    groups: dict[str, dict] = {}
    for z in zones.values():
        g = groups.setdefault(z["group"], {"heads": 0, "area_m2": 0.0})
        g["heads"] += z["heads"]
        g["area_m2"] += z["area_m2"]
    for g in groups.values():
        g["persons_per_m2"] = round(g["heads"] / g["area_m2"], 2)
        g["level"] = profile.level(g["persons_per_m2"])
    return zones, groups


def _finish_tj(profile: Profile, rows: dict) -> tuple[dict, dict]:
    """Levels from each zone's share of the TJ seats, hand grips and capacity of its bus type."""
    assert profile.seats_first is not None, "TJ levels need a coverage block"
    geo = profile.seats_first.zones
    totals: dict[str, dict] = {}
    for z, cfg in profile.zones.items():
        g = totals.setdefault(
            cfg["group"],
            {"heads": 0, "passengers": 0.0, "seats": 0.0, "hand_grips": 0.0, "capacity": 0.0},
        )
        g["heads"] += rows[z]["heads"]
        g["passengers"] += rows[z]["passengers"]
        for k in ("seats", "hand_grips", "capacity"):
            g[k] += getattr(geo[z], k)
        g["seats_full"] = g.get("seats_full", True) and rows[z]["seats_full"]

    def out(r: dict, seats: float, grips: float, cap: float, full: bool) -> dict:
        return {
            "heads": r["heads"],
            "passengers": round(r["passengers"], 1),
            "capacity": round(cap, 1),
            "load_factor": round(r["passengers"] / cap, 2),
            "seats_full": full,
            "level": tj_level(r["passengers"], seats, grips, cap, full),
        }

    zones = {}
    for z, cfg in profile.zones.items():
        r, zg = rows[z], geo[z]
        zones[z] = {"group": cfg["group"]} | out(
            r, zg.seats, zg.hand_grips, zg.capacity, r["seats_full"]
        )
        zones[z] |= {"seated": round(r["seated"], 1), "standing": round(r["standing"], 1)}
    groups = {
        name: out(g, g["seats"], g["hand_grips"], g["capacity"], g["seats_full"])
        for name, g in totals.items()
    }
    return zones, groups


def estimate(profile: Profile, heads_by_camera: dict[str, list[Head]]) -> dict:
    """Assign each head to a zone owned by its camera; return per-zone counts, density and level."""
    return estimate_burst(profile, [heads_by_camera])


def estimate_burst(profile: Profile, frames: list[dict[str, list[Head]]]) -> dict:
    """One reading from frame sets taken moments apart: median count per zone, seats full by majority."""
    if not frames:
        raise ValueError("need at least one frame set")
    runs = [_zone_rows(profile, f) for f in frames]
    rows = {}
    for z in profile.zones:
        per_frame = [r[0][z] for r in runs]
        row = {
            k: float(np.median([f[k] for f in per_frame]))
            for k in per_frame[0]
            if k != "seats_full"
        }
        row["heads"] = round(row["heads"])
        if profile.seats_first:
            row["seats_full"] = sum(f["seats_full"] for f in per_frame) > len(per_frame) / 2
        rows[z] = row
    zones, groups = _finish(profile, rows)
    return {
        "zones": zones,
        "groups": groups,
        "frames": len(frames),
        "heads_per_camera": {
            c: round(float(np.median([r[1].get(c, 0) for r in runs]))) for c in runs[0][1]
        },
        "unowned_heads": round(float(np.median([r[2] for r in runs]))),
    }
