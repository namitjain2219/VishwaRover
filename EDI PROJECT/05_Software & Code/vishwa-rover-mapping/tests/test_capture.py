"""Tests for Phase 4 (camera capture). Run from the project folder:

    python -m pytest tests -v

No hardware needed: everything uses the built-in simulator (capture/sim.py), whose cameras
have KNOWN delays (left 180 ms, right 260 ms) - so we can check our measurements are right.
"""
from __future__ import annotations

import csv
import json
import time

import cv2
import numpy as np
import pytest

from capture.camera import CameraStream, SlidingMin, TimestampModel
from capture.sim import WORLD, FakeRover, SIDE_DEFAULTS
from capture.stereo_pair import StereoCamera, pick_best, timing_for
from capture.sync_test import find_rises, match_delays, run_sync_test
from capture.record_run import RunRecorder, make_run_dir
from common.config import camera_sources, load_config, mask_secret, public_config


@pytest.fixture(autouse=True)
def fresh_world():
    WORLD.reset()
    yield


# ------------------------------------------------------------------ pure logic
def test_sliding_min_matches_brute_force():
    rng = np.random.default_rng(1)
    values = rng.normal(size=500)
    sm = SlidingMin(25)
    for i, v in enumerate(values):
        assert sm.push(v) == pytest.approx(values[max(0, i - 24): i + 1].min())


def test_timestamp_model_recovers_capture_time():
    """Camera clock offset + 200 ms delay + random jitter -> model finds the true capture time."""
    rng = np.random.default_rng(2)
    model = TimestampModel(latency_s=0.200)
    cam_clock0, errors = 400.0, []          # camera clock started 600 s before our test window
    for k in range(400):
        t_cap = 1000.0 + k / 15
        arrival = t_cap + 0.200 + rng.exponential(0.04)
        est, used = model.update((t_cap - cam_clock0) * 1000, arrival)
        assert used
        if k > 50:
            errors.append(est - t_cap)
    assert abs(np.mean(errors)) < 0.005 and np.max(np.abs(errors)) < 0.02


def test_timestamp_model_without_pts_uses_arrival():
    model = TimestampModel(arrival_latency_s=0.25)
    est, used = model.update(0.0, 100.0)
    assert not used and est == pytest.approx(99.75)


def test_timestamp_model_resets_on_stream_restart():
    model = TimestampModel()
    for k in range(20):
        model.update(10_000 + k * 66, 50 + k * 0.066)
    model.update(100.0, 52.0)              # pts jumped back -> restart
    assert model.samples == 1


def test_led_rises_and_matching():
    t = np.arange(0, 3, 1 / 15)
    led = [0.5, 1.0, 1.5]
    series = np.array([200 if any(l + 0.2 <= x < l + 0.3 for l in led) else 20 for x in t], float)
    rises = find_rises(t, series)
    delays = match_delays(led, rises)
    assert len(delays) == 3
    assert all(0.15 < d < 0.27 for d in delays)


def test_pick_best_prefers_still_and_sharp():
    from capture.camera import Frame
    rng = np.random.default_rng(3)
    sharp = rng.integers(0, 255, (120, 160, 3), dtype=np.uint8)
    import cv2
    blurry = cv2.blur(sharp, (9, 9))
    frames = [Frame(blurry, "l", 0, 0, 0), Frame(sharp, "l", 1, 0, 0), Frame(sharp.copy(), "l", 2, 0, 0)]
    best, s, still, _ = pick_best(frames, still_diff_max=4.0)
    assert best.seq in (1, 2) and still


def test_timing_defaults_and_fallback():
    assert timing_for({}, "left", "stream1")[2] is False
    t = {"left": {"stream2": {"latency_s": 0.2, "arrival_latency_s": 0.24}}}
    assert timing_for(t, "left", "stream1")[:2] == (0.2, 0.24)     # borrows stream2's numbers


def test_config_sources_secrets_and_masking(tmp_path):
    (tmp_path / "config.yaml").write_text(
        "cameras:\n  left_source: ''\n  right_source: ''\n  record_stream: stream1\n  preview_stream: stream2\n"
        "  url_template: 'rtsp://{user}:{password}@{ip}:554/{stream}'\n", encoding="utf-8")
    (tmp_path / "secrets.yaml").write_text(
        "cameras:\n  user: cam\n  password: 'p@ss:w/rd'\n  left_ip: 10.0.0.1\n  right_ip: 10.0.0.2\n", encoding="utf-8")
    cfg = load_config(tmp_path / "config.yaml")
    left, right = camera_sources(cfg, "preview")
    assert left == "rtsp://cam:p%40ss%3Aw%2Frd@10.0.0.1:554/stream2"
    assert right.endswith("10.0.0.2:554/stream2")
    assert mask_secret(left) == "rtsp://cam:***@10.0.0.1:554/stream2"
    assert "p@ss" not in json.dumps(public_config(cfg))
    cfg["cameras"]["left_source"] = "0"
    assert camera_sources(cfg)[0] == 0                              # webcam index


def test_missing_camera_config_gives_clear_error():
    with pytest.raises(ValueError, match="secrets.yaml"):
        camera_sources({"cameras": {"left_source": ""}})


