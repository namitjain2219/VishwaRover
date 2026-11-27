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
    _maps: dict = field(default_factory=dict, repr=False)

    # ---------------- handy numbers ----------------
    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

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
                self._maps[side] = cv2.initUndistortRectifyMap(K, D, Rr, P, self.size, cv2.CV_16SC2)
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
        for name in ("width", "height"):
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
        fs = cv2.FileStorage(str(path), cv2.FILE_STORAGE_READ)
        try:
            kw = {name: fs.getNode(name).mat() for name in MATRICES}
            kw["width"] = int(fs.getNode("width").real())
            kw["height"] = int(fs.getNode("height").real())
            for name in ("rms_stereo", "rms_left", "rms_right", "row_error_px"):
                kw[name] = float(fs.getNode(name).real())
            kw["board"] = fs.getNode("board").string()
            kw["created"] = fs.getNode("created").string()
        finally:
            fs.release()
        return cls(**kw)
