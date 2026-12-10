"""Coverage per zone for each layout, a top-view map per layout, and a sensitivity sweep.

Usage:
    python benchmarks/coverage_map.py --curve benchmarks/results/2026-12-11_recall_by_size_xiamenbus_test.json \
        --out benchmarks/results/2026-12-11_coverage.json --maps docs/coverage
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from lega_engine.coverage import Layout, RecallCurve, draw_map, zone_coverage

LAYOUTS = Path(__file__).resolve().parents[1] / "layouts"
# Each knob moves alone, the others stay at the layout's assumed mount.
SWEEP = {"z": [2.0, 2.4], "pitch_deg": [20, 40], "hfov_deg": [85, 115], "dx": [-0.5, 0.5]}
# A design choice, not an uncertainty: run the detector at a larger input size.
OPTIONS = {"imgsz": [1280]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--curve", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--maps", type=Path)
    args = ap.parse_args()

    curve = RecallCurve.load(args.curve)
    result = {"curve": args.curve.name, "sweep": SWEEP, "layouts": {}}
    for path in sorted(LAYOUTS.glob("*.json")):
        layout = Layout.load(path)
        base = zone_coverage(layout, curve)
        runs = [
            zone_coverage(Layout.load(path, **{knob: value}), curve)
            for knob, values in SWEEP.items()
            for value in values
        ]
        band = {
            zone: [min(r[zone]["all"] for r in runs), max(r[zone]["all"] for r in runs)]
            for zone in layout.zones
        }
        options = {
            f"{knob}={value}": {
                z: r["all"]
                for z, r in zone_coverage(Layout.load(path, **{knob: value}), curve).items()
            }
            for knob, values in OPTIONS.items()
            for value in values
        }
        result["layouts"][layout.name] = {
            "coverage": base,
            "sensitivity_range": band,
            "options": options,
        }
        if args.maps:
            args.maps.mkdir(parents=True, exist_ok=True)
            draw_map(layout, curve, args.maps / f"{layout.name}.png")
        print(layout.name)
        for zone, row in base.items():
            lo, hi = band[zone]
            print(
                f"  {zone:12} all {row['all']:.2f}  seat {row['seat']}  standing {row['standing']}"
                f"  blind {row['blind_share']:.2f}  range {lo:.2f}-{hi:.2f}"
                f"  imgsz1280 {options['imgsz=1280'][zone]:.2f}"
            )
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
