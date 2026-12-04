"""Phase 8.3 - visual odometry: "how did the camera move between two photos?"

1. ORB finds distinctive spots (corners, logos) in the previous and the new left image.
2. Matching pairs them up (Lowe ratio test: keep a match only if clearly better than the 2nd best).
3. The previous photo's depth gives each spot a 3-D position.
4. solvePnPRansac finds the camera move that puts those 3-D spots where the new photo sees them,
   ignoring wrong matches (RANSAC = try many random small sets, keep the answer most agree with).

Result T_prev_cur: pose of the NEW camera in the PREVIOUS camera frame (4x4), or None.
Also used by loop closure as a quick "do these two photos show the same place?" test.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from common.geometry import invert


@dataclass
class Features:
    keypoints: list
    descriptors: np.ndarray | None


@dataclass
class VOResult:
    T_prev_cur: np.ndarray | None
    matches: int
    inliers: int


class VisualOdometry:
    def __init__(self, n_features: int = 2000, ratio: float = 0.75, min_inliers: int = 25):
        self.orb = cv2.ORB_create(nfeatures=n_features, fastThreshold=10)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.ratio = ratio
        self.min_inliers = min_inliers

    def features(self, bgr: np.ndarray) -> Features:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
        kp, des = self.orb.detectAndCompute(gray, None)
        return Features(kp, des)

    def match(self, a: Features, b: Features) -> list:
        if a.descriptors is None or b.descriptors is None or len(a.keypoints) < 2 or len(b.keypoints) < 2:
            return []
        good = []
        for pair in self.matcher.knnMatch(a.descriptors, b.descriptors, k=2):
            if len(pair) == 2 and pair[0].distance < self.ratio * pair[1].distance:
                good.append(pair[0])
        return good

    def motion(self, prev: Features, prev_depth: np.ndarray, cur: Features, P: np.ndarray) -> VOResult:
        matches = self.match(prev, cur)
        fx, fy, cx, cy = P[0, 0], P[1, 1], P[0, 2], P[1, 2]
        obj, img = [], []
        h, w = prev_depth.shape
        for m in matches:
            u, v = prev.keypoints[m.queryIdx].pt
            ui, vi = int(round(u)), int(round(v))
            if not (0 <= ui < w and 0 <= vi < h):
                continue
            z = prev_depth[vi, ui]
            if not np.isfinite(z):
                continue
            obj.append(((u - cx) * z / fx, (v - cy) * z / fy, z))
            img.append(cur.keypoints[m.trainIdx].pt)
        if len(obj) < self.min_inliers:
            return VOResult(None, len(matches), 0)
        K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
        ok, rvec, tvec, inl = cv2.solvePnPRansac(np.array(obj, np.float64), np.array(img, np.float64), K, None,
                                                 reprojectionError=2.0, iterationsCount=200, confidence=0.999)
        n = 0 if inl is None else len(inl)
        if not ok or n < self.min_inliers:
            return VOResult(None, len(matches), n)
        R, _ = cv2.Rodrigues(rvec)
        T_cur_prev = np.eye(4)                    # solvePnP gives prev-frame points -> current camera
        T_cur_prev[:3, :3], T_cur_prev[:3, 3] = R, tvec.ravel()
        return VOResult(invert(T_cur_prev), len(matches), n)
