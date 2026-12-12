"""Where things are: rover pose -> camera pose -> world, as 4x4 matrices.

Frames (same as the ESP32 and simworld):
  WORLD   x = forward from the start spot, y = left, z = up (metres). Home = (0, 0), heading 0.
  ROVER   same axes, attached to the rover centre (the point it spins about).
  CAMERA  OpenCV axes: x = right, y = down, z = forward (out of the lens).

A pose is a 4x4 matrix T that turns a point from a "child" frame into a "parent" frame:
    p_world = T_world_cam @ p_cam        (p as [x, y, z, 1])
Chaining poses = multiplying matrices:  T_world_cam = T_world_rover @ T_rover_cam.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def rover_pose(x: float, y: float, heading_deg: float) -> np.ndarray:
    """4x4 pose of the rover on the floor (rotation about z only)."""
    h = np.radians(heading_deg)
    T = np.eye(4)
    T[:2, :2] = [[np.cos(h), -np.sin(h)], [np.sin(h), np.cos(h)]]
    T[0, 3], T[1, 3] = x, y
    return T


def planar(T: np.ndarray) -> tuple[float, float, float]:
    """(x, y, heading_deg) of a rover pose (drops any small tilt / height)."""
    return float(T[0, 3]), float(T[1, 3]), float(np.degrees(np.arctan2(T[1, 0], T[0, 0])))


def invert(T: np.ndarray) -> np.ndarray:
    """Inverse of a rigid pose (faster + more exact than np.linalg.inv)."""
    out = np.eye(4)
    out[:3, :3] = T[:3, :3].T
    out[:3, 3] = -T[:3, :3].T @ T[:3, 3]
    return out


def transform(T: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Apply pose T to an (N, 3) array of points."""
    return pts @ T[:3, :3].T + T[:3, 3]


def pose_difference(Ta: np.ndarray, Tb: np.ndarray) -> tuple[float, float]:
    """How far apart two poses are: (metres, degrees)."""
    D = invert(Ta) @ Tb
    angle = np.degrees(np.arccos(np.clip((np.trace(D[:3, :3]) - 1) / 2, -1.0, 1.0)))
    return float(np.linalg.norm(D[:3, 3])), float(angle)


@dataclass
class CameraMount:
    """Where the LEFT camera sits on the rover (measure with a tape, put it in config.yaml).

    forward_m  lens ahead of the rover centre      left_m  lens left of the centre line
    height_m   lens above the floor                pitch_deg  + = tilted down towards the floor
    """
    forward_m: float = 0.10
    left_m: float = 0.06
    height_m: float = 0.25
    pitch_deg: float = 0.0

    @classmethod
    def from_config(cls, cfg: dict) -> "CameraMount":
        m = cfg.get("mapping", {}).get("camera_mount", {}) or {}
        return cls(**{k: float(v) for k, v in m.items() if k in cls.__dataclass_fields__})

    def rover_to_camera(self) -> np.ndarray:
        """T_rover_cam: camera (OpenCV axes) inside the rover frame."""
        # camera axes written in rover axes: x(right) = -left, y(down) = -up, z(forward) = forward
        R = np.array([[0.0, 0.0, 1.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0]])
        p = np.radians(self.pitch_deg)       # tilt down = rotate about the camera x axis
        # sign checked: with p > 0 the optical axis (camera z) gets a NEGATIVE rover z component
        tilt = np.array([[1, 0, 0], [0, np.cos(p), np.sin(p)], [0, -np.sin(p), np.cos(p)]])
        T = np.eye(4)
        T[:3, :3] = R @ tilt
        T[:3, 3] = [self.forward_m, self.left_m, self.height_m]
        return T


def rectified_to_camera(R1: np.ndarray) -> np.ndarray:
    """T_cam_rect: depth is computed in the STRAIGHTENED (rectified) left view, which is the real
    left camera turned by the small rotation R1. This undoes that turn."""
    T = np.eye(4)
    T[:3, :3] = np.asarray(R1, float).T
    return T


def camera_world_pose(x: float, y: float, heading_deg: float, mount: CameraMount,
                      R1: np.ndarray | None = None) -> np.ndarray:
    """T_world_rect: rectified-left-camera pose for a rover at (x, y, heading)."""
    T = rover_pose(x, y, heading_deg) @ mount.rover_to_camera()
    return T @ rectified_to_camera(R1) if R1 is not None else T
