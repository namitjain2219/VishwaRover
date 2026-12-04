"""Phase 6.4 - which depth recipe is best? Compare by NUMBERS.

    python -m depth.benchmark                   # simulated room: true distance of every pixel is known
    python -m depth.benchmark --run <folder>    # real run: valid % and time only (no ground truth)

Recipes:  A raw SGBM   B + CLAHE   C + CLAHE + left/right check + WLS (our default)
Reported: valid share, median error %, share of pixels off by > 10 cm, time per pair.
"""
from __future__ import annotations

import argparse

import numpy as np

from depth.stereo_depth import DepthSettings, StereoDepth

RECIPES = {
    "A raw": dict(clahe=False, lr_check=False, wls=False),
    "B CLAHE": dict(clahe=True, lr_check=False, wls=False),
    "C CLAHE+LR+WLS": dict(clahe=True, lr_check=True, wls=True),
}
SIM_POSES = [(0.0, 0.0, 0.0), (1.0, 0.0, 20.0), (2.0, 0.3, 90.0), (0.5, -0.5, -60.0), (1.5, 0.0, 180.0)]


def score(calib, pairs, truths=None, **settings) -> dict:
    sd = StereoDepth(calib, DepthSettings(**settings))
    valid, med, bad, ms = [], [], [], []
    for i, (left, right) in enumerate(pairs):
        r = sd.compute(left, right)
        valid.append(r.valid_fraction)
        ms.append(r.ms)
        if truths is not None and r.valid.any():
            t = truths[i][r.valid]
            err = np.abs(r.depth[r.valid] - t)
            med.append(float(np.median(err / t)))
            bad.append(float((err > 0.10).mean()))
    out = {"valid": float(np.mean(valid)), "ms": float(np.mean(ms))}
    if med:
        out.update(median_err=float(np.mean(med)), bad_10cm=float(np.mean(bad)))
    return out


def simulated_pairs():
    from simworld.room import Room, StereoRig, render
    room, rig = Room(), StereoRig()
    pairs, truths = [], []
    for k, p in enumerate(SIM_POSES):
        left, depth = render(room, rig, *p, "left", seed=2 * k)
        right, _ = render(room, rig, *p, "right", seed=2 * k + 1)
        pairs.append((left, right))
        truths.append(depth)
    return rig.calibration(), pairs, truths


def main() -> None:
    ap = argparse.ArgumentParser(description="Depth recipe comparison (Phase 6.4)")
    ap.add_argument("--run", default=None)
    args = ap.parse_args()
    if args.run:
        from common.config import load_config
        from mapping.run_loader import load_calibration, load_run
        run = load_run(args.run)
        calib = load_calibration(run, load_config())
        pairs, truths = [run.images(f) for f in run.frames[:10]], None
    else:
        calib, pairs, truths = simulated_pairs()
    print(f"{'recipe':<18}{'valid':>8}{'median err':>12}{'off >10cm':>11}{'ms/pair':>9}")
    for name, kw in RECIPES.items():
        s = score(calib, pairs, truths, **kw)
        med = f"{s['median_err'] * 100:.2f}%" if "median_err" in s else "-"
        bad = f"{s['bad_10cm'] * 100:.1f}%" if "bad_10cm" in s else "-"
        print(f"{name:<18}{s['valid']:>8.0%}{med:>12}{bad:>11}{s['ms']:>9.0f}")


if __name__ == "__main__":
    main()
