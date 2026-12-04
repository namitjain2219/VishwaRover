"""Phase 8.R2 + 8.R3 - build the map with RTAB-Map (Path R) and bring the results back.

    python -m mapping.build_map <run folder> --engine rtabmap

  1 export the run in KITTI layout              (rtabmap_export.py)
  2 rtabmap-kitti_dataset  -> rtabmap.db        (its own stereo, visual odometry, loop closure)
  3 rtabmap-export         -> cloud, mesh, camera poses
  4 move everything into OUR world frame (start spot = 0,0) so both engines can be compared,
    then the same floor plan + report as our own pipeline

RTAB-Map can't use our wheel odometry in this mode: when its visual odometry is lost (plain wall)
it skips frames - the report says how many. Settings: config.yaml -> mapping: rtabmap_params.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
import open3d as o3d

from common.geometry import invert, planar, rectified_to_camera, rover_pose
from mapping.floorplan import GridSettings, OccupancyGrid
from mapping.rtabmap_export import export_kitti
from mapping.run_loader import camera_mount, load_calibration

DEFAULT_PARAMS = {                     # stop-and-shoot = big steps between photos: frame-to-frame odometry
    "Rtabmap/DetectionRate": "0",      # process every frame
    "Odom/Strategy": "1",              # frame-to-frame
    "Odom/ResetCountdown": "1",        # lost -> restart from the last pose at once
    "Vis/MinInliers": "12",
    "Vis/CorType": "0",
    "GFTT/MinDistance": "5",
}


def _exe(cfg: dict, name: str) -> Path:
    exe = Path((cfg.get("mapping", {}) or {}).get("rtabmap_bin", "D:/RTABMap/bin")) / f"{name}.exe"
    if not exe.exists():
        exe = Path(shutil.which(name) or exe)
    if not exe.exists():
        raise FileNotFoundError(f"{exe} not found - install RTAB-Map or set mapping.rtabmap_bin in config.yaml")
    return exe


def _quat_pose(x, y, z, qx, qy, qz, qw) -> np.ndarray:
    n = np.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    T = np.eye(4)
    T[:3, :3] = [[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                 [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                 [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]]
    T[:3, 3] = [x, y, z]
    return T


def read_camera_poses(path: Path) -> dict:
    """{export index: 4x4 camera pose in RTAB-Map's world} from rtabmap_camera_poses.txt (format 10)."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        v = [float(t) for t in line.split()]
        out[int(round(v[0]))] = _quat_pose(*v[1:8])
    return out


def build_with_rtabmap(run, cfg: dict, out: Path, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    kitti, work = out / "kitti", out / "rtabmap"
    exp = export_kitti(run, cfg, kitti, log=log)
    params = dict(DEFAULT_PARAMS)
    params.update({k: str(v) for k, v in ((cfg.get("mapping", {}) or {}).get("rtabmap_params", {}) or {}).items()})
    cmd = [str(_exe(cfg, "rtabmap-kitti_dataset")), "--output", str(work), "--color", "--quiet"]
    for k, v in params.items():
        cmd += [f"--{k}", v]
    log("running RTAB-Map ...")
    subprocess.run(cmd + [str(kitti)], check=True, capture_output=True, text=True)
    subprocess.run([str(_exe(cfg, "rtabmap-export")), "--cloud", "--mesh", "--poses_camera", "--poses_format", "10",
                    "--output_dir", str(work), str(work / "rtabmap.db")], check=True, capture_output=True, text=True)
    poses = read_camera_poses(work / "rtabmap_camera_poses.txt")
    if not poses:
        raise RuntimeError("RTAB-Map produced no poses (visual odometry lost from the start?)")
    # RTAB-Map's world starts at its first camera; ours starts at the rover's home spot
    calib = load_calibration(run, cfg)
    T_rover_cam = camera_mount(run, cfg).rover_to_camera() @ rectified_to_camera(calib.R1)
    frames = {f.idx: f for f in run.frames}
    k0 = min(poses)
    f0 = frames[exp["kept"][k0]]
    T_our0 = (rover_pose(f0.x, f0.y, f0.heading_deg) if f0.has_pose else np.eye(4)) @ T_rover_cam
    A = T_our0 @ invert(poses[k0])                               # RTAB-Map world -> our world
    cloud = o3d.io.read_point_cloud(str(work / "rtabmap_cloud.ply")).transform(A)
    mesh = o3d.io.read_triangle_mesh(str(work / "rtabmap_mesh.ply")).transform(A)
    o3d.io.write_point_cloud(str(out / "map_cloud.ply"), cloud)
    o3d.io.write_triangle_mesh(str(out / "map_mesh.ply"), mesh)
    mapped = {exp["kept"][k]: A @ P for k, P in poses.items()}
    path = np.array([planar(T @ invert(T_rover_cam))[:2] for _, T in sorted(mapped.items())])
    report = {"run": run.name, "engine": "rtabmap", "folder": str(out), "frames": len(run.frames),
              "exported": exp["frames"], "placed_by_rtabmap": len(poses), "points": len(cloud.points),
              "triangles": len(mesh.triangles)}
    if len(cloud.points):
        grid = OccupancyGrid(np.asarray(cloud.points), path, GridSettings.from_config(cfg))
        fr = grid.frontiers()
        cv2.imwrite(str(out / "floorplan.png"), grid.render(path, fr))
        report.update({"floor": grid.stats(), "frontiers": fr[:10]})
    if run.has_truth:
        from mapping.evaluate import _errors
        idx = sorted(mapped)
        est = [planar(mapped[i] @ invert(T_rover_cam)) for i in idx]
        report["trajectory_error"] = {"map": _errors(est, [frames[i].true_pose for i in idx])}
    report["seconds"] = round(time.time() - t0, 1)
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
