"""Both cameras once, for everybody: live view, depth and the recorder share the same StereoCamera.

Each camera has its own small encoder thread, so one dead phone can not hold up the other. Only the
newest picture is kept: a slow browser skips pictures instead of falling behind.

A camera is LIVE only while NEW and CHANGING pictures arrive. Otherwise it is RECONNECTING, and after
camera_offline_s OFFLINE. No picture is handed out unless it is LIVE.
"""
from __future__ import annotations

import threading
import time
import zlib
from dataclasses import dataclass, replace

import cv2
import numpy as np

from capture.stereo_pair import StereoCamera, load_timing
from common.config import ROOT

LEFT, RIGHT, DEPTH = 0, 1, 2
SIDES = ("left", "right")


@dataclass
class Picture:
    seq: int
    jpeg: bytes
    t_arrival: float


def _jpeg(img: np.ndarray, quality: int) -> bytes:
    ok, data = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return data.tobytes() if ok else b""


def shrink(img: np.ndarray, width: int) -> np.ndarray:
    h, w = img.shape[:2]
    return img if w <= width else cv2.resize(img, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)


class VideoHub:
    def __init__(self, cfg: dict, stereo: StereoCamera | None, events, problem: str = ""):
        d = cfg.get("dashboard", {}) or {}
        self.cfg, self.stereo, self.events, self.problem = cfg, stereo, events, problem
        self.fps_max = float(d.get("video_fps", 15))
        self.width, self.width_large = int(d.get("video_width", 640)), int(d.get("video_width_large", 1280))
        self.quality = int(d.get("video_quality", 78))
        self.stale_s, self.offline_s = float(d.get("camera_stale_s", 1.0)), float(d.get("camera_offline_s", 5.0))
        self.pictures: dict[int, Picture] = {}
        self.large = {"left": 0.0, "right": 0.0}         # until when somebody wants this one enlarged
        self._changed = {s: (0, 0.0) for s in SIDES}     # fingerprint, when it last changed
        self._live_at = {s: None for s in SIDES}
        self._state = {s: "RECONNECTING" for s in SIDES}
        self.t0 = time.time()
        self.on_picture = lambda: None                   # the server sets this to wake its senders
        self._running = False
        self._threads: list[threading.Thread] = []
        timing = cfg.get("cameras", {}).get("timing_file")
        self._state_lock = threading.Lock()
        self.timing_measured = bool(timing and load_timing(ROOT / timing))

    def start(self) -> "VideoHub":
        self._running = True
        if self.stereo:
            for cam in (self.stereo.left, self.stereo.right):
                cam.reconnect_max_s = min(cam.reconnect_max_s, 3.0)     # a phone that returns is picked up quickly
            self.stereo.start()
            for side in SIDES:
                th = threading.Thread(target=self._encode, args=(side,), name=f"encode-{side}", daemon=True)
                th.start()
                self._threads.append(th)
        return self

    def close(self) -> None:
        self._running = False
        if self.stereo:
            self.stereo.stop()
        for th in self._threads:
            th.join(2)

    def camera(self, side: str):
        return getattr(self.stereo, side) if self.stereo else None

    def _encode(self, side: str) -> None:
        channel, cam, seq, next_at = SIDES.index(side), self.camera(side), -1, 0.0
        while self._running:
            f = cam.wait_for_frame(seq, 0.5)
            if f is None:
                continue
            wait = next_at - time.monotonic()
            if wait > 0:
                time.sleep(min(wait, 0.2))
                f = cam.latest()
            next_at = time.monotonic() + 0.92 / self.fps_max
            seq = f.seq
            h, w = f.image.shape[:2]
            mark = zlib.crc32(f.image[::max(1, h // 48), ::max(1, w // 64)].tobytes())
            if mark != self._changed[side][0]:
                self._changed[side] = (mark, time.time())
            width = self.width_large if time.time() < self.large[side] else self.width
            data = _jpeg(shrink(f.image, width), self.quality)
            if data:
                self.pictures[channel] = Picture(seq, data, f.t_arrival)
                self.on_picture()

    def state(self, side: str) -> str:
        with self._state_lock:
            return self._judge(side)

    def _judge(self, side: str) -> str:
        cam, now = self.camera(side), time.time()
        if cam is None:
            return "OFFLINE"
        f = cam.latest()
        fresh = f is not None and now - f.t_arrival < self.stale_s
        changing = now - self._changed[side][1] < self.stale_s + 0.5
        if fresh and changing:
            self._live_at[side] = now
            new = "LIVE"
        elif now - (self._live_at[side] or self.t0) < self.offline_s:
            new = "RECONNECTING"
        else:
            new = "OFFLINE"
        old, self._state[side] = self._state[side], new
        if new != old:
            name = f"{side.capitalize()} camera"
            if new == "LIVE":
                self.events.add(f"{name} is live", "ok")
            elif new == "OFFLINE":
                self.events.add(f"{name} is offline", "danger")
            elif old == "LIVE":
                self.events.add(f"{name} lost its picture, reconnecting", "warn")
        return new

    def live_picture(self, channel: int) -> Picture | None:
        if channel in (LEFT, RIGHT) and self._state[SIDES[channel]] != "LIVE":
            return None
        return self.pictures.get(channel)

    def both_live(self) -> bool:
        return [self.state(s) for s in SIDES] == ["LIVE", "LIVE"]

    def snapshot(self) -> dict:
        out = {}
        for side in SIDES:
            state, cam = self.state(side), self.camera(side)
            f = cam.latest() if cam else None
            out[side] = {"state": state, "fps": round(cam.fps, 1) if cam and state == "LIVE" else None,
                         "why": "" if state == "LIVE" else self._why(cam),
                         "last": self._live_at[side], "size": [f.shape[1], f.shape[0]] if f else None}
        pair = self.stereo.latest_pair() if self.stereo and self.both_live() else None
        out["gap_ms"] = round(abs(pair.gap_ms)) if pair else None
        out["gap_measured"] = self.timing_measured
        return out

    def _why(self, cam) -> str:
        if cam is None:
            return self.problem or "No camera address in config.yaml"
        if "frozen" in cam.last_error:
            return "The picture was frozen"
        if cam.latest() is None:
            return "No answer. Is IP Webcam running, and the phone on the same Wi-Fi?"
        return "The pictures stopped coming"


class DepthWorker:
    """Distance picture from the live pair, a few times a second, only while a page shows it."""

    WIDTH = 640

    def __init__(self, video: VideoHub, cfg: dict, calibration=None):
        self.video, self.cfg = video, cfg
        self.period = 1.0 / float((cfg.get("dashboard", {}) or {}).get("depth_hz", 2))
        self.wanted_until = 0.0
        self.status, self.note = "WAIT", ""
        self.valid = None
        self.max_m = float((cfg.get("depth", {}) or {}).get("max_depth_m", 4.0))
        self._given, self._path = calibration, ROOT / cfg.get("paths", {}).get("calibration_file", "calibration/stereo_params.yml")
        self._made_from, self._sd, self._calib = None, None, None
        self._running, self._seq, self._thread = False, 0, None

    def start(self) -> "DepthWorker":
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="depth", daemon=True)
        self._thread.start()
        return self

    def close(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(3)

    def calibrated(self) -> bool:
        return self._given is not None or self._path.exists()

    def _prepare(self) -> None:
        """Loads the calibration (again if the file changed) and shrinks it to WIDTH for speed."""
        mark = "given" if self._given is not None else self._path.stat().st_mtime
        if mark == self._made_from:
            return
        from calibration.stereo_model import StereoCalibration
        from depth.stereo_depth import DepthSettings, StereoDepth
        c = self._given or StereoCalibration.load(self._path)
        w, h = c.out_size
        k = min(1.0, self.WIDTH / c.width)
        scale = np.diag([k, k, 1.0])
        small = replace(c, P1=scale @ c.P1, P2=scale @ c.P2, out_width=round(w * k), out_height=round(h * k), _maps={})
        self._small = small
        self._calib, self._sd, self._made_from = c, StereoDepth(small, DepthSettings.from_config(self.cfg)), mark
        self.max_m = self._sd.s.max_depth_m

    def _loop(self) -> None:
        from depth.stereo_depth import colour_depth
        while self._running:
            t0 = time.monotonic()
            if not self.calibrated():
                self.status, self.note = "UNCALIBRATED", ""
            elif not self.video.both_live():
                self.status, self.note = "WAIT", "Depth needs both cameras live"
            elif t0 > self.wanted_until:
                self.status, self.note = "IDLE", ""
            else:
                try:
                    self._prepare()
                    pair = self.video.stereo.latest_pair()
                    left, right = self._calib.rectify(pair.left.image, pair.right.image)
                    r = self._sd.compute(shrink(left, self._small.out_size[0]), shrink(right, self._small.out_size[0]), rectified=True)
                    shown = colour_depth(r.depth, self.max_m)
                    if self._small.tilted:                 # people want to see it upright, like the camera picture
                        shown = self._small.upright(shown, min(self.WIDTH, self._calib.width))
                    self._seq += 1
                    self.valid = round(r.valid_fraction, 3)
                    self.video.pictures[DEPTH] = Picture(self._seq, _jpeg(shown, 85),
                                                         min(pair.left.t_arrival, pair.right.t_arrival))
                    self.status, self.note = "OK", ""
                    self.video.on_picture()
                except Exception as exc:             # wrong picture size for this calibration, damaged file ...
                    self.status, self.note = "ERROR", str(exc)
            if self.status != "OK":
                self.video.pictures.pop(DEPTH, None)
                self.valid = None
            time.sleep(max(0.05, self.period - (time.monotonic() - t0)))

    def snapshot(self) -> dict:
        return {"status": self.status, "note": self.note, "valid": self.valid, "max_m": self.max_m}
