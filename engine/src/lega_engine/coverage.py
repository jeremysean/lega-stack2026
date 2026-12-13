"""Camera coverage of a bus cabin: the expected share of passengers each zone's cameras count.

A layout is a top view of the passenger area: zones along the bus, seat strips
along the walls, doors, and ceiling cameras with an assumed mount. Each floor
cell is projected into every camera that owns its zone. The head size in the
image gives a detection chance from a recall curve measured on real bus CCTV,
which already includes the occlusion by seat backs, poles and other passengers
in those frames. A cell's chance is its best camera's chance.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HEAD_M = 0.22
HEAD_Z = {"seat": 1.15, "standing": 1.6}
SEAT_DEPTH_M = 0.85
# XiamenBus test heads start at about 24 px at the detector input. Below that
# the curve is extrapolated to zero at 8 px, an assumption, not a measurement.
FADE_TO_ZERO_PX = 8.0


@dataclass(frozen=True)
class Camera:
    name: str
    x: float
    y: float
    z: float
    yaw_deg: float
    pitch_deg: float
    hfov_deg: float
    image: tuple[int, int]
    owns: tuple[str, ...]
    imgsz: int = 640

    def _axes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        yaw, pitch = math.radians(self.yaw_deg), math.radians(self.pitch_deg)
        f = np.array(
            [math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)]
        )
        r = np.cross(f, [0.0, 0.0, 1.0])
        r /= np.linalg.norm(r)
        return f, r, np.cross(r, f)

    def project(self, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Pixel (u, v), head height in pixels at the detector input, and an in-view flag, for (n, 3) points."""
        f, r, up = self._axes()
        w, h = self.image
        fpx = (w / 2) / math.tan(math.radians(self.hfov_deg) / 2)
        rel = pts - np.array([self.x, self.y, self.z])
        depth = rel @ f
        safe = np.where(depth > 0.3, depth, np.inf)
        u = w / 2 + fpx * (rel @ r) / safe
        v = h / 2 - fpx * (rel @ up) / safe
        head_px = fpx * HEAD_M / safe * self.imgsz / max(w, h)
        seen = (depth > 0.3) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        return np.stack([u, v], 1), head_px, seen


class RecallCurve:
    def __init__(self, bins: list[dict]):
        rows = [b for b in bins if b["recall"] is not None and b["heads"] >= 50]
        mids = [(b["from"] + b["to"]) / 2 for b in rows]
        self.x = np.array([FADE_TO_ZERO_PX, rows[0]["from"], *mids])
        self.y = np.array([0.0, rows[0]["recall"], *[b["recall"] for b in rows]])

    @classmethod
    def load(cls, path: str | Path) -> RecallCurve:
        return cls(json.loads(Path(path).read_text(encoding="utf-8"))["by_input_px"])

    def __call__(self, head_px: np.ndarray) -> np.ndarray:
        return np.interp(head_px, self.x, self.y, left=0.0, right=self.y[-1])


@dataclass
class Layout:
    name: str
    length_m: float
    width_m: float
    area_x: tuple[float, float]
    zones: dict[str, tuple[float, float]]
    doors: list[tuple[float, float, str]]
    cameras: list[Camera]
    tj: dict  # TJ bus type with its seats, hand grips and capacity
    source: str

    @classmethod
    def load(cls, path: str | Path, **mount) -> Layout:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        m = {**d["mount"], **mount}
        cams = [
            Camera(
                name=c["name"],
                x=c["x"] + m.get("dx", 0.0),
                y=c.get("y", d["width_m"] / 2),
                z=m["z"],
                yaw_deg=c["yaw_deg"],
                pitch_deg=m["pitch_deg"],
                hfov_deg=m["hfov_deg"],
                image=tuple(m["image"]),
                owns=tuple(c["owns"]),
                imgsz=m.get("imgsz", 640),
            )
            for c in d["cameras"]
        ]
        return cls(
            name=d["name"],
            length_m=d["length_m"],
            width_m=d["width_m"],
            area_x=tuple(d["area_x"]),
            zones={k: tuple(v) for k, v in d["zones"].items()},
            doors=[(a, b, s) for a, b, s in d["doors"]],
            cameras=cams,
            tj=d["tj"],
            source=d["source"],
        )

    def cells(self, step: float = 0.1) -> dict[str, np.ndarray]:
        xs = np.arange(self.area_x[0] + step / 2, self.area_x[1], step)
        ys = np.arange(step / 2, self.width_m, step)
        gx, gy = np.meshgrid(xs, ys)
        x, y = gx.ravel(), gy.ravel()
        wall = (y < SEAT_DEPTH_M) | (y > self.width_m - SEAT_DEPTH_M)
        right = y > self.width_m / 2
        in_door = np.zeros_like(x, bool)
        for a, b, side in self.doors:
            on_side = right if side == "R" else ~right
            in_door |= (x >= a) & (x < b) & on_side
        kind = np.where(wall & ~in_door, "seat", "standing")
        zone = np.full(x.shape, "", object)
        for z, (a, b) in self.zones.items():
            zone[(x >= a) & (x < b)] = z
        return {"x": x, "y": y, "kind": kind, "zone": zone}


