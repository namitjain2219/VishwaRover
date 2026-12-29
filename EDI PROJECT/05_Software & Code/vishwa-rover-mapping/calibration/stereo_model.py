"""The stereo calibration result: load / save it, and use it to straighten (rectify) image pairs.

Saved as calibration/stereo_params.yml (OpenCV FileStorage YAML - readable from Python and C++).

What the numbers mean (plain words):
  K1, K2   camera matrix: focal length (fx, fy in pixels) and image centre (cx, cy)
  D1, D2   lens-bend (distortion) numbers
  R, T     how the right camera sits relative to the left (rotation, and shift in METRES)
           -> baseline = length of T = distance between the cameras
  R1, R2   small rotations that make both cameras "look" exactly parallel
  P1, P2   camera matrices AFTER straightening (same focal length; P2 holds the baseline)
  Q        turns (x, y, disparity) into a 3D point - used by the depth code (Phase 6)

After rectify(): a point appears on the SAME ROW in the left and right image, so depth =
focal_px * baseline_m / disparity.

Two phones side by side are often NOT at the same height. Then the straightened pictures are tilted
(the line between the lenses becomes the row direction). See straighten().
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from common.config import ROOT

DEFAULT_PATH = ROOT / "calibration" / "stereo_params.yml"
MATRICES = ["K1", "D1", "K2", "D2", "R", "T", "E", "F", "R1", "R2", "P1", "P2", "Q"]
SHAPES = {"T": (3, 1), "P1": (3, 4), "P2": (3, 4), "Q": (4, 4), "D1": None, "D2": None}      # all others 3 x 3
DAMAGED = ("the calibration file is damaged. In the start.py menu, choose "
           "'Calibrate again from the newest saved photos'.")
TILT_FREE_DEG = 2.0            # up to this tilt the normal crop is fine


def tilt_deg(R1: np.ndarray) -> float:
    """How far straightening turns the left picture (0 = both lenses at the same height)."""
    return float(np.degrees(np.arctan2(R1[1, 0], R1[0, 0])))


def straighten(K1, D1, K2, D2, size, R, T):
    """Returns (R1, R2, P1, P2, Q, (width, height) of the straightened pictures).

    OpenCV keeps the picture size and crops until no empty corner is left. With lenses at different
    heights the pictures are tilted, and that crop zooms in so far that hardly any depth is left
    (5 cm height difference on 12 cm: 2 % of the picture instead of 44 %). So for a tilted pair we keep
    the zoom of the camera and make the straightened picture big enough for the whole left picture.
    The empty corners are masked out by the depth code (StereoCalibration.seen).
    """
    side, down = float(np.ravel(T)[0]), float(np.ravel(T)[1])
    if abs(down) >= abs(side):
        raise ValueError("the lenses are more above each other than side by side. Put the phones further apart "
                         "sideways: the sideways distance must be bigger than the height difference.")
    if side > 0:
        raise ValueError("left and right are swapped. Swap left_source and right_source in config.yaml "
                         "(left = seen from behind the rover), then take new calibration photos.")
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(K1, D1, K2, D2, size, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    if abs(tilt_deg(R1)) <= TILT_FREE_DEG:
        return R1, R2, P1, P2, Q, tuple(size)
    w, h = size
    xs, ys = np.linspace(0, w - 1, 40), np.linspace(0, h - 1, 40)
    border = np.concatenate([np.column_stack([xs, 0 * xs]), np.column_stack([xs, 0 * xs + h - 1]),
                             np.column_stack([0 * ys, ys]), np.column_stack([0 * ys + w - 1, ys])])
    rays = cv2.undistortPoints(border.reshape(-1, 1, 2), K1, D1, R=R1).reshape(-1, 2)
    f = float(K1[0, 0] + K1[1, 1] + K2[0, 0] + K2[1, 1]) / 4
    lo, hi = rays.min(axis=0), rays.max(axis=0)
    out = tuple(int(min(np.ceil(f * d / 2) * 2, 2 * max(size))) for d in hi - lo)
    tx = P2[0, 3] / P2[0, 0]                                         # minus the distance between the lenses
    P1 = np.array([[f, 0, -f * lo[0], 0], [0, f, -f * lo[1], 0], [0, 0, 1.0, 0]])
    P2 = P1.copy()
    P2[0, 3] = tx * f
    Q = np.array([[1.0, 0, 0, -P1[0, 2]], [0, 1.0, 0, -P1[1, 2]], [0, 0, 0, f], [0, 0, -1.0 / tx, 0]])
    return R1, R2, P1, P2, Q, out


@dataclass
class StereoCalibration:
    K1: np.ndarray
    D1: np.ndarray
    K2: np.ndarray
    D2: np.ndarray
    R: np.ndarray
    T: np.ndarray
    E: np.ndarray
    F: np.ndarray
    R1: np.ndarray
    R2: np.ndarray
    P1: np.ndarray
    P2: np.ndarray
    Q: np.ndarray
    width: int
    height: int
    rms_stereo: float = 0.0
    rms_left: float = 0.0
    rms_right: float = 0.0
    row_error_px: float = 0.0
    board: str = ""
    created: str = ""
    out_width: int = 0           # size of the STRAIGHTENED pictures (0 = same as the camera picture)
    out_height: int = 0
    _maps: dict = field(default_factory=dict, repr=False)

    # ---------------- handy numbers ----------------
    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    @property
    def out_size(self) -> tuple[int, int]:
        return self.out_width or self.width, self.out_height or self.height

    @property
    def tilted(self) -> bool:
        return abs(tilt_deg(self.R1)) > TILT_FREE_DEG

    @property
    def right_higher_m(self) -> float:
        """How much the right lens sits above the left one (minus = lower), seen by a level left camera."""
        return float((self.R.T @ np.reshape(self.T, (3, 1)))[1, 0])

    @property
    def baseline_m(self) -> float:
        return float(np.linalg.norm(self.T))

    @property
    def focal_px(self) -> float:
        """Focal length after rectification (same for both cameras)."""
        return float(self.P1[0, 0])

    def depth_from_disparity(self, disparity_px):
        """distance (m) = focal (px) x baseline (m) / disparity (px)."""
        return self.focal_px * self.baseline_m / np.asarray(disparity_px, dtype=np.float64)

    # ---------------- straightening ----------------
    def _rect_maps(self):
        if not self._maps:
            for side, K, D, Rr, P in (("left", self.K1, self.D1, self.R1, self.P1),
                                      ("right", self.K2, self.D2, self.R2, self.P2)):
                self._maps[side] = cv2.initUndistortRectifyMap(K, D, Rr, P, self.out_size, cv2.CV_16SC2)
        return self._maps

    def rectify(self, left: np.ndarray, right: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Straighten a stereo pair (removes lens bend + lines up the rows)."""
        for name, img in (("left", left), ("right", right)):
            if img is None or (img.shape[1], img.shape[0]) != self.size:
                got = None if img is None else (img.shape[1], img.shape[0])
                raise ValueError(f"{name} image is {got}, calibration was made at {self.size} - "
                                 "use the same camera stream/resolution as during calibration")
        maps = self._rect_maps()
        out = []
        for side, img in (("left", left), ("right", right)):
            m1, m2 = maps[side]
            out.append(cv2.remap(img, m1, m2, cv2.INTER_LINEAR))
        return out[0], out[1]

    def seen(self, side: str, margin: int = 4) -> np.ndarray:
        """True where the straightened picture really shows something (False = empty corner of a tilted pair)."""
        xy = self._rect_maps()[side][0]
        ok = (xy[..., 0] >= 0) & (xy[..., 0] < self.width - 1) & (xy[..., 1] >= 0) & (xy[..., 1] < self.height - 1)
        ok = cv2.copyMakeBorder(ok.astype(np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
        return cv2.erode(ok, np.ones((2 * margin + 1,) * 2, np.uint8))[1:-1, 1:-1].astype(bool)

    def upright(self, img: np.ndarray, width: int) -> np.ndarray:
        """Turns a straightened left picture back to how the camera saw it (for people, not for measuring)."""
        k = width / self.width
        K = np.diag([k, k, 1.0]) @ self.K1
        H = K @ self.R1.T @ np.linalg.inv(self.P1[:, :3])
        return cv2.warpPerspective(img, H, (width, round(self.height * k)), flags=cv2.INTER_NEAREST)

    def rectify_points(self, pts: np.ndarray, side: str) -> np.ndarray:
        """Where image points land after straightening (pixels)."""
        K, D, Rr, P = (self.K1, self.D1, self.R1, self.P1) if side == "left" else (self.K2, self.D2, self.R2, self.P2)
        return cv2.undistortPoints(pts.reshape(-1, 1, 2).astype(np.float64), K, D, R=Rr, P=P).reshape(-1, 2)

    # ---------------- save / load ----------------
    def save(self, path: Path | None = None) -> Path:
        path = Path(path) if path else DEFAULT_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        fs = cv2.FileStorage(str(path), cv2.FILE_STORAGE_WRITE)
        for name in MATRICES:
            fs.write(name, np.asarray(getattr(self, name), dtype=np.float64))
        for name in ("width", "height", "out_width", "out_height"):
            fs.write(name, int(getattr(self, name)))
        for name in ("rms_stereo", "rms_left", "rms_right", "row_error_px"):
            fs.write(name, float(getattr(self, name)))
        fs.write("baseline_m", self.baseline_m)
        fs.write("board", self.board)
        fs.write("created", self.created or dt.datetime.now().isoformat(timespec="seconds"))
        fs.release()
        return path

    @classmethod
    def load(cls, path: Path | None = None) -> "StereoCalibration":
        path = Path(path) if path else DEFAULT_PATH
        if not path.exists():
            raise FileNotFoundError(f"{path} not found - run calibration first (python -m calibration.calibrate)")
        try:
            fs = cv2.FileStorage(str(path), cv2.FILE_STORAGE_READ)
        except (cv2.error, SystemError):
            raise ValueError(DAMAGED) from None
        try:
            kw = {name: fs.getNode(name).mat() for name in MATRICES}
            kw["width"] = int(fs.getNode("width").real())
            kw["height"] = int(fs.getNode("height").real())
            for name in ("out_width", "out_height"):                 # not in files made before 29 Dec 2026
                kw[name] = int(fs.getNode(name).real())
            for name in ("rms_stereo", "rms_left", "rms_right", "row_error_px"):
                kw[name] = float(fs.getNode(name).real())
            kw["board"] = fs.getNode("board").string()
            kw["created"] = fs.getNode("created").string()
        except (cv2.error, SystemError):
            raise ValueError(DAMAGED) from None
        finally:
            fs.release()
        for name in MATRICES:                                        # opens, but values are missing or broken
            m, shape = kw[name], SHAPES.get(name, (3, 3))
            if m is None or not np.isfinite(m).all() or (m.shape != shape if shape else m.size < 4):
                raise ValueError(DAMAGED)
        if kw["width"] <= 0 or kw["height"] <= 0:
            raise ValueError(DAMAGED)
        return cls(**kw)
