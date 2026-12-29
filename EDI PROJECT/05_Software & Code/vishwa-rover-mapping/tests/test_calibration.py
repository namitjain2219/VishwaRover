"""Tests for Phase 5 (stereo calibration).   python -m pytest tests/test_calibration.py -v

The synthetic cameras (calibration/synthetic.py) have KNOWN lens numbers and a KNOWN 150 mm
baseline, so we can check that calibration finds the truth - not just that it runs.
"""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from calibration.boards import Board, Detection, common_points
from calibration.calibrate import calibrate_stereo, verdict
from calibration.capture_pairs import GuidedCapture, describe_view, is_novel, next_hint
from calibration.check_rectify import check_pair
from calibration.make_board import make_pdf
from calibration.stereo_model import StereoCalibration
from calibration.synthetic import TRUTH, SyntheticStereo

QUIET = dict(log=lambda *_: None)


@pytest.fixture(scope="module")
def board():
    return Board("chessboard")


@pytest.fixture(scope="module")
def sim(board):
    return SyntheticStereo(board, seed=21)


@pytest.fixture(scope="module")
def calibrated(board, sim):
    calib, report = calibrate_stereo(sim.pairs(18), board, measured_baseline_mm=150.0, **QUIET)
    return calib, report


# ------------------------------------------------------------------ boards
def test_chessboard_detection_finds_all_corners(board, sim):
    left, right = sim.pairs(1)[0]
    d = board.detect(left)
    assert d is not None and len(d) == 54
    assert d.obj.shape == (54, 3) and d.img.shape == (54, 1, 2)


def test_common_points_fixes_flipped_corner_order(board, sim):
    left, right = sim.pairs(1)[0]
    a, b = board.detect(left), board.detect(right)
    flipped = Detection(b.obj, b.img[::-1].copy(), b.ids)
    _, _, img_r1 = common_points(a, b, "chessboard")
    _, _, img_r2 = common_points(a, flipped, "chessboard")
    assert np.allclose(img_r1, img_r2)                   # same physical corners either way


def test_charuco_full_calibration_is_accurate():
    """Regression test: ChArUco photos with very few corners used to ruin the result (fx 3745)."""
    ch = Board("charuco")
    calib, report = calibrate_stereo(SyntheticStereo(ch, seed=9).pairs(22), ch, **QUIET)
    assert abs(calib.K1[0, 0] / 900.0 - 1) < 0.015
    assert abs(calib.baseline_m - 0.150) < 0.003
    assert report["rms_stereo_px"] < 0.6


