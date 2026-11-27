"""Calibration boards: what the board looks like, and finding its corners in a photo.

Two board types (choose in config.yaml -> calibration.board):

  chessboard  plain black/white squares. Corners found with OpenCV's sector-based detector
              findChessboardCornersSB (Duda & Frese, BMVC 2018), more accurate and more robust
              than the classic detector. The WHOLE board must be visible.
              10 x 7 squares = 9 x 6 inner corners: one odd + one even count, so the board
              can't be confused with itself turned upside down.

  charuco     chessboard with small ArUco markers in the white squares (Garrido-Jurado et al.,
              Pattern Recognition 2014). Every corner has an ID, so a PARTLY visible board still
              works, and left/right images are matched corner-by-corner by ID.

All sizes are in METRES inside the code (square_mm / 1000), so the calibrated baseline comes out in metres.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Detection:
    obj: np.ndarray      # (N, 3) float32 corner positions ON the board (metres, z = 0)
    img: np.ndarray      # (N, 1, 2) float32 corner positions in the IMAGE (pixels)
    ids: np.ndarray      # (N,) int corner IDs (chessboard: 0..N-1 in grid order)

    def __len__(self) -> int:
        return len(self.ids)


class Board:
    def __init__(self, kind="chessboard", squares_x=10, squares_y=7, square_mm=25.0,
                 marker_mm=18.0, aruco_dict="DICT_4X4_50"):
        self.kind = kind
        self.sx, self.sy = int(squares_x), int(squares_y)
        self.square = float(square_mm) / 1000.0
        self.marker = float(marker_mm) / 1000.0
        self.cols, self.rows = self.sx - 1, self.sy - 1          # inner corners
        if kind == "charuco":
            self.dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, aruco_dict))
            self.charuco = cv2.aruco.CharucoBoard((self.sx, self.sy), self.square, self.marker, self.dictionary)
            self._detector = cv2.aruco.CharucoDetector(self.charuco)
        elif kind != "chessboard":
            raise ValueError(f"unknown board type {kind!r} (use chessboard or charuco)")
        # every inner corner on the board, row by row (same order as chessboard detection)
        grid = np.zeros((self.rows * self.cols, 3), np.float32)
        grid[:, :2] = np.mgrid[0:self.cols, 0:self.rows].T.reshape(-1, 2) * self.square
        self.all_obj = grid

    @classmethod
    def from_config(cls, cfg: dict) -> "Board":
        c = cfg.get("calibration", {})
        return cls(c.get("board", "chessboard"), c.get("squares_x", 10), c.get("squares_y", 7),
                   c.get("square_mm", 25.0), c.get("marker_mm", 18.0), c.get("aruco_dict", "DICT_4X4_50"))

    @property
    def n_corners(self) -> int:
        return self.rows * self.cols

    @property
    def min_corners(self) -> int:
        """Fewest corners a photo needs to be USED for calibration. Photos with only a handful of
        corners (a far, mostly hidden ChArUco board) give OpenCV a bad starting guess and ruin the
        whole result (tested: 6-corner views turned fx 900 into 3745)."""
        return self.n_corners if self.kind == "chessboard" else max(12, self.n_corners // 4)

    def describe(self) -> str:
        base = f"{self.kind} {self.sx}x{self.sy} squares, {self.square * 1000:.1f} mm"
        return base + (f", markers {self.marker * 1000:.1f} mm" if self.kind == "charuco" else "")

    # ------------------------------------------------------------------ detection
    def detect(self, image: np.ndarray, accurate: bool = True) -> Detection | None:
        """Find the board's corners. accurate=False is faster (for live preview on small images)."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        if self.kind == "chessboard":
            flags = cv2.CALIB_CB_NORMALIZE_IMAGE
            if accurate:
                flags |= cv2.CALIB_CB_ACCURACY
            ok, corners = cv2.findChessboardCornersSB(gray, (self.cols, self.rows), flags)
            if (not ok or corners is None) and accurate:     # quick try failed -> slow, thorough search
                ok, corners = cv2.findChessboardCornersSB(gray, (self.cols, self.rows),
                                                          flags | cv2.CALIB_CB_EXHAUSTIVE)
            if not ok or corners is None:
                return None
            corners = corners.reshape(-1, 1, 2).astype(np.float32)
            return Detection(self.all_obj.copy(), corners, np.arange(self.n_corners))
        # charuco
        ch_corners, ch_ids, _, _ = self._detector.detectBoard(gray)
        if ch_ids is None or len(ch_ids) < 6:               # too few corners to be useful
            return None
        if accurate:                                         # refine corners to sub-pixel
            ch_corners = cv2.cornerSubPix(gray, ch_corners.astype(np.float32), (5, 5), (-1, -1),
                                          (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.001))
        ids = ch_ids.reshape(-1).astype(int)
        order = np.argsort(ids)
        ids = ids[order]
        return Detection(self.all_obj[ids].copy(), ch_corners.reshape(-1, 1, 2)[order].astype(np.float32), ids)

    def render(self, px_per_mm: float = 4.0, margin_squares: float = 0.5) -> np.ndarray:
        """Picture of the board (white margin around it) - used for printing and synthetic tests.
        Returns a greyscale image; board corner (0,0) is at pixel (margin, margin)."""
        sq = int(round(self.square * 1000 * px_per_mm))
        m = int(round(margin_squares * sq))
        w, h = self.sx * sq, self.sy * sq
        if self.kind == "charuco":
            img = self.charuco.generateImage((w, h), marginSize=0, borderBits=1)
        else:
            img = np.full((h, w), 255, np.uint8)
            for r in range(self.sy):
                for c in range(self.sx):
                    if (r + c) % 2 == 0:
                        img[r * sq:(r + 1) * sq, c * sq:(c + 1) * sq] = 0
        return cv2.copyMakeBorder(img, m, m, m, m, cv2.BORDER_CONSTANT, value=255)

    def render_origin_px(self, px_per_mm: float = 4.0, margin_squares: float = 0.5) -> tuple[float, float]:
        """Pixel position (in render()) of the board's first INNER corner = object point (0, 0)."""
        sq = self.square * 1000 * px_per_mm
        m = round(margin_squares * round(sq))
        return m + round(sq), m + round(sq)


def common_points(a: Detection, b: Detection, kind: str = "chessboard") -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Corners seen by BOTH cameras, in the same physical order. Returns (obj, img_left, img_right).

    Chessboard trap: the detector may number the corners from opposite ends in the two images
    (the board looks the same turned 180 deg). Our cameras face the same way, so the direction
    "first corner -> last corner" must point the same way in both images; if not, flip one list.
    """
    if kind == "chessboard":
        va = a.img[-1, 0] - a.img[0, 0]
        vb = b.img[-1, 0] - b.img[0, 0]
        img_b = b.img[::-1].copy() if float(np.dot(va, vb)) < 0 else b.img
        return a.obj, a.img, img_b
    shared, ia, ib = np.intersect1d(a.ids, b.ids, return_indices=True)
    if len(shared) < 12:                    # too few shared corners -> unreliable (see Board.min_corners)
        return None
    return a.obj[ia], a.img[ia], b.img[ib]
