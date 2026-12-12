"""Lega occupancy engine: bus-cabin CCTV frames -> crowding level per zone.

Pipeline (Lega proposal §4.2): head detection -> floor position (head-plane homography)
-> zone owned by that camera (no double counting) -> persons per m² -> level.
Seat occupancy and door counts are planned, not built.

    from lega_engine import HeadDetector, Profile, estimate
    det = HeadDetector()                    # champion weights, CPU
    heads = det.detect(cv2.imread("frame.jpg"))
"""

from .detect import DEFAULT_CONF, Head, HeadDetector
from .occupancy import LEVELS, Profile, estimate, estimate_burst

__version__ = "0.1.0"
__all__ = [
    "Head",
    "HeadDetector",
    "DEFAULT_CONF",
    "Profile",
    "estimate",
    "estimate_burst",
    "LEVELS",
    "__version__",
]
