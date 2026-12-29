"""Task 5.3 - stereo calibration: from ~30 photo pairs of the board to stereo_params.yml.

Run:
    python -m calibration.calibrate <folder with left_###.png / right_###.png>
    python -m calibration.calibrate --latest           # newest folder made by capture_pairs.py
    python -m calibration.calibrate --simulate         # synthetic photos with known answers

STEPS (Zhang's method, IEEE PAMI 2000, as implemented in OpenCV)
  1. find the board corners in every photo (boards.py)
  2. calibrate EACH camera alone, using every photo where that camera saw the board
     -> focal length, image centre, lens bend
  3. CLEAN UP: photos whose corners don't fit the model (error > 3x the median and > 1 px)
     are usually blurred or misdetected -> drop them, calibrate again (max 3 rounds)
  4. calibrate the PAIR with the lenses fixed -> rotation R + shift T between the cameras.
     Then one joint refinement of everything; kept only if it is better.
  5. rectify (straighten): rotations that make both cameras parallel
  6. SELF-CHECKS
       - reprojection error (rms)           good < 0.5 px
       - row error after straightening      the same corner must be on the same row (< 0.5 px)
       - baseline vs your ruler (optional)  within 3 mm
       - how much of the image the photos covered (the corners of the image matter most)
  7. save calibration/stereo_params.yml + calibration/calibration_report.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import cv2
import numpy as np

from calibration.boards import Board, Detection, common_points
from calibration.stereo_model import StereoCalibration, straighten
from common.config import ROOT, load_config, recordings_dir

CRITERIA = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 100, 1e-7)


# ------------------------------------------------------------------ loading
def find_pairs(folder: Path) -> list[tuple[Path, Path]]:
    pairs = []
    for left in sorted(folder.glob("left_*.png")):
        right = left.with_name("right_" + left.name[len("left_"):])
        if right.exists():
            pairs.append((left, right))
    return pairs


def latest_capture_folder(cfg: dict) -> Path:
    folders = sorted(recordings_dir(cfg).glob("calib_*"))
    if not folders:
        raise FileNotFoundError("no calib_* folder yet - run python -m calibration.capture_pairs first")
    return folders[-1]


# ------------------------------------------------------------------ helpers
def per_view_errors(obj, img, rvecs, tvecs, K, D) -> np.ndarray:
    """RMS reprojection error (px) of every photo."""
    errs = []
    for o, i, r, t in zip(obj, img, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, r, t, K, D)
        errs.append(float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - i.reshape(-1, 2)) ** 2, axis=1)))))
    return np.array(errs)


def calibrate_mono(obj, img, size, flags, log) -> tuple:
    """One camera, with automatic removal of bad photos. Returns (rms, K, D, kept_indices, errors)."""
    keep = list(range(len(obj)))
    for _ in range(3):
        rms, K, D, rv, tv = cv2.calibrateCamera([obj[i] for i in keep], [img[i] for i in keep], size,
                                                None, None, flags=flags, criteria=CRITERIA)
        errs = per_view_errors([obj[i] for i in keep], [img[i] for i in keep], rv, tv, K, D)
        limit = max(3.0 * float(np.median(errs)), 1.0)
        bad = [keep[j] for j, e in enumerate(errs) if e > limit]
        if not bad or len(keep) - len(bad) < 8:
            return rms, K, D, keep, errs
        log(f"    dropping {len(bad)} bad photo(s): {bad} (error > {limit:.2f} px)")
        keep = [k for k in keep if k not in bad]
    return rms, K, D, keep, errs


def coverage(img_points: list, size) -> float:
    """Share of a 6x4 grid over the image that board corners ever touched (0-1)."""
    w, h = size
    grid = np.zeros((4, 6), bool)
    for pts in img_points:
        p = pts.reshape(-1, 2)
        gx = np.clip((p[:, 0] / w * 6).astype(int), 0, 5)
        gy = np.clip((p[:, 1] / h * 4).astype(int), 0, 3)
        grid[gy, gx] = True
    return float(grid.mean())


# ------------------------------------------------------------------ the calibration
def calibrate_stereo(images: list[tuple[np.ndarray, np.ndarray]], board: Board, model: str = "standard",
                     measured_baseline_mm: float | None = None, names: list[str] | None = None,
                     log=print) -> tuple[StereoCalibration, dict]:
    """images = [(left_bgr, right_bgr), ...]. Returns (calibration, report)."""
    if not images:
        raise ValueError("no photo pairs given")
    size = (images[0][0].shape[1], images[0][0].shape[0])
    names = names or [f"pair_{i:03d}" for i in range(len(images))]

    # 1. corners
    log(f"1/6 finding corners in {len(images)} pairs ({board.describe()}) ...")
    det_l: list[Detection | None] = []
    det_r: list[Detection | None] = []
    for i, (l, r) in enumerate(images):
        if (l.shape[1], l.shape[0]) != size or (r.shape[1], r.shape[0]) != size:
            raise ValueError(f"{names[i]}: image size differs - all photos must come from the same stream")
        dl, dr = board.detect(l), board.detect(r)
        # ignore photos with too few corners (they ruin the starting guess, see Board.min_corners)
        det_l.append(dl if dl is not None and len(dl) >= board.min_corners else None)
        det_r.append(dr if dr is not None and len(dr) >= board.min_corners else None)
    ok_l = [i for i, d in enumerate(det_l) if d is not None]
    ok_r = [i for i, d in enumerate(det_r) if d is not None]
    log(f"    board found: left {len(ok_l)}/{len(images)}, right {len(ok_r)}/{len(images)}")
    if len(ok_l) < 8 or len(ok_r) < 8:
        raise RuntimeError("board found in fewer than 8 photos per camera - need more/better photos")

    flags = cv2.CALIB_RATIONAL_MODEL if model == "rational" else 0

    # 2-3. each camera alone (+ clean-up)
    log("2/6 calibrating LEFT camera ...")
    rms_l, K1, D1, keep_l, err_l = calibrate_mono([det_l[i].obj for i in ok_l], [det_l[i].img for i in ok_l], size, flags, log)
    log(f"    left: rms {rms_l:.3f} px, fx {K1[0, 0]:.1f}, centre ({K1[0, 2]:.1f}, {K1[1, 2]:.1f})")
    log("3/6 calibrating RIGHT camera ...")
    rms_r, K2, D2, keep_r, err_r = calibrate_mono([det_r[i].obj for i in ok_r], [det_r[i].img for i in ok_r], size, flags, log)
    log(f"    right: rms {rms_r:.3f} px, fx {K2[0, 0]:.1f}, centre ({K2[0, 2]:.1f}, {K2[1, 2]:.1f})")
    good_l = {ok_l[j] for j in keep_l}
    good_r = {ok_r[j] for j in keep_r}

    # 4. the pair
    log("4/6 calibrating the PAIR (rotation + baseline) ...")
    obj, il, ir, used = [], [], [], []
    for i in sorted(good_l & good_r):
        cp = common_points(det_l[i], det_r[i], board.kind)
        if cp is not None:
            obj.append(cp[0]); il.append(cp[1]); ir.append(cp[2]); used.append(i)
    if len(used) < 6:
        raise RuntimeError(f"only {len(used)} pairs where BOTH cameras saw the board well - need at least 6")
    base = (obj, il, ir, K1, D1, K2, D2, size, np.eye(3), np.zeros((3, 1)))
    rms_s, K1, D1, K2, D2, R, T, E, F, _, _, view_err = cv2.stereoCalibrateExtended(
        *base, flags=cv2.CALIB_FIX_INTRINSIC | flags, criteria=CRITERIA)
    # joint refinement of everything - keep only if it really is better and stays sane
    try:
        rms_j, K1j, D1j, K2j, D2j, Rj, Tj, Ej, Fj, _, _, view_err_j = cv2.stereoCalibrateExtended(
            obj, il, ir, K1, D1, K2, D2, size, R, T,
            flags=cv2.CALIB_USE_INTRINSIC_GUESS | flags, criteria=CRITERIA)
        sane = abs(K1j[0, 0] / K1[0, 0] - 1) < 0.03 and abs(K2j[0, 0] / K2[0, 0] - 1) < 0.03
        if rms_j < rms_s and sane:
            rms_s, K1, D1, K2, D2, R, T, E, F, view_err = rms_j, K1j, D1j, K2j, D2j, Rj, Tj, Ej, Fj, view_err_j
            log("    joint refinement improved the result - kept")
    except cv2.error as exc:
        log(f"    joint refinement skipped ({exc.msg.strip()[:60]})")
    log(f"    stereo rms {rms_s:.3f} px over {len(used)} pairs, baseline {np.linalg.norm(T) * 1000:.1f} mm")

    # 5. straighten
    log("5/6 rectifying ...")
    R1, R2, P1, P2, Q, out = straighten(K1, D1, K2, D2, size, R, T)
    calib = StereoCalibration(K1, D1, K2, D2, R, T, E, F, R1, R2, P1, P2, Q, size[0], size[1],
                              rms_stereo=float(rms_s), rms_left=float(rms_l), rms_right=float(rms_r),
                              board=board.describe(), created=dt.datetime.now().isoformat(timespec="seconds"),
                              out_width=out[0], out_height=out[1])

    # 6. self-checks
    log("6/6 checking ...")
    dy = np.concatenate([calib.rectify_points(a, "left")[:, 1] - calib.rectify_points(b, "right")[:, 1]
                         for a, b in zip(il, ir)])
    calib.row_error_px = float(np.sqrt(np.mean(dy ** 2)))
    cov_l, cov_r = coverage([det_l[i].img for i in good_l], size), coverage([det_r[i].img for i in good_r], size)
    report = {
        "created": calib.created, "board": board.describe(), "image_size": list(size), "model": model,
        "pairs_given": len(images), "pairs_used_stereo": len(used),
        "used_names": [names[i] for i in used],
        "dropped_left": [names[i] for i in ok_l if i not in good_l],
        "dropped_right": [names[i] for i in ok_r if i not in good_r],
        "rms_left_px": round(rms_l, 4), "rms_right_px": round(rms_r, 4), "rms_stereo_px": round(float(rms_s), 4),
        "row_error_px": round(calib.row_error_px, 4), "row_error_max_px": round(float(np.abs(dy).max()), 3),
        "baseline_mm": round(calib.baseline_m * 1000, 2),
        "right_higher_mm": round(calib.right_higher_m * 1000, 1),
        "focal_rectified_px": round(calib.focal_px, 2),
        "left": {"fx": round(K1[0, 0], 2), "fy": round(K1[1, 1], 2), "cx": round(K1[0, 2], 2), "cy": round(K1[1, 2], 2),
                 "dist": [round(float(x), 5) for x in D1.ravel()]},
        "right": {"fx": round(K2[0, 0], 2), "fy": round(K2[1, 1], 2), "cx": round(K2[0, 2], 2), "cy": round(K2[1, 2], 2),
                  "dist": [round(float(x), 5) for x in D2.ravel()]},
        "coverage_left": round(cov_l, 2), "coverage_right": round(cov_r, 2),
        "per_pair_error_px": {names[i]: [round(float(e), 3) for e in np.ravel(v)] for i, v in zip(used, view_err)},
    }
    if measured_baseline_mm:
        report["baseline_vs_ruler_mm"] = round(report["baseline_mm"] - float(measured_baseline_mm), 2)
    return calib, report


def verdict(report: dict, max_rms: float = 0.5, max_row: float = 0.5) -> list[tuple[str, bool, str]]:
    """List of (check, passed, explanation)."""
    checks = [
        ("reprojection error", report["rms_stereo_px"] <= max_rms,
         f"{report['rms_stereo_px']:.3f} px (good <= {max_rms})"
         + (". Far too big: is one picture upside down? See left_rotate / right_rotate in config.yaml"
            if report["rms_stereo_px"] > 5 else "")),
        ("rows lined up", report["row_error_px"] <= max_row,
         f"{report['row_error_px']:.3f} px (good <= {max_row})"),
        ("enough pairs", report["pairs_used_stereo"] >= 15,
         f"{report['pairs_used_stereo']} used (aim for 20-30)"),
        ("image covered", min(report["coverage_left"], report["coverage_right"]) >= 0.6,
         f"left {report['coverage_left']:.0%}, right {report['coverage_right']:.0%} of the picture (aim >= 60%, include the corners)"),
    ]
    if "baseline_vs_ruler_mm" in report:
        diff = report["baseline_vs_ruler_mm"]
        checks.append(("baseline matches ruler", abs(diff) <= 3.0,
                       f"{report['baseline_mm']:.1f} mm, ruler differs by {diff:+.1f} mm (good within 3 mm; "
                       "a big gap usually means square_mm in config.yaml is wrong)"))
    return checks


def save_all(calib: StereoCalibration, report: dict, cfg: dict) -> tuple[Path, Path]:
    path = ROOT / cfg.get("paths", {}).get("calibration_file", "calibration/stereo_params.yml")
    calib.save(path)
    rep = path.with_name("calibration_report.json")
    rep.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path, rep


def main() -> None:
    ap = argparse.ArgumentParser(description="Stereo calibration from board photo pairs")
    ap.add_argument("folder", nargs="?", help="folder with left_###.png + right_###.png")
    ap.add_argument("--latest", action="store_true", help="use the newest calib_* folder")
    ap.add_argument("--simulate", action="store_true", help="synthetic photos with known lens numbers")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    c = cfg.get("calibration", {})
    board = Board.from_config(cfg)
    if args.simulate:
        from calibration.synthetic import SyntheticStereo, TRUTH
        print("making 30 synthetic pairs (true baseline 150.0 mm, true fx 900 / 905) ...")
        images = SyntheticStereo(board, seed=7).pairs(30)
        names = None
    else:
        folder = Path(args.folder) if args.folder else latest_capture_folder(cfg) if args.latest else None
        if folder is None:
            ap.error("give a folder, or --latest, or --simulate")
        pairs = find_pairs(folder)
        print(f"{len(pairs)} pairs in {folder}")
        images = [(cv2.imread(str(l)), cv2.imread(str(r))) for l, r in pairs]
        names = [l.stem[len('left_'):] for l, _ in pairs]
    calib, report = calibrate_stereo(images, board, c.get("model", "standard"),
                                     c.get("measured_baseline_mm"), names)
    print("\n===== calibration result =====")
    all_ok = True
    for name, ok, text in verdict(report, c.get("max_rms_px", 0.5), c.get("max_row_error_px", 0.5)):
        all_ok &= ok
        print(f"  [{'OK ' if ok else 'BAD'}] {name:<22} {text}")
    print(f"  baseline {report['baseline_mm']:.1f} mm, focal (straightened) {report['focal_rectified_px']:.1f} px")
    up = report["right_higher_mm"]
    print(f"  right lens {abs(up):.0f} mm {'higher' if up >= 0 else 'lower'} than the left one (allowed, the code corrects it)")
    if args.no_save or args.simulate:
        print("(not saved)" if args.no_save else "(simulation: stereo_params.yml NOT changed)")
        return
    path, rep = save_all(calib, report, cfg)
    print(f"saved {path}\n      {rep}")
    if not all_ok:
        print("Some checks failed - see docs/phase5_calibration.md 'If a check fails'. Usually: take more, "
              "sharper photos covering the picture corners, and check square_mm.")


if __name__ == "__main__":
    main()
