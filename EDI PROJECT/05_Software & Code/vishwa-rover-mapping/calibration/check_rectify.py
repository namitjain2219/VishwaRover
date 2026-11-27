"""Tasks 5.4 + 5.5 - is the calibration still good? (straightening check + health log)

Run:
    python -m calibration.check_rectify                         # live pair from the cameras
    python -m calibration.check_rectify --left a.png --right b.png
    python -m calibration.check_rectify --simulate              # synthetic: good + bumped camera

HOW IT CHECKS (no board needed - any normal scene with some texture)
  After straightening, every point must sit on the SAME ROW in the left and right image.
  So: find ~1000 distinctive points (SIFT, Lowe IJCV 2004) in both straightened images, match them
  (ratio test + mutual check), and measure the ROW DIFFERENCE (dy) of every match.
     median |dy| < 0.7 px   OK           calibration still good
     median |dy| < 1.5 px   WARNING      something moved a little - recalibrate soon
     otherwise              RECALIBRATE  a camera was bumped / the bar flexed
  The median ignores the few wrong matches. Every check is added to calibration/health_log.csv,
  so you can see if the cameras slowly drift (e.g. after driving on rough floors).
  A picture with green guide lines is saved so you can also look for yourself.

This is the first half of the "self-calibration" idea (Roadmap 12.6): detect drift automatically.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import time

import cv2
import numpy as np

from calibration.stereo_model import StereoCalibration
from common.config import ROOT, load_config, recordings_dir

LOG = ROOT / "calibration" / "health_log.csv"


def row_alignment(left_rect: np.ndarray, right_rect: np.ndarray, max_points: int = 1500) -> dict:
    """Match features between straightened images, return row-difference statistics."""
    g1 = cv2.cvtColor(left_rect, cv2.COLOR_BGR2GRAY) if left_rect.ndim == 3 else left_rect
    g2 = cv2.cvtColor(right_rect, cv2.COLOR_BGR2GRAY) if right_rect.ndim == 3 else right_rect
    sift = cv2.SIFT_create(nfeatures=max_points)
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, None)
    if d1 is None or d2 is None or len(k1) < 10 or len(k2) < 10:
        return {"matches": 0}
    bf = cv2.BFMatcher(cv2.NORM_L2)
    fwd = bf.knnMatch(d1, d2, k=2)
    back = {m.queryIdx: m.trainIdx for m in bf.match(d2, d1)}          # right -> left best match
    dys, dxs = [], []
    width = g1.shape[1]
    for pair in fwd:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance > 0.75 * n.distance or back.get(m.trainIdx) != m.queryIdx:   # Lowe ratio + mutual
            continue
        p1, p2 = k1[m.queryIdx].pt, k2[m.trainIdx].pt
        dx = p1[0] - p2[0]                                             # disparity: left x - right x
        if not (-2 <= dx <= width / 3):                                # impossible for parallel cameras
            continue
        dys.append(p1[1] - p2[1])
        dxs.append(dx)
    if len(dys) < 10:
        return {"matches": len(dys)}
    a = np.abs(np.array(dys))
    return {"matches": len(dys), "median_dy": float(np.median(a)), "p90_dy": float(np.percentile(a, 90)),
            "mean_signed_dy": float(np.median(dys)), "median_disparity": float(np.median(dxs))}


def judge(stats: dict) -> str:
    if stats.get("matches", 0) < 10:
        return "NO-DATA"
    m = stats["median_dy"]
    return "OK" if m < 0.7 else "WARNING" if m < 1.5 else "RECALIBRATE"


def guide_image(left_rect, right_rect, step: int = 40) -> np.ndarray:
    view = np.hstack([left_rect, right_rect]).copy()
    for y in range(0, view.shape[0], step):
        cv2.line(view, (0, y), (view.shape[1], y), (0, 255, 0), 1)
    return view


def check_pair(calib: StereoCalibration, left, right, log_it: bool = True, source: str = "") -> dict:
    lr, rr = calib.rectify(left, right)
    stats = row_alignment(lr, rr)
    stats["verdict"] = judge(stats)
    if log_it:
        new = not LOG.exists()
        with open(LOG, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "verdict", "matches", "median_dy_px", "p90_dy_px", "signed_dy_px", "source"])
            w.writerow([dt.datetime.now().isoformat(timespec="seconds"), stats["verdict"], stats.get("matches", 0),
                        round(stats.get("median_dy", -1), 3), round(stats.get("p90_dy", -1), 3),
                        round(stats.get("mean_signed_dy", 0), 3), source])
    stats["_rectified"] = (lr, rr)
    return stats


def _print(stats: dict, title: str) -> None:
    advice = {"OK": "calibration is still good",
              "WARNING": "small drift - recalibrate soon (Phase 5.2-5.3)",
              "RECALIBRATE": "a camera moved - recalibrate before mapping",
              "NO-DATA": "too few matches - point the cameras at a scene with more texture"}[stats["verdict"]]
    print(f"{title}: {stats['verdict']} - {advice}")
    if stats.get("matches", 0) >= 10:
        print(f"   {stats['matches']} matches, row difference median {stats['median_dy']:.2f} px, "
              f"90% under {stats['p90_dy']:.2f} px")


def main() -> None:
    ap = argparse.ArgumentParser(description="Check that the stereo calibration still lines up the rows")
    ap.add_argument("--left")
    ap.add_argument("--right")
    ap.add_argument("--simulate", action="store_true")
    args = ap.parse_args()
    cfg = load_config()

    if args.simulate:                      # build a calibration from synthetic photos, then test it
        from calibration.boards import Board
        from calibration.calibrate import calibrate_stereo
        from calibration.synthetic import SyntheticStereo, TRUTH
        board = Board("chessboard")
        sim = SyntheticStereo(board, seed=5)
        calib, _ = calibrate_stereo(sim.pairs(20), board, log=lambda *_: None)
        left, right = sim.scene_pair()
        _print(check_pair(calib, left, right, log_it=False), "cameras as calibrated")
        bumped = dict(TRUTH, R=cv2.Rodrigues(np.array([0.004 + 0.006, -0.006, 0.002]))[0] @ np.eye(3))
        left_b, right_b = SyntheticStereo(board, truth=bumped, seed=5).scene_pair()
        _print(check_pair(calib, left_b, right_b, log_it=False), "right camera bumped 0.34 deg")
        return

    calib = StereoCalibration.load(ROOT / cfg.get("paths", {}).get("calibration_file", "calibration/stereo_params.yml"))
    if args.left and args.right:
        left, right, source = cv2.imread(args.left), cv2.imread(args.right), "files"
    else:
        from capture.stereo_pair import StereoCamera
        with StereoCamera.from_config(cfg, "record") as stereo:
            if not stereo.wait_ready(15):
                raise SystemExit(f"cameras not ready: {stereo.stats()}")
            time.sleep(1.0)
            pair = stereo.latest_pair()
            left, right, source = pair.left.image, pair.right.image, "live"
    stats = check_pair(calib, left, right, source=source)
    _print(stats, "calibration health")
    out = recordings_dir(cfg) / f"rectify_check_{dt.datetime.now():%Y%m%d_%H%M%S}.png"
    cv2.imwrite(str(out), guide_image(*stats["_rectified"]))
    print(f"   picture with guide lines: {out}\n   logged to {LOG}")


if __name__ == "__main__":
    main()
