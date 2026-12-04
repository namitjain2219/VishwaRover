"""Phase 8.5 - the TRUST FILTER (our own idea): only good frames go into the map.

Every frame gets a score 0..1 from simple checks. Each check gives 1.0 when clearly good, 0.0 when
clearly bad, and a straight line in between (`ramp`). The score is the weighted average.

HARD rules (any one = reject, whatever the score):
  * the rover was moving while the photo was taken (still / pose_stable false)
  * almost no depth (blank wall, dark, lens covered)
  * no way to place the frame: no wheel pose AND visual odometry AND ICP all failed

Decision:  score >= accept  -> "accept"    (full weight in the map)
           score >= reject  -> "downweight" (only its near, most accurate part goes in)
           otherwise        -> "reject"    (kept in the recording, left out of the map)
All numbers live in config.yaml -> mapping: trust: so they can be tuned without touching code.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DEFAULTS = {
    "accept": 0.65, "reject": 0.35,
    "min_valid": 0.15,                       # hard: less depth than this -> reject
    "valid": (0.20, 0.50),                   # (bad, good) valid-depth share
    "fitness": (0.30, 0.70),                 # ICP fitness
    "rmse_cm": (2.5, 1.0),                   # ICP RMSE (smaller is better)
    "agree_cm": (15.0, 4.0),                 # map pose vs wheel pose, per step
    "agree_deg": (8.0, 2.0),
    "sharpness": (30.0, 100.0),              # variance of Laplacian
    "ultra_cm": (25.0, 8.0),                 # stereo vs ultrasonic difference
    "weights": {"valid": 1.0, "fitness": 1.5, "rmse": 1.0, "agree": 1.5, "sharp": 0.5, "ultra": 0.5},
}


def ramp(value, bad, good) -> float:
    """1 at `good`, 0 at `bad`, linear between (works both ways round)."""
    if value is None:
        return None
    if good == bad:
        return 1.0 if value == good else 0.0
    return float(min(1.0, max(0.0, (value - bad) / (good - bad))))


@dataclass
class TrustInputs:
    still: bool = True
    pose_stable: bool = True
    valid: float = 0.0                       # share of pixels with depth
    sharpness: float | None = None
    fitness: float | None = None             # ICP (None = no ICP, e.g. first frame)
    rmse_m: float | None = None
    agree_m: float | None = None             # step disagreement map vs wheels
    agree_deg: float | None = None
    ultra_diff_cm: float | None = None
    placed: bool = True                      # we have SOME pose for this frame


@dataclass
class TrustResult:
    score: float
    decision: str                            # accept | downweight | reject
    reasons: list = field(default_factory=list)
    parts: dict = field(default_factory=dict)


class TrustFilter:
    def __init__(self, cfg: dict | None = None):
        c = dict(DEFAULTS)
        c.update(((cfg or {}).get("mapping", {}) or {}).get("trust", {}) or {})
        self.c = c

    def score(self, t: TrustInputs) -> TrustResult:
        c = self.c
        reasons = []
        if not t.still:
            reasons.append("taken while moving")
        if not t.pose_stable:
            reasons.append("rover crept during the photo")
        if t.valid < c["min_valid"]:
            reasons.append(f"only {t.valid:.0%} depth")
        if not t.placed:
            reasons.append("could not place the frame")
        agree = None
        if t.agree_m is not None and t.agree_deg is not None:
            agree = min(ramp(t.agree_m * 100, *c["agree_cm"]), ramp(t.agree_deg, *c["agree_deg"]))
        parts = {
            "valid": ramp(t.valid, *c["valid"]),
            "fitness": ramp(t.fitness, *c["fitness"]),
            "rmse": ramp(None if t.rmse_m is None else t.rmse_m * 100, *c["rmse_cm"]),
            "agree": agree,
            "sharp": ramp(t.sharpness, *c["sharpness"]),
            "ultra": ramp(None if t.ultra_diff_cm is None else abs(t.ultra_diff_cm), *c["ultra_cm"]),
        }
        w = c["weights"]
        used = {k: v for k, v in parts.items() if v is not None}
        total = sum(w[k] for k in used)
        score = sum(w[k] * v for k, v in used.items()) / total if total else 0.0
        if reasons:
            decision = "reject"
        elif score >= c["accept"]:
            decision = "accept"
        elif score >= c["reject"]:
            decision = "downweight"
        else:
            decision = "reject"
            weakest = min(used, key=used.get)
            reasons.append(f"low score (weakest: {weakest})")
        return TrustResult(round(score, 3), decision, reasons, {k: (None if v is None else round(v, 3)) for k, v in parts.items()})


TRUST_COLOURS = {"accept": (0.1, 0.75, 0.2), "downweight": (0.95, 0.75, 0.1), "reject": (0.9, 0.15, 0.1)}
