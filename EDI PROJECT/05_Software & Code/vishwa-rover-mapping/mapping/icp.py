"""Phase 8.4 - ICP (Iterative Closest Point): fit the new cloud onto the map like a jigsaw piece.

Start from a guess (wheels + gyro, or visual odometry) -> Open3D point-to-plane ICP, coarse then
fine (5 cm, then 2.5 cm search distance) -> fitness (share of points that found a partner) and
RMSE (how far apart the partners still are).

Indoors the rover stays on the floor, so the answer is "flattened" back to x, y, heading
(planar=True): ICP is not allowed to invent a tilt or a jump in height.
A result that moves far from the guess is not believed (max_jump) - the guess is kept instead.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import open3d as o3d

from common.geometry import invert, planar, pose_difference, rover_pose

reg = o3d.pipelines.registration


@dataclass
class ICPResult:
    T: np.ndarray            # refined pose (same meaning as the guess)
    fitness: float           # 0..1, share of points with a partner
    rmse: float              # metres
    moved_m: float           # how far ICP moved the guess
    moved_deg: float
    used: bool               # False = ICP result rejected, T is the guess


def refine(source: o3d.geometry.PointCloud, target: o3d.geometry.PointCloud, T_guess: np.ndarray,
           T_rover_cam: np.ndarray | None = None, planar_only: bool = True,
           distances=(0.06, 0.03), max_jump=(0.25, 12.0), min_fitness: float = 0.2) -> ICPResult:
    """source: new cloud in its CAMERA frame.  target: map cloud in the WORLD frame (with normals).
    T_guess: guessed camera->world pose.  Returns the refined camera->world pose."""
    if len(source.points) < 50 or len(target.points) < 50 or not target.has_normals():
        return ICPResult(T_guess, 0.0, float("inf"), 0.0, 0.0, False)
    T = T_guess.copy()
    res = None
    for d in distances:
        res = reg.registration_icp(source, target, d, T, reg.TransformationEstimationPointToPlane(),
                                   reg.ICPConvergenceCriteria(max_iteration=40))
        T = res.transformation
        if planar_only and T_rover_cam is not None:
            T = flatten(T, T_rover_cam)
    ev = reg.evaluate_registration(source, target, distances[-1], T)
    moved_m, moved_deg = pose_difference(T_guess, T)
    ok = ev.fitness >= min_fitness and moved_m <= max_jump[0] and moved_deg <= max_jump[1]
    return ICPResult(T if ok else T_guess, float(ev.fitness), float(ev.inlier_rmse), moved_m, moved_deg, ok)


def flatten(T_world_cam: np.ndarray, T_rover_cam: np.ndarray) -> np.ndarray:
    """Keep only the floor-plane part (x, y, heading) of a camera pose."""
    T_world_rover = T_world_cam @ invert(T_rover_cam)
    return rover_pose(*planar(T_world_rover)) @ T_rover_cam
