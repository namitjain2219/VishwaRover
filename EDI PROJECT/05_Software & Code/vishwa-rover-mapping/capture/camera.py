"""Phase 4.2 - threaded camera reader: one background thread per camera.

WHY A THREAD?
  OpenCV's VideoCapture keeps an internal queue. If our program reads slower than the
  camera sends, frames pile up and we end up looking at the PAST (seconds old with RTSP).
  A thread that reads non-stop and keeps only the newest few frames always gives us
  "what the camera sees now".

WHAT EACH FRAME CARRIES
  image        the picture (BGR, as OpenCV gives it)
  t_arrival    laptop time (time.time()) when the frame reached us
  t_capture    best estimate of when the camera ACTUALLY took the picture (laptop clock)
  pts_ms       the camera's own timestamp for the frame (-1 if the source has none)
  seq          frame counter for this camera (increases by 1 per frame)

HOW t_capture IS ESTIMATED  (TimestampModel, after Olson, IROS 2010)
  arrival = capture + fixed_delay + random_extra_delay      (random part is always >= 0)
  The camera stamps each frame (pts) with ITS clock. So (arrival - pts) = clock_offset +
  fixed_delay + random_extra. The SMALLEST value seen recently has almost no random part,
  so  capture ~= pts + min(arrival - pts) - fixed_delay.
  fixed_delay is measured once by capture/sync_test.py (LED blink test) and saved in
  calibration/camera_timing.yaml. Sources without usable pts (webcams) fall back to
  capture = arrival - arrival_latency.

ROBUSTNESS
  * low-latency FFmpeg options for RTSP (no buffering), TCP by default (no grey/smeared frames)
  * open / read timeouts so a dead camera can't hang the thread forever
  * auto-reconnect with back-off (0.5 s, 1 s, 2 s ... up to 10 s)
  * "frozen picture" check: identical frames for stale_s seconds -> reconnect
  * video files play in real time and loop (for development without cameras)
"""
from __future__ import annotations

import collections
import hashlib
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np


# ----------------------------------------------------------------------------- data
@dataclass
class Frame:
    image: np.ndarray
    camera: str
    seq: int
    t_arrival: float
    t_capture: float
    pts_ms: float = -1.0
    used_pts: bool = False
    cache: dict = field(default_factory=dict, repr=False)   # small derived images (thumbnails) reused by others

    @property
    def shape(self) -> tuple:
        return self.image.shape


# ----------------------------------------------------------------- timestamp model
class SlidingMin:
    """Minimum of the last `window` values in O(1) per value (monotonic queue)."""

    def __init__(self, window: int):
        self.window = max(1, int(window))
        self._q: collections.deque = collections.deque()   # (index, value), values increasing
        self._i = 0

    def push(self, value: float) -> float:
        while self._q and self._q[-1][1] >= value:          # drop values that can never be the min again
            self._q.pop()
        self._q.append((self._i, value))
        self._i += 1
        while self._q[0][0] < self._i - self.window:        # drop values that left the window
            self._q.popleft()
        return self._q[0][1]

    def reset(self) -> None:
        self._q.clear()
        self._i = 0


class TimestampModel:
    """Turns 'when did the frame ARRIVE' into 'when did the camera TAKE it' (laptop clock).

    latency_s          fixed delay left after the min-filter (pts path), measured by sync_test
    arrival_latency_s  average total delay, used when the source has no usable pts
    """

    def __init__(self, window: int = 300, latency_s: float = 0.0, arrival_latency_s: float = 0.0):
        self.latency_s = float(latency_s)
        self.arrival_latency_s = float(arrival_latency_s)
        self._min = SlidingMin(window)
        self._last_pts: float | None = None
        self.samples = 0

    def reset(self) -> None:
        """Call after a reconnect / file loop: the camera's clock starts again."""
        self._min.reset()
        self._last_pts = None
        self.samples = 0

    def update(self, pts_ms: float | None, t_arrival: float) -> tuple[float, bool]:
        """Returns (t_capture, used_pts)."""
        valid = pts_ms is not None and np.isfinite(pts_ms) and pts_ms > 0
        if valid and self._last_pts is not None:
            if pts_ms < self._last_pts - 1000:   # big jump back = stream restarted
                self.reset()
            elif pts_ms <= self._last_pts:       # repeated / out-of-order stamp: don't trust it
                valid = False
        if not valid:
            return t_arrival - self.arrival_latency_s, False
        self._last_pts = pts_ms
        pts_s = pts_ms / 1000.0
        offset = self._min.push(t_arrival - pts_s)    # clock offset + fixed delay (jitter removed)
        self.samples += 1
        return pts_s + offset - self.latency_s, True


