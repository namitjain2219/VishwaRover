"""Phase 4.3 - stereo pairing: LEFT + RIGHT frames that belong together.

Two ways to get a pair:

  latest_pair()        for LIVE use (preview, driving): the newest frames whose capture
                       times are closest. The time gap (ms) tells you how out-of-sync they are.

  wait_pair_after(t)   for MAPPING (stop-and-shoot): waits until each camera has N frames that
                       were CAPTURED after time t (the rover has stopped by then), then picks,
                       per camera, the frame that is
                         1. STILL  - hardly different from the frame next to it (no motion), and
                         2. SHARP  - highest "variance of Laplacian" (Pech-Pacheco et al., 2000).
                       Because the rover is standing still, the left/right time gap no longer
                       matters, so we can pick the best picture from each camera independently.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import yaml

from capture.camera import CameraStream, Frame
from common.config import ROOT, camera_sources

THUMB_W = 160          # width of the tiny greyscale copy used for the "still?" check
SHARP_W = 640          # width used for the sharpness score (same scale for every camera)


# ------------------------------------------------------------------ image measures
def _gray(frame: Frame, width: int) -> np.ndarray:
    """Greyscale copy at a fixed width, cached on the frame so it is made only once."""
    key = f"gray{width}"
    if key not in frame.cache:
        img = frame.image
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        h, w = g.shape[:2]
        if w > width:   # INTER_AREA = best quality when shrinking
            g = cv2.resize(g, (width, max(1, round(h * width / w))), interpolation=cv2.INTER_AREA)
        frame.cache[key] = g
    return frame.cache[key]


def sharpness(frame: Frame) -> float:
    """Variance of the Laplacian: big = lots of crisp edges = sharp; small = blurry."""
    return float(cv2.Laplacian(_gray(frame, SHARP_W), cv2.CV_64F).var())


def change(a: Frame, b: Frame) -> float:
    """Average brightness difference (0-255) between two frames. ~1-3 = noise only = still."""
    ga, gb = _gray(a, THUMB_W), _gray(b, THUMB_W)
    if ga.shape != gb.shape:
        return 255.0
    return float(cv2.absdiff(ga, gb).mean())


@dataclass
class StereoPair:
    left: Frame
    right: Frame
    gap_ms: float                 # capture-time difference right - left
    sharp_left: float = 0.0
    sharp_right: float = 0.0
    still: bool = True            # both chosen frames passed the stillness check
    change_left: float = 0.0
    change_right: float = 0.0

    @property
    def t(self) -> float:
        """Mean capture time of the pair (laptop clock)."""
        return (self.left.t_capture + self.right.t_capture) / 2


def _closest(target: Frame, frames: list[Frame]) -> tuple[Frame, float]:
    best = min(frames, key=lambda f: abs(f.t_capture - target.t_capture))
    return best, abs(best.t_capture - target.t_capture)


def pick_best(frames: list[Frame], still_diff_max: float) -> tuple[Frame, float, bool, float]:
    """Choose the sharpest STILL frame. Returns (frame, sharpness, was_still, change_value)."""
    if len(frames) == 1:
        return frames[0], sharpness(frames[0]), False, 255.0   # can't prove stillness with 1 frame
    # change of each frame = smaller of its differences to the frames before / after it
    changes = []
    for i, f in enumerate(frames):
        near = [change(f, frames[j]) for j in (i - 1, i + 1) if 0 <= j < len(frames)]
        changes.append(min(near))
    still = [i for i, c in enumerate(changes) if c <= still_diff_max]
    pool = still if still else range(len(frames))
    best_i = max(pool, key=lambda i: sharpness(frames[i]))
    return frames[best_i], sharpness(frames[best_i]), bool(still), changes[best_i]


# ------------------------------------------------------------------ timing file
def load_timing(path: Path | None = None) -> dict:
    """calibration/camera_timing.yaml written by sync_test.py ({} if not measured yet)."""
    path = Path(path) if path else ROOT / "calibration" / "camera_timing.yaml"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# Until the LED test has been run we ASSUME frames are 0.3 s old. Too big is safe for
# stop-and-shoot (we just wait a bit longer); too small could let a "still moving" frame in.
DEFAULT_LATENCY_S = 0.30


def timing_for(timing: dict, side: str, stream: str) -> tuple[float, float, bool]:
    """(latency_s, arrival_latency_s, measured?) for one camera + stream."""
    side_t = timing.get(side) or {}
    t = side_t.get(stream)
    if not t and side_t:                 # this stream not measured: borrow the other stream's numbers
        t = next(iter(side_t.values()))
    if not t:
        return DEFAULT_LATENCY_S, DEFAULT_LATENCY_S, False
    return float(t.get("latency_s", DEFAULT_LATENCY_S)), float(t.get("arrival_latency_s", DEFAULT_LATENCY_S)), True


# ------------------------------------------------------------------ the stereo camera
class StereoCamera:
    def __init__(self, left: CameraStream, right: CameraStream):
        self.left = left
        self.right = right
        self.shared = left is right            # one webcam used as both sides (testing only)

    @classmethod
    def from_config(cls, cfg: dict, stream: str = "record", use_timing: bool = True,
                    sources: tuple | None = None) -> "StereoCamera":
        """Build both cameras from config.yaml (+ secrets.yaml + camera_timing.yaml).

        stream     "record" (full quality) or "preview" (low quality)
        use_timing False = no delay correction (the LED test needs the raw numbers)
        sources    override (left, right) - e.g. ("sim", "sim")
        """
        cams = cfg.get("cameras", {})
        left_src, right_src = sources or camera_sources(cfg, stream)
        stream_name = cams.get("record_stream" if stream == "record" else "preview_stream", stream)
        timing = load_timing(ROOT / cams["timing_file"]) if use_timing and cams.get("timing_file") else {}

        def make(side, src):
            lat, arr, _ = timing_for(timing, side, stream_name) if use_timing else (0.0, 0.0, False)
            return CameraStream(side, src, buffer_frames=cams.get("buffer_frames", 8),
                                stale_s=cams.get("stale_s", 3.0), open_timeout_s=cams.get("open_timeout_s", 8),
                                transport=cams.get("rtsp_transport", "tcp"),
                                latency_s=lat, arrival_latency_s=arr,
                                rotate=0 if sources else cams.get(f"{side}_rotate", 0))

        left = make("left", left_src)
        right = left if (isinstance(left_src, int) and left_src == right_src) else make("right", right_src)
        return cls(left, right)

    # ---------- life cycle ----------
    def start(self) -> "StereoCamera":
        self.left.start()
        if not self.shared:
            self.right.start()
        return self

    def stop(self) -> None:
        self.left.stop()
        if not self.shared:
            self.right.stop()

    def __enter__(self) -> "StereoCamera":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    def wait_ready(self, timeout: float = 10.0) -> bool:
        """True once both cameras have delivered at least one frame."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.left.latest() is not None and self.right.latest() is not None:
                return True
            time.sleep(0.05)
        return False

    def stats(self) -> dict:
        return {"left": self.left.stats(), "right": self.right.stats(), "shared_webcam": self.shared}

    # ---------- pairs ----------
    def latest_pair(self, max_gap_ms: float | None = None) -> StereoPair | None:
        """Newest pair with the smallest capture-time gap (for live use)."""
        L, R = self.left.recent(), self.right.recent()
        if not L or not R:
            return None
        if self.shared:
            f = L[-1]
            return StereoPair(f, f, 0.0)
        r_for_l, gap1 = _closest(L[-1], R)     # newest left vs all recent right
        l_for_r, gap2 = _closest(R[-1], L)     # newest right vs all recent left
        left, right = (L[-1], r_for_l) if gap1 <= gap2 else (l_for_r, R[-1])
        gap_ms = (right.t_capture - left.t_capture) * 1000
        if max_gap_ms is not None and abs(gap_ms) > max_gap_ms:
            return None
        return StereoPair(left, right, gap_ms)

    def wait_pair_after(self, t_after: float, frames_per_pick: int = 3, timeout_s: float = 3.0,
                        still_diff_max: float = 4.0) -> StereoPair | None:
        """Best still + sharp pair captured AFTER t_after (laptop clock). None if nothing came."""
        n = max(1, int(frames_per_pick))
        deadline = time.time() + timeout_s
        L = R = []
        while True:
            L = [f for f in self.left.recent() if f.t_capture >= t_after]
            R = L if self.shared else [f for f in self.right.recent() if f.t_capture >= t_after]
            if (len(L) >= n and len(R) >= n) or time.time() > deadline:
                break
            time.sleep(0.01)
        if not L or not R:
            return None
        L, R = L[:n + 1], R[:n + 1]             # first frames after the stop (+1 for the still check)
        lf, ls, lstill, lchg = pick_best(L, still_diff_max)
        if self.shared:
            rf, rs, rstill, rchg = lf, ls, lstill, lchg
        else:
            rf, rs, rstill, rchg = pick_best(R, still_diff_max)
        return StereoPair(lf, rf, (rf.t_capture - lf.t_capture) * 1000, ls, rs,
                          lstill and rstill, lchg, rchg)
