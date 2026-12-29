"""A simulated 3D room seen by the rover's two cameras - with the TRUE distance of every pixel.

Why: depth (Phase 6) and mapping (Phase 8) must be tested for ACCURACY, not just "it runs".
This renderer ray-traces a room (walls, floor, ceiling, boxes) so we know the exact answer.

Coordinates (same as the ESP32): WORLD x = forward from the start, y = left, z = up (metres).
Rover heading 0 = facing +x, positive = turned left. Cameras: OpenCV convention
(x right, y down, z forward), mounted `cam_height` m up, `baseline` m apart, at the rover centre.

Surfaces carry a 3-D "solid texture" (random detail at 4 cm + 20 cm), like posters, wood and
fabric - so stereo can match. One wall can be made PLAIN (no texture) on purpose, because real
white walls are where stereo fails; the trust filter / AI-depth ideas need that case.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np
from scipy.ndimage import map_coordinates


@dataclass
class Box:
    lo: tuple          # (x0, y0, z0)
    hi: tuple          # (x1, y1, z1)
    plain: bool = False
    tint: tuple = (1.0, 1.0, 1.0)


@dataclass
class Room:
    lo: tuple = (-1.0, -2.0, 0.0)
    hi: tuple = (4.0, 2.0, 2.4)
    boxes: list = field(default_factory=lambda: [
        Box((1.6, -0.9, 0.0), (2.1, -0.4, 0.6), tint=(0.7, 0.9, 1.2)),     # box on the right
        Box((2.4, 0.5, 0.0), (2.8, 1.1, 0.9), tint=(1.2, 0.9, 0.7)),       # taller box on the left
        Box((0.3, 1.3, 0.0), (0.9, 2.0, 0.75), tint=(0.9, 1.1, 0.9)),      # table-like block, left wall
    ])
    plain_wall: str | None = "back"     # "back" (x = hi), or None: one textureless wall
    seed: int = 7

    def __post_init__(self):
        rng = np.random.default_rng(self.seed)
        self.lo, self.hi = np.array(self.lo, float), np.array(self.hi, float)
        # solid texture grids covering the room (+ margin): fine 4 cm and coarse 20 cm detail
        self._g0 = self.lo - 0.5
        ext = self.hi - self.lo + 1.0
        self._fine = rng.random(tuple((ext / 0.04).astype(int) + 2)).astype(np.float32)
        self._coarse = rng.random(tuple((ext / 0.20).astype(int) + 2)).astype(np.float32)

    # ------------------------------------------------------------------ ray casting
    def cast(self, origin: np.ndarray, dirs: np.ndarray):
        """origin (3,), dirs (N,3) -> distance t along dirs (N,), surface id (N,)  (-1 room, k box)."""
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = 1.0 / dirs
            t1, t2 = (self.lo - origin) * inv, (self.hi - origin) * inv
            t_room = np.minimum(np.maximum(t1, t2), np.inf).min(axis=1)      # leaving the room (camera inside)
            t_best, sid = t_room, np.full(len(dirs), -1)
            for k, b in enumerate(self.boxes):
                a1, a2 = (np.array(b.lo) - origin) * inv, (np.array(b.hi) - origin) * inv
                near = np.minimum(a1, a2).max(axis=1)
                far = np.maximum(a1, a2).min(axis=1)
                hit = (near <= far) & (near > 1e-6) & (near < t_best)
                t_best = np.where(hit, near, t_best)
                sid = np.where(hit, k, sid)
        return t_best, sid

    def surface_colour(self, pts: np.ndarray, sid: np.ndarray) -> np.ndarray:
        """Brightness 0-255 (as BGR) of the hit points."""
        f = (pts - self._g0) / 0.04
        c = (pts - self._g0) / 0.20
        fine = map_coordinates(self._fine, f.T, order=1, mode="nearest")
        coarse = map_coordinates(self._coarse, c.T, order=1, mode="nearest")
        v = 40 + 150 * coarse + 60 * fine
        bgr = np.repeat(v[:, None], 3, axis=1)
        for k, b in enumerate(self.boxes):
            m = sid == k
            bgr[m] *= np.array(b.tint)[None, :]
            if b.plain:
                bgr[m] = 200
        if self.plain_wall == "back":                       # the far wall is plain white paint
            bgr[(sid == -1) & (np.abs(pts[:, 0] - self.hi[0]) < 1e-3)] = 215
        floor = (sid == -1) & (np.abs(pts[:, 2] - self.lo[2]) < 1e-3)
        bgr[floor] *= np.array([0.8, 0.9, 1.1])             # brownish floor
        return np.clip(bgr, 0, 255)

    def inside_free_space(self, x: float, y: float, margin: float = 0.25) -> bool:
        if not (self.lo[0] + margin < x < self.hi[0] - margin and self.lo[1] + margin < y < self.hi[1] - margin):
            return False
        return not any(b.lo[0] - margin < x < b.hi[0] + margin and b.lo[1] - margin < y < b.hi[1] + margin
                       for b in self.boxes)

    def distance_to_surface(self, pts: np.ndarray) -> np.ndarray:
        """Distance (m) from each point to the nearest TRUE surface (for map-accuracy tests)."""
        d_room = np.minimum(np.abs(pts - self.lo), np.abs(pts - self.hi)).min(axis=1)
        best = d_room
        for b in self.boxes:
            lo, hi = np.array(b.lo), np.array(b.hi)
            outside = np.maximum(np.maximum(lo - pts, pts - hi), 0)
            d_out = np.linalg.norm(outside, axis=1)
            inside = np.all((pts >= lo) & (pts <= hi), axis=1)
            d_in = np.minimum(pts - lo, hi - pts).min(axis=1)
            best = np.minimum(best, np.where(inside, d_in, d_out))
        return best


# ---------------------------------------------------------------------------- cameras
@dataclass
class StereoRig:
    width: int = 640
    height: int = 360
    fx: float = 500.0
    baseline: float = 0.12
    cam_height: float = 0.25
    cam_forward: float = 0.10          # cameras sit 10 cm ahead of the rover centre
    right_higher: float = 0.0          # right lens this much above the left one (two phones: up to a few cm)

    @property
    def K(self) -> np.ndarray:
        return np.array([[self.fx, 0, self.width / 2 - 0.5], [0, self.fx, self.height / 2 - 0.5], [0, 0, 1]])

    def camera_to_world(self, x, y, heading_deg, side="left") -> np.ndarray:
        """4x4 pose of a camera (OpenCV axes) in the world, for a rover at (x, y, heading)."""
        h = np.radians(heading_deg)
        fwd, left, up = np.array([np.cos(h), np.sin(h), 0]), np.array([-np.sin(h), np.cos(h), 0]), np.array([0, 0, 1.0])
        R = np.column_stack([-left, -up, fwd])                # columns: cam x (right), y (down), z (forward)
        lateral = self.baseline / 2 if side == "left" else -self.baseline / 2
        t = np.array([x, y, 0]) + fwd * self.cam_forward + left * lateral + up * self.cam_height
        if side == "right":
            t = t + up * self.right_higher
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = R, t
        return T

    def calibration(self):
        """A StereoCalibration for this perfect (no lens bend) rig."""
        from calibration.stereo_model import StereoCalibration, straighten
        K, D = self.K, np.zeros(5)
        R, T = np.eye(3), np.array([[-self.baseline], [self.right_higher], [0.0]])
        size = (self.width, self.height)
        R1, R2, P1, P2, Q, out = straighten(K, D, K, D, size, R, T)
        E = np.array([[0, -T[2, 0], T[1, 0]], [T[2, 0], 0, -T[0, 0]], [-T[1, 0], T[0, 0], 0]]) @ R
        F = np.linalg.inv(K).T @ E @ np.linalg.inv(K)
        return StereoCalibration(K, D.reshape(1, 5), K.copy(), D.reshape(1, 5), R, T, E, F, R1, R2, P1, P2, Q,
                                 self.width, self.height, board="simulated rig", created="sim",
                                 out_width=out[0], out_height=out[1])


def render(room: Room, rig: StereoRig, x, y, heading_deg, side="left", noise=2.0, seed=None):
    """Returns (BGR image uint8, true depth float32 in metres) for one camera."""
    T = rig.camera_to_world(x, y, heading_deg, side)
    u, v = np.meshgrid(np.arange(rig.width), np.arange(rig.height))
    cam_dirs = np.stack([(u - rig.K[0, 2]) / rig.fx, (v - rig.K[1, 2]) / rig.fx, np.ones_like(u, float)], -1).reshape(-1, 3)
    world_dirs = cam_dirs @ T[:3, :3].T                       # z = 1 in camera -> t equals depth
    t, sid = room.cast(T[:3, 3], world_dirs)
    pts = T[:3, 3] + world_dirs * t[:, None]
    bgr = room.surface_colour(pts, sid).reshape(rig.height, rig.width, 3)
    rng = np.random.default_rng(seed)
    img = np.clip(bgr + rng.normal(0, noise, bgr.shape), 0, 255).astype(np.uint8)
    return img, t.reshape(rig.height, rig.width).astype(np.float32)
