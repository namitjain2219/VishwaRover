"""Synthetic stereo photos of the calibration board, made with KNOWN lens numbers.

Used by the tests (does calibrate.py get the true numbers back?) and by --simulate.
The fake cameras have real-world problems on purpose: barrel lens bend, slightly different
focal lengths, the right camera a little rotated, sensor noise and slight blur.

How a photo is made:
  1. pick a board pose (tilted, at 0.5-1.6 m, anywhere in the view)
  2. a homography maps the flat board picture into an IDEAL (no lens bend) camera image
  3. a pixel map adds the lens bend (each real pixel looks up where it comes from in the ideal image)
"""
from __future__ import annotations

import cv2
import numpy as np

SIZE = (1280, 720)
TRUTH = {
    "K1": np.array([[900.0, 0, 642.0], [0, 900.0, 358.0], [0, 0, 1]]),
    "D1": np.array([-0.22, 0.07, 0.0008, -0.0005, -0.01]),
    "K2": np.array([[905.0, 0, 636.0], [0, 905.0, 362.0], [0, 0, 1]]),
    "D2": np.array([-0.20, 0.06, -0.0006, 0.0004, -0.008]),
    "R": cv2.Rodrigues(np.array([0.004, -0.006, 0.002]))[0],   # right camera slightly rotated
    "T": np.array([[-0.150], [0.0015], [0.0010]]),               # 150 mm baseline
}


def distortion_map(K, D, size):
    """For every pixel of the REAL (bent) image: where it comes from in the ideal image."""
    w, h = size
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    pts = np.stack([xs.ravel(), ys.ravel()], axis=1).reshape(-1, 1, 2)
    ideal = cv2.undistortPointsIter(pts, K, D, None, K,
                                    (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 30, 1e-6))
    ideal = ideal.reshape(h, w, 2)
    return ideal[..., 0].astype(np.float32), ideal[..., 1].astype(np.float32)


class SyntheticStereo:
    def __init__(self, board, truth: dict | None = None, size=SIZE, px_per_mm=3.0, seed=0):
        self.board = board
        self.truth = truth or TRUTH
        self.size = size
        self.ppm = px_per_mm
        self.rng = np.random.default_rng(seed)
        self.tex = board.render(px_per_mm, margin_squares=0.6)
        self.origin = board.render_origin_px(px_per_mm, margin_squares=0.6)
        t = self.truth
        self.maps = {"left": distortion_map(t["K1"], t["D1"], size),
                     "right": distortion_map(t["K2"], t["D2"], size)}

    # ---------------- poses ----------------
    def random_pose(self):
        """Board pose in the LEFT camera: rotation vector + translation (metres)."""
        K = self.truth["K1"]
        w, h = self.size
        ang = np.radians([self.rng.uniform(-35, 35), self.rng.uniform(-35, 35), self.rng.uniform(-15, 15)])
        Rb = cv2.Rodrigues(ang)[0]                                       # tilt the board
        z = self.rng.uniform(0.55, 1.5)
        u, v = self.rng.uniform(0.25 * w, 0.75 * w), self.rng.uniform(0.25 * h, 0.75 * h)
        centre = np.linalg.inv(K) @ np.array([u, v, 1.0]) * z           # board centre on that viewing ray
        half = np.array([self.board.cols - 1, self.board.rows - 1, 0]) * self.board.square / 2
        t = centre - Rb @ half
        return cv2.Rodrigues(Rb)[0], t.reshape(3, 1)

    def _cam_pose(self, side, rvec, tvec):
        Rb = cv2.Rodrigues(rvec)[0]
        if side == "left":
            return Rb, tvec
        R, T = self.truth["R"], self.truth["T"]
        return R @ Rb, R @ tvec + T

    # ---------------- drawing ----------------
    def render(self, side, rvec, tvec, texture=None, origin=None, noise=2.0):
        """One camera's photo, or None if part of the board is outside the picture / behind."""
        K = self.truth["K1" if side == "left" else "K2"]
        D = self.truth["D1" if side == "left" else "D2"]
        Rc, tc = self._cam_pose(side, rvec, tvec)
        w, h = self.size
        if texture is None:                         # board photo: every corner must be visible
            img_pts, _ = cv2.projectPoints(self.board.all_obj.astype(np.float64), cv2.Rodrigues(Rc)[0], tc, K, D)
            p = img_pts.reshape(-1, 2)
            cam = (Rc @ self.board.all_obj.T.astype(np.float64) + tc)
            if (cam[2] <= 0.1).any() or p[:, 0].min() < 15 or p[:, 1].min() < 15 or p[:, 0].max() > w - 15 or p[:, 1].max() > h - 15:
                return None
        tex = self.tex if texture is None else texture
        ox, oy = self.origin if origin is None else origin
        s = 1.0 / (self.ppm * 1000.0)                # texture pixel -> metres on the board
        tex2board = np.array([[s, 0, -ox * s], [0, s, -oy * s], [0, 0, 1]])
        H = K @ np.column_stack([Rc[:, 0], Rc[:, 1], tc.ravel()]) @ tex2board
        ideal = cv2.warpPerspective(tex, H, (w, h), flags=cv2.INTER_LINEAR, borderValue=150)
        mx, my = self.maps[side]
        img = cv2.remap(ideal, mx, my, cv2.INTER_LINEAR, borderValue=150)
        img = cv2.GaussianBlur(img, (0, 0), 0.6)
        img = np.clip(img.astype(np.float32) + self.rng.normal(0, noise, img.shape), 0, 255).astype(np.uint8)
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    def pairs(self, n: int, max_tries: int = 2000):
        """n stereo pairs where both cameras see the whole board."""
        out = []
        for _ in range(max_tries):
            if len(out) >= n:
                break
            rvec, tvec = self.random_pose()
            left = self.render("left", rvec, tvec)
            right = self.render("right", rvec, tvec) if left is not None else None
            if left is not None and right is not None:
                out.append((left, right))
        return out

    def scene_pair(self, distance_m=2.0, seed=1):
        """A textured wall straight ahead (not a board) - for the rectification health check."""
        rng = np.random.default_rng(seed)
        tex = cv2.resize(rng.integers(0, 255, (60, 100), dtype=np.uint8), (3000, 1800), interpolation=cv2.INTER_CUBIC)
        for _ in range(250):
            x, y = int(rng.integers(0, 3000)), int(rng.integers(0, 1800))
            cv2.circle(tex, (x, y), int(rng.integers(6, 40)), int(rng.integers(0, 255)), -1)
        half_w, half_h = 1500 / (self.ppm * 1000), 900 / (self.ppm * 1000)
        rvec = np.zeros((3, 1))
        tvec = np.array([[-half_w + 0.075], [-half_h], [distance_m]])  # centred between the cameras
        return (self.render("left", rvec, tvec, tex, (0, 0)), self.render("right", rvec, tvec, tex, (0, 0)))
