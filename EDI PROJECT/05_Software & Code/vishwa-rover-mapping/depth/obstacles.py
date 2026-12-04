"""Phase 9.1 - wide obstacle view: which DIRECTIONS in front of the rover are blocked?

The ultrasonic sees a thin 15 deg cone; the cameras see ~70 deg. From one depth picture we take
the points that stand up from the floor (6 cm .. 50 cm high = would hit the rover) and, for every
5 deg slice of directions, the nearest one. The explorer can steer to the most open slice.
The ultrasonic stays the last safety layer (it also sees glass, which stereo can't).
"""
from __future__ import annotations

import numpy as np


def blocked_directions(pts_rover: np.ndarray, sector_deg: float = 5.0, fov_deg: float = 70.0,
                       floor_m: float = 0.06, top_m: float = 0.5, max_m: float = 3.0, min_points: int = 15) -> list[dict]:
    """[{angle_deg (+ = left), nearest_m or None}] from left to right."""
    p = np.asarray(pts_rover, float)
    p = p[(p[:, 2] > floor_m) & (p[:, 2] < top_m) & (p[:, 0] > 0.05)]
    ang = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
    dist = np.hypot(p[:, 0], p[:, 1])
    out = []
    for a in np.arange(fov_deg / 2 - sector_deg / 2, -fov_deg / 2, -sector_deg):
        m = (np.abs(ang - a) <= sector_deg / 2) & (dist <= max_m)
        near = float(np.percentile(dist[m], 5)) if m.sum() >= min_points else None
        out.append({"angle_deg": float(a), "nearest_m": near})
    return out


def best_heading(sectors: list[dict], clear_m: float = 1.0) -> float | None:
    """Most open direction (deg, + = left), preferring straight ahead; None = everything blocked."""
    def room(s):
        return s["nearest_m"] if s["nearest_m"] is not None else 99.0
    ok = [s for s in sectors if room(s) >= clear_m]
    if not ok:
        return None
    return min(ok, key=lambda s: (abs(s["angle_deg"]) / 10 - min(room(s), 3.0)))["angle_deg"]