def cell_chance(layout: Layout, curve: RecallCurve, step: float = 0.1) -> dict[str, np.ndarray]:
    c = layout.cells(step)
    z = np.array([HEAD_Z[k] for k in c["kind"]])
    pts = np.stack([c["x"], c["y"], z], 1)
    best = np.zeros(len(z))
    for cam in layout.cameras:
        _, head_px, seen = cam.project(pts)
        owned = np.isin(c["zone"], cam.owns)
        best = np.maximum(best, np.where(seen & owned, curve(head_px), 0.0))
    return {**c, "p": best}


def zone_coverage(layout: Layout, curve: RecallCurve, step: float = 0.1) -> dict[str, dict]:
    c = cell_chance(layout, curve, step)
    out = {}
    for zone in layout.zones:
        sel = c["zone"] == zone
        row: dict[str, float | None] = {"all": float(c["p"][sel].mean())}
        for kind in ("seat", "standing"):
            k = sel & (c["kind"] == kind)
            row[kind] = float(c["p"][k].mean()) if k.any() else None
        row["blind_share"] = float((c["p"][sel] == 0).mean())
        out[zone] = {k: (round(v, 3) if v is not None else None) for k, v in row.items()}
    return out


def draw_map(layout: Layout, curve: RecallCurve, path: str | Path, px_per_m: int = 60) -> None:
    import cv2

    step = 1 / px_per_m * 3
    c = cell_chance(layout, curve, step)
    pad, w, h = 40, int(layout.length_m * px_per_m), int(layout.width_m * px_per_m)
    img = np.full((h + 2 * pad + 40, w + 2 * pad, 3), 255, np.uint8)
    lo, hi = np.array([235, 235, 235]), np.array([150, 90, 20])  # BGR: pale grey to deep blue
    for x, y, p in zip(c["x"], c["y"], c["p"], strict=True):
        col = lo + (hi - lo) * p if p > 0 else np.array([60, 60, 200])
        x0, y0 = int(pad + (x - step / 2) * px_per_m), int(pad + (y - step / 2) * px_per_m)
        cv2.rectangle(img, (x0, y0), (x0 + 3, y0 + 3), col.tolist(), -1)
    cv2.rectangle(img, (pad, pad), (pad + w, pad + h), (40, 40, 40), 2)
    for a, b, side in layout.doors:
        yy = pad + h if side == "R" else pad
        cv2.line(
            img, (pad + int(a * px_per_m), yy), (pad + int(b * px_per_m), yy), (36, 165, 245), 6
        )
    for zone, (a, _) in layout.zones.items():
        xx = pad + int(a * px_per_m)
        cv2.line(img, (xx, pad), (xx, pad + h), (40, 40, 40), 1)
        cv2.putText(img, zone, (xx + 4, pad + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 40), 1)
    for cam in layout.cameras:
        cx, cy = pad + int(cam.x * px_per_m), pad + int(cam.y * px_per_m)
        dx = int(18 * math.cos(math.radians(cam.yaw_deg)))
        cv2.circle(img, (cx, cy), 7, (0, 0, 0), -1)
        cv2.arrowedLine(img, (cx, cy), (cx + dx, cy), (0, 0, 0), 2, tipLength=0.5)
    legend = "dark blue = counted almost always, pale = rarely, red = no camera sees it. Front on the left."
    cv2.putText(img, legend, (pad, pad + h + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 40), 1)
    cv2.imwrite(str(path), img)


# Seats fill first. Passengers sit before they stand, so once the heads near a
# camera outnumber the seats near it, every seat in that zone is taken and the
# rest are standing. The near standing density then stands in for the floor the
# camera sees poorly or not at all. Each zone is decided alone, so standing in
# a mixed zone never marks the women's area full.
NEAR_P = 0.85  # a cell is "near" when the detector finds at least 85% of heads there
MIN_NEAR_SEATS = 2.0  # fewer near seats than this and the rule has nothing to stand on


@dataclass(frozen=True)
class ZoneGeometry:
    seats: float
    hand_grips: float
    capacity: float
    standing_m2: float
    near_seats: float
    near_standing_m2: float
    near_p: float  # mean detection chance over the near cells
    coverage: float  # mean detection chance over the whole zone


