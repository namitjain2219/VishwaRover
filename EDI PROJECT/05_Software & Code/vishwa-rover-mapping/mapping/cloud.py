"""Phase 7.1 - depth picture + colours -> a clean Open3D point cloud.

  every valid pixel -> (X, Y, Z) = ((u-cx) Z/f, (v-cy) Z/f, Z)      (done in depth/stereo_depth.py)
  -> voxel down-sampling (keep one point per 2 cm cube: ~10x smaller)
  -> outlier removal (drop dots floating alone in the air)
"""
from __future__ import annotations

import numpy as np
import open3d as o3d

from common.geometry import transform


def make_cloud(pts: np.ndarray, rgb: np.ndarray | None = None) -> o3d.geometry.PointCloud:
    pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(np.asarray(pts, dtype=np.float64)))
    if rgb is not None and len(rgb):
        pc.colors = o3d.utility.Vector3dVector(np.asarray(rgb, dtype=np.float64))
    return pc


def clean(pc: o3d.geometry.PointCloud, voxel_m: float = 0.02, neighbours: int = 20,
          std_ratio: float = 2.0) -> o3d.geometry.PointCloud:
    if voxel_m > 0:
        pc = pc.voxel_down_sample(voxel_m)
    if neighbours > 0 and len(pc.points) > neighbours:
        pc, _ = pc.remove_statistical_outlier(nb_neighbors=neighbours, std_ratio=std_ratio)
    return pc


def frame_cloud(depth_engine, result, voxel_m: float = 0.02, step: int = 2) -> o3d.geometry.PointCloud:
    """Cloud of one stereo frame, in the (rectified left) camera frame, cleaned."""
    pts, rgb = depth_engine.points(result, step=step)
    return clean(make_cloud(pts, rgb), voxel_m)


def to_world(pc: o3d.geometry.PointCloud, T_world_cam: np.ndarray) -> o3d.geometry.PointCloud:
    out = o3d.geometry.PointCloud(pc)
    out.transform(T_world_cam)
    return out


def with_normals(pc: o3d.geometry.PointCloud, radius_m: float) -> o3d.geometry.PointCloud:
    pc.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=radius_m, max_nn=30))
    return pc


def points_of(pc: o3d.geometry.PointCloud, T: np.ndarray | None = None) -> np.ndarray:
    p = np.asarray(pc.points)
    return transform(T, p) if T is not None else p
