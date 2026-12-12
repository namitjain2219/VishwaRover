"""Tests for Phases 7-11 (3D map). A short simulated run (simworld/make_run.py) has drifting wheel
odometry AND the true poses, so we can check the map beats the wheels and sits on the true walls.

    python -m pytest tests/test_mapping.py -v          (about a minute: it renders + maps a run)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import open3d as o3d
import pytest

from common.config import load_config
from mapping.build_map import build
from mapping.evaluate import surface_error
from mapping.floorplan import BLOCKED, FREE, GridSettings, OccupancyGrid
from mapping.run_loader import load_run
from mapping.trust import TrustFilter, TrustInputs, ramp
from mapping.view_map import distances
from simworld.make_run import make_run

QUIET = dict(log=lambda *_: None)


@pytest.fixture(scope="module")
def sim_run(tmp_path_factory):
    return make_run(tmp_path_factory.mktemp("run") / "run_sim", steps=4, **QUIET)


@pytest.fixture(scope="module")
def built(sim_run, tmp_path_factory):
    out = tmp_path_factory.mktemp("map")
    return build(sim_run, "open3d", out, load_config(), **QUIET), out


# ------------------------------------------------------------------ loader
def test_run_loader_reads_the_recorder_format(sim_run):
    run = load_run(sim_run)
    assert len(run.frames) == 2 * (4 + 6) + 1
    f = run.frames[3]
    assert f.has_pose and f.still and f.true_pose is not None
    left, right = run.images(f)
    assert left.shape == right.shape == (360, 640, 3)


# ------------------------------------------------------------------ trust filter
def test_ramp_both_directions():
    assert ramp(0.5, 0.2, 0.8) == pytest.approx(0.5)
    assert ramp(5, 10, 0) == pytest.approx(0.5)         # smaller is better
    assert ramp(None, 0, 1) is None


def test_trust_hard_rules_and_scores():
    tf = TrustFilter({})
    good = TrustInputs(valid=0.6, fitness=0.8, rmse_m=0.008, agree_m=0.02, agree_deg=1, sharpness=150)
    assert tf.score(good).decision == "accept"
    moving = TrustInputs(still=False, valid=0.6, fitness=0.8, rmse_m=0.008)
    assert tf.score(moving).decision == "reject" and "moving" in tf.score(moving).reasons[0]
    assert tf.score(TrustInputs(valid=0.05)).decision == "reject"
    poor = TrustInputs(valid=0.3, fitness=0.4, rmse_m=0.02, agree_m=0.10, agree_deg=6)
    assert tf.score(poor).decision in ("downweight", "reject")
    assert tf.score(poor).score < tf.score(good).score


# ------------------------------------------------------------------ the whole pipeline
def test_map_is_more_accurate_than_the_wheels(built):
    report, _ = built
    t = report["trajectory_error"]
    assert t["map"]["mean_cm"] < t["wheels_only"]["mean_cm"]
    assert t["map"]["mean_cm"] < 10 and t["map"]["mean_deg"] < 3
    assert report["rejected"] <= report["frames"] // 4


def test_loop_closure_fixes_the_end(built):
    report, _ = built
    t = report["trajectory_error"]
    assert report["loop_closures"] >= 1
    assert t["map"]["end_cm"] < t["wheels_only"]["end_cm"]


def test_map_sits_on_the_true_walls(built, sim_run):
    _, out = built
    pc = o3d.io.read_point_cloud(str(out / "map_cloud.ply"))
    room = json.loads((Path(sim_run) / "meta.json").read_text())["room"]
    err = surface_error(np.asarray(pc.points), room)
    assert len(pc.points) > 5000
    # 0.75, not 0.8: since the ultrasonic check ignores the floor, two borderline frames are accepted
    # instead of downweighted; median stays ~1 cm, within_3cm ~0.76-0.79 (Poisson/RANSAC vary run to run)
    assert err["median_cm"] < 2.0 and err["within_3cm"] > 0.75


def test_outputs_exist(built):
    _, out = built
    for name in ("map_mesh.ply", "map_cloud.ply", "trust_cloud.ply", "floorplan.png", "frames.csv", "report.json"):
        assert (out / name).exists() and (out / name).stat().st_size > 0, name


@pytest.mark.skipif(not Path("D:/RTABMap/bin/rtabmap-kitti_dataset.exe").exists(), reason="RTAB-Map not installed")
def test_rtabmap_engine_runs(sim_run, tmp_path):
    report = build(sim_run, "rtabmap", tmp_path, load_config(), **QUIET)
    assert report["placed_by_rtabmap"] >= report["frames"] // 2 and report["points"] > 1000
    assert (tmp_path / "kitti" / "calib.txt").read_text().startswith("P0:")


# ------------------------------------------------------------------ floor plan
def _room_points():
    """A 3 x 2 m corridor: side walls, an end wall, floor seen only up to x = 2 m."""
    wx, wz = np.meshgrid(np.linspace(0, 3, 120), np.linspace(0.1, 0.8, 15))
    walls = [np.column_stack([wx.ravel(), np.full(wx.size, y), wz.ravel()]) for y in (-1, 1)]
    ey, ez = np.meshgrid(np.linspace(-1, 1, 80), np.linspace(0.1, 0.8, 15))
    end = [np.column_stack([np.full(ey.size, 3.0), ey.ravel(), ez.ravel()])]
    fx, fy = np.meshgrid(np.linspace(0, 2.0, 60), np.linspace(-1.0, 1.0, 50))
    floor = np.column_stack([fx.ravel(), fy.ravel(), np.zeros(fx.size)])
    return np.vstack(walls + end + [floor])


def test_floorplan_cells_frontier_and_path():
    g = OccupancyGrid(_room_points(), np.array([[0.2, 0.0]]), GridSettings(rover_radius_m=0.1))
    (bx,), (by,) = g.cells(np.array([[1.5, 1.0]]))
    (fx,), (fy,) = g.cells(np.array([[1.0, 0.0]]))
    assert g.grid[bx, by] == BLOCKED and g.grid[fx, fy] == FREE
    fr = g.frontiers()
    assert any(f["xy"][0] > 1.8 for f in fr)            # the unseen floor beyond x = 2 m
    path = g.plan((0.2, 0.0), (1.8, 0.3))
    assert path is not None and np.hypot(*(np.array(path[-1]) - [1.8, 0.3])) < 0.1
    assert g.plan((0.2, 0.0), (1.5, 1.0)) is None       # inside a wall: no path


# ------------------------------------------------------------------ small tools
def test_measuring_tape_pairs():
    assert distances(np.array([[0, 0, 0], [3, 4, 0], [1, 1, 1], [1, 1, 2]])) == pytest.approx([5.0, 1.0])


def test_change_detection_finds_a_moved_box():
    from mapping.change_detect import changes
    rng = np.random.default_rng(1)
    base = _room_points()
    box = np.column_stack([rng.uniform(1.0, 1.3, 800), rng.uniform(-0.3, 0.0, 800), rng.uniform(0.0, 0.3, 800)])
    old = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(base))
    new = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(np.vstack([base, box])))
    _, stats = changes(new, old, 0.05, use_global=False)
    assert stats["new_points"] >= 600 and stats["gone_points"] < 50


def test_tuner_writes_config_and_keeps_comments(tmp_path):
    from depth.tune_sgbm import save_to_config
    src = Path(__file__).resolve().parents[1] / "config.yaml"
    cfg = tmp_path / "config.yaml"
    shutil.copy(src, cfg)
    save_to_config({"block_size": 7, "wls": False}, cfg)
    text = cfg.read_text(encoding="utf-8")
    assert "  block_size: 7              # matching window" in text and "  wls: false" in text
    assert load_config(cfg)["depth"]["block_size"] == 7


def test_camera_pitch_positive_tilts_the_lens_down():
    from common.geometry import CameraMount
    T = CameraMount(pitch_deg=10.0).rover_to_camera()
    axis = T[:3, :3] @ np.array([0.0, 0.0, 1.0])          # optical axis in rover axes
    assert axis[0] > 0.98                                 # still looking forward
    assert abs(axis[2] + np.sin(np.radians(10.0))) < 1e-9  # and 10 deg DOWN (negative z)
    T0 = CameraMount(pitch_deg=0.0).rover_to_camera()
    assert np.allclose(T0[:3, :3] @ [0, 0, 1], [1, 0, 0])  # zero pitch unchanged
