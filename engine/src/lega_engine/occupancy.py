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

import cv2
import numpy as np

from .detect import Head

LEVELS = ["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]


def fit_homography(image_pts: list, floor_pts: list) -> np.ndarray:
    if len(image_pts) < 4 or len(image_pts) != len(floor_pts):
        raise ValueError("need at least 4 matching image/floor points")
    H, _ = cv2.findHomography(np.float32(image_pts), np.float32(floor_pts))
    if H is None:
        raise ValueError("points are degenerate (e.g. collinear); cannot fit homography")
    return H


def to_floor(H: np.ndarray, pts: list[tuple[float, float]]) -> np.ndarray:
    if not pts:
        return np.empty((0, 2), np.float32)
    return cv2.perspectiveTransform(np.float32(pts).reshape(-1, 1, 2), H).reshape(-1, 2)


def inside(polygon: list, point) -> bool:
    return cv2.pointPolygonTest(np.float32(polygon), (float(point[0]), float(point[1])), False) >= 0


@dataclass
class Profile:
    raw: dict
    homographies: dict[str, np.ndarray] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> "Profile":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        p = cls(raw)
        for name, cam in raw["cameras"].items():
            pts = cam["head_plane_points"]
            p.homographies[name] = fit_homography(pts["image"], pts["floor_m"])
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


def estimate(profile: Profile, heads_by_camera: dict[str, list[Head]]) -> dict:
    """Assign each head to a zone owned by its camera; return per-zone counts, density and level."""
    counts = {z: 0 for z in profile.zones}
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
                counts[zone] += 1

    zones = {}
    for z, cfg in profile.zones.items():
        area = cfg["standing_area_m2"]
        density = counts[z] / area
        zones[z] = {
            "group": cfg["group"],
            "heads": counts[z],
            "area_m2": area,
            "persons_per_m2": round(density, 2),
            "level": profile.level(density),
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
    return {
        "zones": zones,
        "groups": groups,
        "heads_per_camera": per_camera,
        "unowned_heads": unowned,
    }