# ----------------------------------------------------------------- opening sources
def configure_ffmpeg(transport: str = "tcp") -> None:
    """Low-latency RTSP settings. OpenCV reads this variable each time it opens a stream."""
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
        f"rtsp_transport;{transport}|fflags;nobuffer|flags;low_delay|max_delay;500000")


def describe_source(source) -> str:
    from common.config import mask_secret
    return mask_secret(source)


def open_source(source, name: str = "cam", transport: str = "tcp", open_timeout_s: float = 8.0):
    """Returns an object that behaves like cv2.VideoCapture (grab/retrieve/get/release/isOpened)."""
    if isinstance(source, str) and source.lower().startswith("sim"):
        from capture.sim import SimCapture       # built-in simulator, no hardware
        return SimCapture.from_spec(source, name)
    if isinstance(source, int):                  # laptop webcam
        backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
        return cv2.VideoCapture(source, backend)
    text = str(source)
    if text.lower().startswith(("rtsp://", "http://", "https://")):
        configure_ffmpeg(transport)
        ms = int(open_timeout_s * 1000)
        params = [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, ms, cv2.CAP_PROP_READ_TIMEOUT_MSEC, ms]
        return cv2.VideoCapture(text, cv2.CAP_FFMPEG, params)
    if not Path(text).exists():
        raise FileNotFoundError(f"video file not found: {text}")
    return cv2.VideoCapture(text)


def _is_file(source) -> bool:
    return isinstance(source, str) and not source.lower().startswith(("rtsp://", "http://", "https://", "sim"))


