"""Phase 6 - distance of every pixel from one stereo pair.

    rectify -> CLAHE (same on both) -> SGBM disparity -> left/right check -> WLS smoothing
            -> speckle removal -> depth = focal x baseline / disparity -> keep 0.3 .. 4 m

Rules (docs/mapping_system.md section 3):
  * depth always comes from the ORIGINAL calibrated images (never AI-enhanced ones)
  * WLS only smooths values; a pixel counts as valid only if the left/right check passed,
    so WLS can never "invent" depth on a blank wall
Settings live in config.yaml -> depth: (tune them with depth/tune_sgbm.py).

    python -m depth.stereo_depth <run folder> [index]      # show depth for one saved pair
"""
from __future__ import annotations

import time
from dataclasses import dataclass, fields, replace

import cv2
import numpy as np


@dataclass
class DepthSettings:
    num_disparities: int = 128       # search range in pixels (multiple of 16). Nearest depth = f*B/this
    block_size: int = 5              # matching window (odd). Bigger = smoother, less detail
    uniqueness: int = 10             # % the best match must beat the 2nd best by
    speckle_window: int = 100        # remove blobs smaller than this many pixels ...
    speckle_range: int = 2           # ... whose disparity varies less than this
    clahe: bool = True               # local contrast boost (helps dark areas)
    clahe_clip: float = 2.0
    clahe_tile: int = 8
    lr_check: bool = True            # match L->R and R->L, keep pixels where both agree
    lr_max_diff: float = 1.0         # px
    min_texture: float = 3.0         # local contrast (grey levels) below this = blank surface -> unknown
    auto_range: bool = True          # widen num_disparities so min_depth_m can really be measured
    wls: bool = True                 # edge-keeping smoothing (needs opencv-contrib)
    wls_lambda: float = 8000.0
    wls_sigma: float = 1.5
    min_depth_m: float = 0.5         # nearer than this can't be matched without losing a wide left strip
    max_depth_m: float = 4.0

    @classmethod
    def from_config(cls, cfg: dict, **override) -> "DepthSettings":
        names = {f.name: f.type for f in fields(cls)}
        values = {k: v for k, v in (cfg.get("depth", {}) or {}).items() if k in names}
        values.update(override)
        s = cls(**values)
        s.num_disparities = max(16, int(round(s.num_disparities / 16)) * 16)
        s.block_size = int(s.block_size) | 1
        return s


@dataclass
class DepthResult:
    left_rect: np.ndarray            # straightened left image (BGR) - colours for the 3D points
    disparity: np.ndarray            # px, NaN = unknown
    depth: np.ndarray                # metres, NaN = unknown
    valid: np.ndarray                # bool
    ms: float                        # time taken
    seen: float = 1.0                # share of the straightened picture that shows something (tilted pair: < 1)

    @property
    def valid_fraction(self) -> float:
        return float(self.valid.mean() / self.seen)


