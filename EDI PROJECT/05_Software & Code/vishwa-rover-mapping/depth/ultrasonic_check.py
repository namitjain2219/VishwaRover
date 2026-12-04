"""Phase 6.5 - stereo vs ultrasonic: do the two "eyes" agree on what is straight ahead?

The HC-SR04 sends a ~15 deg cone forward and reports the NEAREST echo. So we take the stereo
points that fall inside the same cone (seen from the sensor's spot on the rover) and use their
near end (10th percentile, not the minimum - one bad pixel shouldn't decide).

  agree         -> trust goes up (trust.py ultra check)
  same % off    -> scale error in calibration (baseline) - shows up over many frames
  stereo blank, ultrasonic close -> glass / plain wall (innovation 12.8)
"""
from __future__ import annotations

import numpy as np


def stereo_ahead_cm(pts_rover: np.ndarray, sensor_forward_m: float = 0.12, sensor_height_m: float = 0.10,
                    half_angle_deg: float = 7.5, max_m: float = 4.0, floor_m: float = 0.04) -> float | None:
    """Nearest stereo distance (cm) inside the ultrasonic cone. pts_rover: (N,3) in the ROVER frame."""
    if pts_rover is None or len(pts_rover) == 0:
        return None
    rel = pts_rover - np.array([sensor_forward_m, 0.0, sensor_height_m])
    fwd = rel[:, 0]
    ok = (fwd > 0.02) & (pts_rover[:, 2] > floor_m)   # the cone's lower edge reaches the floor ~0.8 m out:
                                                       # floor is not an obstacle the sensor would report
    lim = np.tan(np.radians(half_angle_deg))
    ok &= (np.abs(rel[:, 1]) <= fwd * lim) & (np.abs(rel[:, 2]) <= fwd * lim) & (fwd <= max_m)
    if ok.sum() < 20:
        return None
    return float(np.percentile(fwd[ok], 10) * 100)


def compare(stereo_cm: float | None, ultrasonic_cm: float | None, max_valid_cm: float = 400) -> dict:
    """Difference in cm (stereo - ultrasonic); None when either can't say."""
    if stereo_cm is None or ultrasonic_cm is None or not (2 < ultrasonic_cm < max_valid_cm):
        return {"stereo_cm": stereo_cm, "ultrasonic_cm": ultrasonic_cm, "diff_cm": None, "glass_suspect": False}
    return {"stereo_cm": round(stereo_cm, 1), "ultrasonic_cm": ultrasonic_cm,
            "diff_cm": round(stereo_cm - ultrasonic_cm, 1),
            # ultrasonic hears something much nearer than the cameras see -> glass / blank surface
            "glass_suspect": bool(stereo_cm - ultrasonic_cm > 50)}