def _signature(img: np.ndarray) -> bytes:
    """Cheap fingerprint of a picture (a coarse grid of pixels) to spot a frozen stream."""
    h, w = img.shape[:2]
    return hashlib.blake2b(img[:: max(1, h // 24), :: max(1, w // 32)].tobytes(), digest_size=8).digest()


# ----------------------------------------------------------------- the reader
ROTATE = {0: None, 90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


class CameraStream:
    """Reads one camera in a background thread. Use start() / stop(), or `with CameraStream(...)`."""

    def __init__(self, name: str, source, buffer_frames: int = 8, stale_s: float = 3.0,
                 open_timeout_s: float = 8.0, transport: str = "tcp",
                 latency_s: float = 0.0, arrival_latency_s: float = 0.0,
                 reconnect_max_s: float = 10.0, rotate: int = 0):
        self.name = name
        self.source = source
        if int(rotate or 0) not in ROTATE:
            raise ValueError(f"{name} camera: rotate must be 0, 90, 180 or 270, not {rotate}")
        self.turn = ROTATE[int(rotate or 0)]      # phone mounted upside down or on its side
        self.stale_s = float(stale_s)
        self.open_timeout_s = float(open_timeout_s)
        self.transport = transport
        self.reconnect_max_s = float(reconnect_max_s)
        self.model = TimestampModel(latency_s=latency_s, arrival_latency_s=arrival_latency_s)

        self._buf: collections.deque[Frame] = collections.deque(maxlen=max(2, int(buffer_frames)))
        self._cond = threading.Condition()
        self._listeners: list = []
        self._thread: threading.Thread | None = None
        self._running = False
        self._cap = None
        self._seq = -1
        self._arrivals: collections.deque = collections.deque(maxlen=120)   # for the FPS number

        # public status (read by preview / recorder)
        self.connected = False
        self.frames = 0
        self.reconnects = 0
        self.last_error = ""

    # ---------- life cycle ----------
    def start(self) -> "CameraStream":
        if self._thread and self._thread.is_alive():
            return self
        self._running = True
        self._thread = threading.Thread(target=self._run, name=f"cam-{self.name}", daemon=True)
        self._thread.start()
        return self

    def stop(self, timeout: float = 5.0) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout)
        self._release()

    def __enter__(self) -> "CameraStream":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    # ---------- reading results (any thread) ----------
    def latest(self) -> Frame | None:
        with self._cond:
            return self._buf[-1] if self._buf else None

    def recent(self) -> list[Frame]:
        """The last few frames, oldest first."""
        with self._cond:
            return list(self._buf)

    def wait_for_frame(self, after_seq: int = -1, timeout: float = 2.0) -> Frame | None:
        """Block until a frame newer than `after_seq` exists (or timeout)."""
        deadline = time.time() + timeout
        with self._cond:
            while not (self._buf and self._buf[-1].seq > after_seq):
                left = deadline - time.time()
                if left <= 0:
                    return None
                self._cond.wait(left)
            return self._buf[-1]

    def add_listener(self, fn) -> None:
        """fn(frame) is called from the reader thread for EVERY frame - keep it quick."""
        self._listeners.append(fn)

    def remove_listener(self, fn) -> None:
        if fn in self._listeners:
            self._listeners.remove(fn)

    @property
    def fps(self) -> float:
        a = list(self._arrivals)
        if len(a) < 2:
            return 0.0
        a = [t for t in a if t >= a[-1] - 3.0]           # last 3 seconds only
        return (len(a) - 1) / (a[-1] - a[0]) if len(a) > 1 and a[-1] > a[0] else 0.0

    def stats(self) -> dict:
        last = self.latest()
        return {
            "name": self.name,
            "source": describe_source(self.source),
            "connected": self.connected,
            "fps": round(self.fps, 1),
            "frames": self.frames,
            "reconnects": self.reconnects,
            "age_s": round(time.time() - last.t_arrival, 3) if last else None,
            "uses_pts": bool(last.used_pts) if last else None,
            "shape": tuple(last.shape) if last else None,
            "last_error": self.last_error,
        }

    # ---------- the thread ----------
    def _sleep(self, seconds: float) -> None:
        end = time.time() + seconds
        while self._running and time.time() < end:
            time.sleep(0.05)

    def _release(self) -> None:
        cap, self._cap = self._cap, None
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        self.connected = False

    def _reconnect(self, why: str) -> None:
        self.last_error = why
        self.reconnects += 1
        self._release()

    def _open(self) -> bool:
        try:
            cap = open_source(self.source, self.name, self.transport, self.open_timeout_s)
        except Exception as exc:                    # bad file path, sim spec error, ...
            self.last_error = f"open failed: {exc}"
            return False
        if cap is None or not cap.isOpened():
            self.last_error = "could not open (wrong IP/password? camera off? RTSP not enabled?)"
            if cap is not None:
                cap.release()
            return False
        self._cap = cap
        self.connected = True
        self.model.reset()
        return True

    def _run(self) -> None:
        backoff = 0.5
        is_file = _is_file(self.source)
        file_period = 0.0
        last_ok = time.time()
        fails = 0
        last_sig, same_since = None, 0.0

        while self._running:
            # --- 1. (re)connect ---
            if self._cap is None:
                if not self._open():
                    self._sleep(backoff)
                    backoff = min(backoff * 2, self.reconnect_max_s)
                    continue
                backoff, fails, last_ok, last_sig = 0.5, 0, time.time(), None
                if is_file:
                    fps = self._cap.get(cv2.CAP_PROP_FPS) or 15.0
                    file_period = 1.0 / fps if 1 <= fps <= 240 else 1.0 / 15.0
            t_loop = time.time()

            # --- 2. read one frame (grab = wait for it, retrieve = decode it) ---
            try:
                ok = self._cap.grab()
                t_arr = time.time()
                img = None
                if ok:
                    ok, img = self._cap.retrieve()
            except Exception as exc:                 # driver hiccup: treat like a failed read
                ok, img, t_arr = False, None, time.time()
                self.last_error = f"read error: {exc}"

            if not ok or img is None or img.size == 0:
                if is_file:                          # end of the video: loop back to the start
                    if self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0):
                        self.model.reset()
                        continue
                    self._reconnect("video file ended")
                    continue
                fails += 1
                if fails >= 5 or time.time() - last_ok > self.stale_s:
                    self._reconnect("no frames")
                else:
                    time.sleep(0.01)
                continue
            fails, last_ok = 0, t_arr

            # --- 3. frozen picture? (a live camera never sends byte-identical frames for seconds) ---
            if not is_file:
                sig = _signature(img)
                if sig == last_sig:
                    if t_arr - same_since > self.stale_s:
                        self._reconnect("picture frozen")
                        continue
                else:
                    last_sig, same_since = sig, t_arr

            if self.turn is not None:
                img = cv2.rotate(img, self.turn)

            # --- 4. timestamp + store ---
            pts = self._cap.get(cv2.CAP_PROP_POS_MSEC)
            t_cap, used = self.model.update(pts, t_arr)
            self._seq += 1
            frame = Frame(image=img, camera=self.name, seq=self._seq, t_arrival=t_arr,
                          t_capture=t_cap, pts_ms=float(pts) if pts else -1.0, used_pts=used)
            with self._cond:
                self._buf.append(frame)
                self._cond.notify_all()
            self.frames += 1
            self._arrivals.append(t_arr)
            for fn in list(self._listeners):
                try:
                    fn(frame)
                except Exception as exc:             # a bad listener must never kill the reader
                    self.last_error = f"listener error: {exc}"

            # --- 5. video files: play at their real speed ---
            if is_file:
                wait = file_period - (time.time() - t_loop)
                if wait > 0:
                    time.sleep(wait)

        self._release()