@dataclass(frozen=True)
class ZoneEstimate:
    zone: str
    heads: int
    near_heads: int
    passengers: float
    seated: float
    standing: float
    seats_full: bool
    method: str  # "seats_full" or "visibility"


class SeatsFirst:
    """Per-zone passenger estimate from head positions on the floor, with the seats-fill-first rule."""

    def __init__(self, layout: Layout, curve: RecallCurve, step: float = 0.1):
        self.layout, self.step = layout, step
        c = cell_chance(layout, curve, step)
        self._near = c["p"] >= NEAR_P
        self._nx = len(np.arange(layout.area_x[0] + step / 2, layout.area_x[1], step))
        self._ny = len(np.arange(step / 2, layout.width_m, step))
        cell_m2 = step * step
        # TJ gives seats, hand grips and capacity per bus. Each zone gets the share
        # that matches its share of the seat strips and of the standing floor.
        tj = layout.tj
        is_seat, is_stand = c["kind"] == "seat", c["kind"] == "standing"
        seats_per_cell = tj["seats"] / is_seat.sum()
        stand_per_cell = (tj["capacity"] - tj["seats"]) / is_stand.sum()
        grips_per_cell = tj["hand_grips"] / is_stand.sum()
        self.zones: dict[str, ZoneGeometry] = {}
        for zone in layout.zones:
            sel = c["zone"] == zone
            seat, stand = sel & is_seat, sel & is_stand
            near = sel & self._near
            self.zones[zone] = ZoneGeometry(
                seats=float(seat.sum() * seats_per_cell),
                hand_grips=float(stand.sum() * grips_per_cell),
                capacity=float(seat.sum() * seats_per_cell + stand.sum() * stand_per_cell),
                standing_m2=stand.sum() * cell_m2,
                near_seats=float((near & seat).sum() * seats_per_cell),
                near_standing_m2=(near & stand).sum() * cell_m2,
                near_p=float(c["p"][near].mean()) if near.any() else 0.0,
                coverage=float(c["p"][sel].mean()),
            )

    def _zone_of(self, x: float) -> str | None:
        return next((z for z, (a, b) in self.layout.zones.items() if a <= x < b), None)

    def _is_near(self, x: float, y: float) -> bool:
        ix = int((x - self.layout.area_x[0]) // self.step)
        iy = int(y // self.step)
        if not (0 <= ix < self._nx and 0 <= iy < self._ny):
            return False
        return bool(self._near[iy * self._nx + ix])

    def estimate(self, heads_xy: np.ndarray | list) -> dict[str, ZoneEstimate]:
        """Heads as (n, 2) floor points in metres, x from the front, y across. Points outside the area are dropped."""
        pts = np.asarray(heads_xy, float).reshape(-1, 2)
        by_zone: dict[str, list] = {z: [] for z in self.layout.zones}
        for x, y in pts:
            zone = self._zone_of(x)
            if zone is not None and 0 <= y < self.layout.width_m:
                by_zone[zone].append((x, y))
        return {z: self.zone_estimate(z, p) for z, p in by_zone.items()}

    def zone_estimate(self, zone: str, heads_xy: np.ndarray | list) -> ZoneEstimate:
        """Estimate for heads already assigned to `zone`, as (n, 2) floor points in metres."""
        pts = np.asarray(heads_xy, float).reshape(-1, 2)
        near = sum(self._is_near(x, y) for x, y in pts)
        return self._zone(zone, len(pts), near)

    def _zone(self, zone: str, heads: int, near_heads: int) -> ZoneEstimate:
        g = self.zones[zone]
        near_people = near_heads / g.near_p if g.near_p else 0.0
        if g.near_seats >= MIN_NEAR_SEATS and near_people > g.near_seats:
            density = (
                (near_people - g.near_seats) / g.near_standing_m2 if g.near_standing_m2 else 0.0
            )
            standing = density * g.standing_m2
            return ZoneEstimate(
                zone, heads, near_heads, g.seats + standing, g.seats, standing, True, "seats_full"
            )
        people = heads / g.coverage if g.coverage else 0.0
        seated = min(people, g.seats)
        full = g.seats > 0 and people >= g.seats
        return ZoneEstimate(
            zone, heads, near_heads, people, seated, people - seated, full, "visibility"
        )


def tj_level(
    passengers: float, seats: float, hand_grips: float, capacity: float, seats_full: bool
) -> str:
    """Level by the TJ capacity rule of data/levels.json, for a zone's or group's share of the bus."""
    if passengers < seats and not seats_full:
        return "SEATS_AVAILABLE"
    # Half the hand grips taken is our own cutoff. TJ gave no figure for it.
    if passengers < seats + hand_grips / 2:
        return "STANDING"
    return "CROWDED" if passengers < capacity else "FULL"
