"""Phase 11 - map the same room twice: what moved?

    python -m mapping.change_detect results/run_monday results/run_tuesday

1. Line the two maps up. Two runs may start from slightly different spots, so:
   global registration (FPFH shape descriptors + RANSAC) for a rough fit, then ICP for the fine fit.
2. For every point of the NEW map: distance to the nearest point of the OLD map.
   More than 5 cm away -> something appeared or moved there (red). The same is done the other
   way round for things that disappeared (blue).
3. Saves changes.ply (grey = same, red = new, blue = gone) and prints how much changed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import open3d as o3d

reg = o3d.pipelines.registration


def _features(pc, voxel):
    pc = pc.voxel_down_sample(voxel)
    pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=voxel * 2, max_nn=30))
    f = reg.compute_fpfh_feature(pc, o3d.geometry.KDTreeSearchParamHybrid(radius=voxel * 5, max_nn=100))
    return pc, f


def align(new: o3d.geometry.PointCloud, old: o3d.geometry.PointCloud, voxel: float = 0.05,
          use_global: bool = True) -> tuple[np.ndarray, float]:
    """4x4 that moves `new` onto `old`, and the ICP fitness."""
    T = np.eye(4)
    if use_global:
        a, fa = _features(new, voxel)
        b, fb = _features(old, voxel)
        res = reg.registration_ransac_based_on_feature_matching(
            a, b, fa, fb, True, voxel * 1.5, reg.TransformationEstimationPointToPoint(False), 3,
            [reg.CorrespondenceCheckerBasedOnEdgeLength(0.9), reg.CorrespondenceCheckerBasedOnDistance(voxel * 1.5)],
            reg.RANSACConvergenceCriteria(100000, 0.999))
        T = res.transformation
    old_n = o3d.geometry.PointCloud(old)
    old_n.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.06, max_nn=30))
    icp = reg.registration_icp(new, old_n, 0.05, T, reg.TransformationEstimationPointToPlane())
    return icp.transformation, float(icp.fitness)


def changes(new: o3d.geometry.PointCloud, old: o3d.geometry.PointCloud, threshold_m: float = 0.05,
            use_global: bool = True) -> tuple[o3d.geometry.PointCloud, dict]:
    T, fit = align(new, old, use_global=use_global)
    new = o3d.geometry.PointCloud(new).transform(T)
    d_new = np.asarray(new.compute_point_cloud_distance(old))
    d_old = np.asarray(old.compute_point_cloud_distance(new))
    appeared, gone = d_new > threshold_m, d_old > threshold_m
    out = o3d.geometry.PointCloud()
    pts = np.vstack([np.asarray(new.points), np.asarray(old.points)[gone]])
    col = np.vstack([np.where(appeared[:, None], [[0.9, 0.1, 0.1]], [[0.6, 0.6, 0.6]]),
                     np.tile([[0.1, 0.3, 0.95]], (int(gone.sum()), 1))])
    out.points, out.colors = o3d.utility.Vector3dVector(pts), o3d.utility.Vector3dVector(col)
    stats = {"alignment_fitness": round(fit, 3), "new_points": int(appeared.sum()),
             "gone_points": int(gone.sum()), "changed_share": round(float(appeared.mean()), 4),
             "threshold_cm": threshold_m * 100}
    return out, stats


def main() -> None:
    ap = argparse.ArgumentParser(description="What changed between two maps of the same place?")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--threshold-cm", type=float, default=5.0)
    ap.add_argument("--view", action="store_true")
    args = ap.parse_args()
    old = o3d.io.read_point_cloud(str(Path(args.old) / "map_cloud.ply"))
    new = o3d.io.read_point_cloud(str(Path(args.new) / "map_cloud.ply"))
    pc, stats = changes(new, old, args.threshold_cm / 100)
    out = Path(args.new) / "changes.ply"
    o3d.io.write_point_cloud(str(out), pc)
    (Path(args.new) / "changes.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2), f"\nsaved {out}  (red = new / moved, blue = gone)")
    if args.view:
        o3d.visualization.draw_geometries([pc])


if __name__ == "__main__":
    main()
