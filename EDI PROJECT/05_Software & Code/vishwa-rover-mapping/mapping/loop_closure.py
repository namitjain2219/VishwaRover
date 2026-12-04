"""Phase 8.8 - loop closure: "I've been here before" -> straighten the whole path.

Small errors add up; after a lap the end does not meet the start (a wall appears doubled).
  1. KEYFRAMES: keep a frame every 0.5 m or 30 deg of movement.
  2. CANDIDATES: an old keyframe that is near the new one (by the current pose estimate)
     but was taken much earlier (not just the previous few frames).
  3. CHECK: enough ORB feature matches, then ICP must fit the two clouds well.
  4. POSE GRAPH: every frame is a node; neighbours are tied by their measured step, loop pairs by
     the loop measurement. Open3D's optimiser spreads the error over the whole path, like
     straightening a bent necklace by pulling both ends (Choi, Zhou & Koltun, CVPR 2015).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import open3d as o3d

from common.geometry import invert, planar, pose_difference

reg = o3d.pipelines.registration


@dataclass
class LoopSettings:
    keyframe_m: float = 0.5
    keyframe_deg: float = 30.0
    search_m: float = 1.0          # look for old keyframes this close ...
    search_deg: float = 60.0       # ... and facing roughly the same way
    min_gap: int = 6               # at least this many frames apart (not the neighbours)
    min_matches: int = 40          # ORB matches needed before trying ICP
    min_fitness: float = 0.35
    max_rmse_m: float = 0.03

    @classmethod
    def from_config(cls, cfg: dict) -> "LoopSettings":
        c = (cfg.get("mapping", {}) or {}).get("loop_closure", {}) or {}
        return cls(**{k: v for k, v in c.items() if k in cls.__dataclass_fields__})


class KeyframeSelector:
    def __init__(self, s: LoopSettings):
        self.s, self.last = s, None

    def __call__(self, T_world_cam: np.ndarray) -> bool:
        if self.last is None:
            self.last = T_world_cam
            return True
        m, deg = pose_difference(self.last, T_world_cam)
        if m >= self.s.keyframe_m or deg >= self.s.keyframe_deg:
            self.last = T_world_cam
            return True
        return False


def candidates(i: int, poses: list, keyframes: list, s: LoopSettings) -> list:
    """Old keyframes near frame i (planar distance + heading)."""
    xi, yi, hi = planar(poses[i])
    out = []
    for j in keyframes:
        if i - j < s.min_gap:
            continue
        xj, yj, hj = planar(poses[j])
        dh = abs((hi - hj + 180) % 360 - 180)
        d = np.hypot(xi - xj, yi - yj)
        if d <= s.search_m and dh <= s.search_deg:
            out.append((d, j))
    return [j for _, j in sorted(out)]


def edge_transform(P_source: np.ndarray, P_target: np.ndarray) -> np.ndarray:
    """Open3D edge: the move that maps source-camera points into the target camera frame."""
    return invert(P_target) @ P_source


def information(source, target, T: np.ndarray, dist: float = 0.03) -> np.ndarray:
    return reg.get_information_matrix_from_point_clouds(source, target, dist, T)


def optimise(poses: list, odo_edges: list, loop_edges: list, max_corr: float = 0.03) -> list:
    """poses: camera->world 4x4 per frame.  edges: (i, j, T_ij, info) with T_ij mapping
    camera-i points into camera-j.  Returns optimised poses (same order)."""
    g = reg.PoseGraph()
    for P in poses:
        g.nodes.append(reg.PoseGraphNode(P.copy()))
    for i, j, T, info in odo_edges:
        g.edges.append(reg.PoseGraphEdge(i, j, T, info, uncertain=False))
    for i, j, T, info in loop_edges:
        g.edges.append(reg.PoseGraphEdge(i, j, T, info, uncertain=True))
    if loop_edges:
        opt = reg.GlobalOptimizationOption(max_correspondence_distance=max_corr,
                                           edge_prune_threshold=0.25, reference_node=0)
        with o3d.utility.VerbosityContextManager(o3d.utility.VerbosityLevel.Error):
            reg.global_optimization(g, reg.GlobalOptimizationLevenbergMarquardt(),
                                    reg.GlobalOptimizationConvergenceCriteria(), opt)
    return [np.asarray(n.pose).copy() for n in g.nodes]