def test_charuco_works_with_partly_hidden_board():
    ch = Board("charuco")
    s = SyntheticStereo(ch, seed=4)
    rvec, tvec = np.zeros((3, 1)), np.array([[-0.10], [-0.07], [0.45]])   # board flat, 45 cm ahead
    img = s.render("left", rvec, tvec)
    assert img is not None
    full = ch.detect(img)
    img[:, : img.shape[1] // 2 - 60] = 150                # hide the left part of the board
    part = ch.detect(img)
    assert full is not None and part is not None and 6 <= len(part) < len(full)
    assert set(part.ids) <= set(full.ids)


# ------------------------------------------------------------------ calibration accuracy
def test_calibration_recovers_true_lens_and_baseline(calibrated):
    calib, report = calibrated
    assert abs(calib.K1[0, 0] / TRUTH["K1"][0, 0] - 1) < 0.01          # focal within 1 %
    assert abs(calib.K2[0, 0] / TRUTH["K2"][0, 0] - 1) < 0.01
    assert abs(calib.K1[0, 2] - TRUTH["K1"][0, 2]) < 5                 # image centre within 5 px
    assert abs(calib.D1[0, 0] - TRUTH["D1"][0]) < 0.03                 # main lens-bend number
    assert abs(calib.baseline_m - 0.150) < 0.0015                       # baseline within 1.5 mm
    assert report["rms_stereo_px"] < 0.3 and report["row_error_px"] < 0.3
    assert abs(report["baseline_vs_ruler_mm"]) < 1.5


def test_verdict_flags_wrong_square_size(calibrated):
    _, report = calibrated
    wrong = dict(report, baseline_vs_ruler_mm=12.0)
    checks = {name: ok for name, ok, _ in verdict(wrong)}
    assert checks["reprojection error"] and not checks["baseline matches ruler"]


def test_save_load_and_rectify(calibrated, sim, tmp_path):
    calib, _ = calibrated
    path = calib.save(tmp_path / "stereo.yml")
    back = StereoCalibration.load(path)
    assert np.allclose(back.P1, calib.P1) and back.size == calib.size
    assert back.baseline_m == pytest.approx(calib.baseline_m)
    left, right = sim.scene_pair()
    lr, rr = back.rectify(left, right)
    assert lr.shape == left.shape and rr.shape == right.shape
    # depth = f * B / d : at 100 px disparity
    assert back.depth_from_disparity(100.0) == pytest.approx(back.focal_px * back.baseline_m / 100.0)
    with pytest.raises(ValueError, match="calibration was made at"):
        back.rectify(left[:100], right)
    good = path.read_text()
    without_k1 = good[:good.index("K1:")] + good[good.index("D1:"):]
    for broken in ("damaged file", "", good[:len(good) // 2], without_k1, good.replace("width: 1280", "width: 0", 1)):
        path.write_text(broken)
        with pytest.raises(ValueError, match="calibration file is damaged"):
            StereoCalibration.load(path)


def test_calibration_measures_a_height_difference(board):
    """Two phones side by side: the right lens sits 50 mm higher than the left one."""
    truth = dict(TRUTH, T=np.array([[-0.150], [0.050], [0.0010]]))
    calib, report = calibrate_stereo(SyntheticStereo(board, truth, seed=21).pairs(18), board, **QUIET)
    assert abs(report["right_higher_mm"] - 50) < 2.5
    assert abs(report["baseline_mm"] - np.linalg.norm([150, 50])) < 1.5        # lens to lens, straight line
    assert report["row_error_px"] < 0.3 and calib.tilted
    assert abs(calib.focal_px / 900 - 1) < 0.03                                # no zoom


# ------------------------------------------------------------------ health check
def test_health_check_good_vs_bumped_camera(calibrated, board):
    calib, _ = calibrated
    good = check_pair(calib, *SyntheticStereo(board, seed=21).scene_pair(), log_it=False)
    assert good["verdict"] == "OK" and good["median_dy"] < 0.5
    bumped_truth = dict(TRUTH, R=cv2.Rodrigues(np.array([0.010, -0.006, 0.002]))[0])
    bad = check_pair(calib, *SyntheticStereo(board, truth=bumped_truth, seed=21).scene_pair(), log_it=False)
    assert bad["verdict"] == "RECALIBRATE" and bad["median_dy"] > 2


# ------------------------------------------------------------------ guided capture
def test_view_description_and_novelty(board, sim):
    left, _ = sim.pairs(1)[0]
    v = describe_view(board.detect(left), board, (left.shape[1], left.shape[0]))
    assert 0 <= v.cx <= 1 and 0 <= v.cy <= 1 and 0.05 < v.scale < 0.9
    assert not is_novel(v, [v])
    assert "move the board" in next_hint([], 30)


def test_guided_capture_needs_stillness_and_new_views(board, sim, tmp_path):
    cap = GuidedCapture(board, tmp_path, target=5)
    left, right = sim.pairs(1)[0]
    assert not cap.offer(left, right, now=0.0)            # first look: can't know it's still yet
    assert not cap.offer(left, right, now=0.2)            # still, but not long enough
    assert cap.offer(left, right, now=0.7)                # still for 0.5 s -> saved
    assert not cap.offer(left, right, now=1.5)            # same view again -> not saved
    assert len(cap.files) == 1 and cap.files[0][0].exists()
    cap.undo()
    assert len(cap.files) == 0 and not (tmp_path / "left_000.png").exists()


def test_printable_board_pdf(board, tmp_path):
    pdf, png = make_pdf(board, tmp_path)
    assert pdf.exists() and pdf.stat().st_size > 1000 and png.exists()