class StereoDepth:
    def __init__(self, calib, settings: DepthSettings | None = None):
        self.calib = calib
        # own copy: the range fix below must not leak into the caller's settings object
        # (one DepthSettings shared by two calibrations would otherwise keep growing)
        self.s = replace(settings) if settings is not None else DepthSettings()
        s = self.s
        # The search range MUST reach the nearest distance we keep: something nearer than
        # f*B/num_disparities can't be found, and SGBM then "finds" a wrong, farther match
        # instead (a box 0.5 m away came out at 0.75 m in the simulator). So widen the range to
        # cover min_depth_m; if that would pass 256 px, raise min_depth_m instead.
        need = int(np.ceil(calib.focal_px * calib.baseline_m / s.min_depth_m / 16.0)) * 16
        if s.auto_range and need > s.num_disparities:
            s.num_disparities = min(need, 256)
        s.min_depth_m = max(s.min_depth_m, calib.focal_px * calib.baseline_m / s.num_disparities * 1.05)
        # In a tilted pair the floor's distance also changes ALONG a row, so a small step between
        # neighbours must cost less (simulator, 5 cm height difference: 9.5 % -> 4.1 % wrong points).
        small_step = 8 if calib.tilted else 24
        self.left_matcher = cv2.StereoSGBM_create(
            minDisparity=0, numDisparities=s.num_disparities, blockSize=s.block_size,
            P1=small_step * s.block_size ** 2, P2=4 * small_step * s.block_size ** 2,
            disp12MaxDiff=-1, uniquenessRatio=s.uniqueness,
            speckleWindowSize=s.speckle_window, speckleRange=s.speckle_range,
            mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        self.need_right = s.lr_check or s.wls
        if self.need_right and not hasattr(cv2, "ximgproc"):
            raise ImportError("depth lr_check / wls need cv2.ximgproc: pip uninstall opencv-python, "
                              "then pip install opencv-contrib-python (see requirements-lock.txt)")
        self.right_matcher = cv2.ximgproc.createRightMatcher(self.left_matcher) if self.need_right else None
        self.wls = None                                    # built once, reused for every frame
        if s.wls:
            self.wls = cv2.ximgproc.createDisparityWLSFilter(self.left_matcher)
            self.wls.setLambda(s.wls_lambda)
            self.wls.setSigmaColor(s.wls_sigma)
        # tilted pair (lenses at different heights): the straightened pictures have empty corners
        self.seen = (calib.seen("left"), calib.seen("right")) if calib.tilted else None
        self.clahe = cv2.createCLAHE(clipLimit=s.clahe_clip, tileGridSize=(s.clahe_tile, s.clahe_tile))

    @property
    def focal_px(self) -> float:
        return self.calib.focal_px

    def _prep(self, img: np.ndarray) -> np.ndarray:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        return self.clahe.apply(g) if self.s.clahe else g

    def compute(self, left: np.ndarray, right: np.ndarray, rectified: bool = False) -> DepthResult:
        t0 = time.perf_counter()
        if not rectified:
            left, right = self.calib.rectify(left, right)
        gl, gr = self._prep(left), self._prep(right)
        raw_l = self.left_matcher.compute(gl, gr)                      # int16, 16 x disparity
        valid = raw_l > 0
        disp = raw_l.astype(np.float32) / 16.0
        if self.need_right:
            raw_r = self.right_matcher.compute(gr, gl)
            if self.s.lr_check:
                valid &= self._lr_consistent(disp, raw_r.astype(np.float32) / 16.0)
            if self.wls is not None:
                smooth = self.wls.filter(raw_l, gl, disparity_map_right=raw_r).astype(np.float32) / 16.0
                # take the smoothed value only where it stays close to the real match:
                # near object edges WLS can drag a pixel onto the wrong surface
                disp = np.where(valid & (np.abs(smooth - disp) <= 1.0), smooth, disp)
        valid &= disp > 0.5
        if self.s.min_texture > 0:                                      # blank wall: nothing to match
            # measured on the RAW image: CLAHE boosts camera noise on a blank wall into fake "texture"
            raw = cv2.cvtColor(left, cv2.COLOR_BGR2GRAY) if left.ndim == 3 else left
            valid &= self._local_std(raw) >= self.s.min_texture
        if self.seen:                                                   # both pictures must show this spot
            xr = np.clip(np.round(np.arange(disp.shape[1])[None, :] - disp), 0, disp.shape[1] - 1).astype(np.intp)
            valid &= self.seen[0] & np.take_along_axis(self.seen[1], xr, axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            depth = self.focal_px * self.calib.baseline_m / disp
        valid &= (depth >= self.s.min_depth_m) & (depth <= self.s.max_depth_m)
        disp = np.where(valid, disp, np.nan).astype(np.float32)
        depth = np.where(valid, depth, np.nan).astype(np.float32)
        return DepthResult(left if left.ndim == 3 else cv2.cvtColor(left, cv2.COLOR_GRAY2BGR),
                           disp, depth, valid, (time.perf_counter() - t0) * 1000,
                           float(self.seen[0].mean()) if self.seen else 1.0)

    def _lr_consistent(self, disp_l: np.ndarray, disp_r: np.ndarray) -> np.ndarray:
        """Pixel x in the left image with disparity d must land on x-d in the right image,
        whose own (negative) disparity must point back to x."""
        h, w = disp_l.shape
        xs = np.arange(w)[None, :]                    # broadcasts over rows, no h x w copy
        xr = np.clip(np.round(xs - disp_l).astype(int), 0, w - 1)
        back = -disp_r[np.arange(h)[:, None], xr]
        return np.abs(disp_l - back) <= self.s.lr_max_diff

    def _local_std(self, gray: np.ndarray) -> np.ndarray:
        k = (self.s.block_size + 4) | 1
        g = gray.astype(np.float32)
        mean = cv2.blur(g, (k, k))
        return np.sqrt(np.maximum(cv2.blur(g * g, (k, k)) - mean * mean, 0))

    def points(self, result: DepthResult, step: int = 1):
        """(N,3) points in the rectified left-camera frame + (N,3) RGB colours 0..1."""
        P = self.calib.P1
        fx, fy, cx, cy = P[0, 0], P[1, 1], P[0, 2], P[1, 2]
        d = result.depth[::step, ::step]
        v, u = np.nonzero(np.isfinite(d))
        z = d[v, u]
        u, v = u * step, v * step
        pts = np.stack([(u - cx) * z / fx, (v - cy) * z / fy, z], axis=1)
        rgb = result.left_rect[v, u, ::-1].astype(np.float32) / 255.0
        return pts, rgb


def colour_depth(depth: np.ndarray, max_m: float = 4.0) -> np.ndarray:
    """Depth picture for people: near = warm, far = cool, unknown = black."""
    d = np.nan_to_num(depth, nan=0.0)
    img = cv2.applyColorMap(np.clip(255 - d / max_m * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    img[~np.isfinite(depth)] = 0
    return img


def main() -> None:
    import argparse
    from common.config import load_config
    from mapping.run_loader import load_calibration, load_run

    ap = argparse.ArgumentParser(description="Depth for one saved stereo pair")
    ap.add_argument("run")
    ap.add_argument("index", nargs="?", type=int, default=0)
    args = ap.parse_args()
    cfg = load_config()
    run = load_run(args.run)
    sd = StereoDepth(load_calibration(run, cfg), DepthSettings.from_config(cfg))
    left, right = run.images(run.frames[args.index])
    r = sd.compute(left, right)
    print(f"valid {r.valid_fraction:.0%}  median depth {np.nanmedian(r.depth):.2f} m  {r.ms:.0f} ms")
    cv2.imshow("left (rectified)", r.left_rect)
    cv2.imshow("depth (warm = near, black = unknown)", colour_depth(r.depth, sd.s.max_depth_m))
    cv2.waitKey(0)


if __name__ == "__main__":
    main()
