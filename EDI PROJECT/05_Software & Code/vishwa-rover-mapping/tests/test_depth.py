"""Tests for Phase 6 (depth). The simulated room (simworld/room.py) knows the TRUE distance of
every pixel, so these check accuracy, not just "it runs".     python -m pytest tests/test_depth.py -v
"""
from __future__ import annotations

import numpy as np
import pytest

from common.geometry import CameraMount, camera_world_pose, invert, planar, pose_difference, rover_pose, transform
from depth.obstacles import best_heading, blocked_directions
from depth.stereo_depth import DepthSettings, StereoDepth
from depth.ultrasonic_check import compare, stereo_ahead_cm
from simworld.room import Room, StereoRig, render


@pytest.fixture(scope="module")
def scene():
    room, rig = Room(), StereoRig()
    pose = (1.0, 0.0, 20.0)
    left, truth = render(room, rig, *pose, "left", seed=1)
    right, _ = render(room, rig, *pose, "right", seed=2)
    return rig, rig.calibration(), left, right, truth, pose


# ------------------------------------------------------------------ geometry
def test_camera_pose_matches_the_simulator():
    rig = StereoRig()
    mount = CameraMount(rig.cam_forward, rig.baseline / 2, rig.cam_height, 0.0)
    for pose in [(0, 0, 0), (1.2, -0.4, 37), (-0.5, 0.8, -150)]:
        T = camera_world_pose(*pose, mount)
        assert np.allclose(T, rig.camera_to_world(*pose, "left"), atol=1e-9)


def test_pose_helpers_round_trip():
    T = rover_pose(1.0, 2.0, 30.0)
    assert planar(T) == pytest.approx((1.0, 2.0, 30.0))
    assert np.allclose(invert(T) @ T, np.eye(4))
    assert pose_difference(T, rover_pose(1.0, 2.1, 35.0)) == pytest.approx((0.1, 5.0), abs=1e-6)


# ------------------------------------------------------------------ depth
def test_depth_is_accurate_against_the_true_distance(scene):
    _, calib, left, right, truth, _ = scene
    r = StereoDepth(calib, DepthSettings()).compute(left, right)
    assert r.valid_fraction > 0.25
    err = np.abs(r.depth[r.valid] - truth[r.valid]) / truth[r.valid]
    assert np.median(err) < 0.02                   # roadmap target: <= 2 % at 1-3 m
    assert (np.abs(r.depth[r.valid] - truth[r.valid]) > 0.10).mean() < 0.05


def test_search_range_covers_the_nearest_distance(scene):
    _, calib, *_ = scene
    sd = StereoDepth(calib, DepthSettings(num_disparities=64, min_depth_m=0.5))
    assert calib.focal_px * calib.baseline_m / sd.s.num_disparities <= 0.5


def test_blank_wall_is_left_unknown():
    room, rig = Room(), StereoRig()                 # facing the plain back wall from 1.8 m
    left, truth = render(room, rig, 1.8, 0.0, 0.0, "left", seed=3)
    right, _ = render(room, rig, 1.8, 0.0, 0.0, "right", seed=4)
    r = StereoDepth(rig.calibration(), DepthSettings()).compute(left, right)
    wall = truth > 1.7
    assert r.valid[wall].mean() < 0.05             # it must say "don't know", not guess


def test_points_land_on_true_surfaces(scene):
    rig, calib, left, right, _, pose = scene
    sd = StereoDepth(calib, DepthSettings())
    pts, rgb = sd.points(sd.compute(left, right), step=3)
    world = transform(camera_world_pose(*pose, CameraMount(rig.cam_forward, rig.baseline / 2, rig.cam_height)), pts)
    d = Room().distance_to_surface(world)
    assert np.median(d) < 0.02 and rgb.min() >= 0 and rgb.max() <= 1


# ------------------------------------------------------------------ ultrasonic + obstacles
def test_ultrasonic_cross_check():
    pts = np.array([[1.12 + 0.002 * i, 0.0, 0.10] for i in range(50)])    # wall 1.0 m ahead of the sensor
    cm = stereo_ahead_cm(pts, sensor_forward_m=0.12, sensor_height_m=0.10)
    assert cm == pytest.approx(100, abs=2)
    floor = np.column_stack([np.linspace(0.5, 1.0, 200), np.zeros(200), np.zeros(200)])
    assert stereo_ahead_cm(np.vstack([pts, floor]), 0.12, 0.10) == pytest.approx(cm)   # floor ignored
    assert compare(cm, 98)["diff_cm"] == pytest.approx(cm - 98, abs=0.1)
    assert compare(250, 60)["glass_suspect"] is True
    assert compare(None, 60)["diff_cm"] is None


def test_blocked_directions_finds_the_open_side():
    rng = np.random.default_rng(0)
    box = np.column_stack([rng.uniform(0.6, 0.7, 500), rng.uniform(-0.6, 0.1, 500), rng.uniform(0.1, 0.4, 500)])
    sectors = blocked_directions(box)
    ahead = [s for s in sectors if abs(s["angle_deg"]) < 3][0]
    assert ahead["nearest_m"] == pytest.approx(0.6, abs=0.05)
    assert best_heading(sectors, clear_m=1.0) > 10      # turn LEFT, away from the box


# ------------------------------------------------------------------ two phones at different heights
@pytest.mark.parametrize("higher", [0.05, -0.05])
def test_lenses_at_different_heights_still_give_depth_in_the_right_place(higher):
    room, rig, pose = Room(), StereoRig(right_higher=higher), (1.0, 0.0, 20.0)
    left, _ = render(room, rig, *pose, "left", seed=1)
    right, _ = render(room, rig, *pose, "right", seed=2)
    calib = rig.calibration()
    sd = StereoDepth(calib, DepthSettings())
    r = sd.compute(left, right)
    assert calib.right_higher_m == pytest.approx(higher)
    assert r.valid_fraction > 0.25                 # the normal crop left only about 2 %
    assert not (r.valid & ~calib.seen("left")).any()                      # nothing measured in empty corners
    mount = CameraMount(rig.cam_forward, rig.baseline / 2, rig.cam_height)
    world = transform(camera_world_pose(*pose, mount, calib.R1), sd.points(r, step=3)[0])
    assert np.median(room.distance_to_surface(world)) < 0.025
    shown = calib.upright(r.left_rect, rig.width)                         # turned back = the camera's own picture
    assert shown.shape == left.shape
    both = shown.any(axis=2)
    assert both.mean() > 0.9 and np.abs(shown[both].astype(float) - left[both]).mean() < 15


def test_impossible_phone_positions_are_refused_with_a_reason():
    with pytest.raises(ValueError, match="above each other"):
        StereoRig(right_higher=0.15).calibration()
    with pytest.raises(ValueError, match="swapped"):
        StereoRig(baseline=-0.12).calibration()