# ------------------------------------------------------------------ live (simulated) cameras
def test_stream_reads_and_reconnects_after_drop():
    cam = CameraStream("left", "sim:left?fps=20&drop_after=15", stale_s=1.0).start()
    try:
        time.sleep(3.5)
        st = cam.stats()
        assert st["frames"] > 30, st
        assert st["reconnects"] >= 1, st                 # the simulated drop was survived
        assert 14 < st["fps"] < 26, st
        assert cam.latest().used_pts
    finally:
        cam.stop()


def test_latest_pair_is_close_in_time():
    cfg = load_config()
    with StereoCamera.from_config(cfg, "preview", sources=("sim", "sim")) as stereo:
        assert stereo.wait_ready(5)
        time.sleep(1.0)
        pair = stereo.latest_pair()
        assert pair is not None and abs(pair.gap_ms) < 150
        assert pair.left.camera == "left" and pair.right.camera == "right"


def test_sync_test_measures_known_delays():
    """The simulator's true delays are 180 / 260 ms -> the LED test must find them."""
    cfg = load_config()
    rover = FakeRover()
    stereo = StereoCamera.from_config(cfg, "preview", use_timing=False, sources=("sim", "sim")).start()
    try:
        res = run_sync_test(rover, stereo, blinks=6, log=lambda *_: None)
    finally:
        stereo.stop()
        rover.close()
    assert res["left"]["ok"] and res["right"]["ok"], res
    true_l, true_r = SIDE_DEFAULTS["left"]["latency"] * 1000, SIDE_DEFAULTS["right"]["latency"] * 1000
    assert abs(res["left"]["latency_ms"] - true_l) < 30, res
    assert abs(res["right"]["latency_ms"] - true_r) < 30, res
    assert abs(res["sync_error_ms"] - (true_l - true_r)) < 40, res
    assert res["left"]["blinks_seen"] >= 5


# ------------------------------------------------------------------ the recorder
def _recorder_cfg(**capture):
    cfg = load_config()
    cfg["capture"].update({"step_cm": 20, "turn_every": 3, "turn_deg": 30, "settle_s": 0.2, **capture})
    return cfg


def test_record_run_saves_still_pairs(tmp_path):
    cfg = _recorder_cfg()
    rover = FakeRover(speed_mps=0.8, turn_dps=150)
    out = make_run_dir(tmp_path, "unit test")
    with StereoCamera.from_config(cfg, "record", sources=("sim", "sim")) as stereo:
        summary = RunRecorder(cfg, stereo, rover, out, "unit", log=lambda *_: None).run(steps=5)
    rover.close()
    assert summary["pairs"] == 6 and not summary["aborted"], summary
    rows = list(csv.DictReader(open(out / "poses.csv", encoding="utf-8")))
    assert len(rows) == 6
    assert all(r["still"] == "1" for r in rows), rows          # never a frame taken while moving
    assert all(r["pose_stable"] == "1" for r in rows)
    assert [r["step"] for r in rows] == ["start", "drive", "drive", "turn", "drive", "drive"]
    assert float(rows[-1]["x_m"]) > 0.5                        # the rover really moved
    assert all(float(r["t_left"]) >= float(r["t_stop"]) for r in rows[1:])   # taken AFTER the stop
    assert (out / "left_0005.png").exists() and (out / "right_0005.png").exists()
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["clock_offset_s"] is not None
    assert sum(1 for _ in open(out / "telemetry.csv")) > 20


def test_record_run_survives_a_wall(tmp_path):
    cfg = _recorder_cfg(turn_every=0)
    rover = FakeRover(speed_mps=0.8, turn_dps=150, wall_at_m=0.65)    # blocked after ~2 steps
    out = make_run_dir(tmp_path, "wall")
    with StereoCamera.from_config(cfg, "record", sources=("sim", "sim")) as stereo:
        summary = RunRecorder(cfg, stereo, rover, out, "wall", log=lambda *_: None).run(steps=6)
    rover.close()
    assert summary["failed_moves"] >= 1, summary
    assert summary["pairs"] >= 4, summary                      # kept going (turned) after the block
    rows = list(csv.DictReader(open(out / "poses.csv", encoding="utf-8")))
    assert any(r["move_ok"] == "0" for r in rows)
    assert any(r["step"] == "turn" for r in rows)


def test_a_phone_mounted_upside_down_is_turned_back(tmp_path):
    path = str(tmp_path / "phone.avi")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 15, (160, 90))
    img = np.zeros((90, 160, 3), np.uint8)
    img[:30, :40] = 255                                     # white corner: top left
    for _ in range(10):
        out.write(img)
    out.release()
    for rotate, shape, corner in ((0, (90, 160), (0, 0)), (180, (90, 160), (-1, -1)), (90, (160, 90), (0, -1))):
        with CameraStream("right", path, rotate=rotate) as cam:
            f = cam.wait_for_frame(timeout=5)
        assert f.image.shape[:2] == shape and f.image[corner].min() > 200
    cfg = {"cameras": {"left_source": path, "right_source": path, "right_rotate": 180}}
    pair = StereoCamera.from_config(cfg)
    assert pair.left.turn is None and pair.right.turn == cv2.ROTATE_180
    with pytest.raises(ValueError, match="rotate must be"):
        CameraStream("left", path, rotate=45)
