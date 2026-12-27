"""Simulator: fake Wi-Fi cameras (phones / IP cameras) + a fake rover, so all of Phase 4 runs with NO hardware.

Use it by setting   left_source: "sim"   right_source: "sim"   in config.yaml,
or the --simulate flag of sync_test.py / record_run.py / preview.py.

What is simulated (on purpose, to test our code against real-world problems):
  * each camera has its own DELAY (left 180 ms, right 260 ms by default) and random jitter
  * each camera has its own CLOCK (pts starts at a random value) - like real IP cameras
  * frames come at 15 fps, the two cameras are not in step (different phase)
  * the scene moves when the rover drives / turns, with MOTION BLUR while moving
  * an LED spot lights up when the (fake) ESP32 is told "L n"
  * optional: a wall in front (drive fails -> recorder must recover), a stream that drops once

Spec string options:  "sim"  "sim:left"  "sim:right?latency=0.2&fps=10&drop_after=50"
                      "sim:left?scene=room"  = inside the simulated 3D room (used by the dashboard)
"""
from __future__ import annotations

import collections
import threading
import time
from urllib.parse import parse_qs

import cv2
import numpy as np

from sensors.rover_link import RoverLink, Telemetry


# ============================================================================ world
class SimWorld:
    """Shared state the fake cameras look at: rover pose history + LED on/off times."""

    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.history = collections.deque(maxlen=5000)   # (t, x, y, heading_deg, moving)
            self.history.append((time.time() - 60, 0.0, 0.0, 0.0, False))
            self.led = []                                    # [(t_on, t_off)]

    def set_pose(self, t, x, y, heading_deg, moving) -> None:
        with self.lock:
            self.history.append((t, x, y, heading_deg, moving))

    def pose_at(self, t):
        """Pose at laptop time t (the newest sample not later than t)."""
        with self.lock:
            hist = list(self.history)
        for sample in reversed(hist):
            if sample[0] <= t:
                return sample
        return hist[0]

    def led_on(self, t) -> bool:
        with self.lock:
            return any(on <= t < off for on, off in self.led)

    def add_blink(self, t_on, t_off) -> None:
        with self.lock:
            self.led.append((t_on, t_off))


WORLD = SimWorld()

# default per-side behaviour (different on purpose: the sync test must measure the difference)
SIDE_DEFAULTS = {
    "left": {"latency": 0.18, "jitter": 0.03, "phase": 0.00, "shift": 0},
    "right": {"latency": 0.26, "jitter": 0.04, "phase": 0.031, "shift": -24},   # shift = stereo disparity (px)
}
_TEXTURE = None
_DROPS_DONE: set = set()      # names of cameras that already did their one simulated drop


def _texture(h: int, w: int) -> np.ndarray:
    """One fixed, detailed 360-degree panorama (same for both cameras -> real stereo matches)."""
    global _TEXTURE
    if _TEXTURE is None or _TEXTURE.shape[:2] != (h, w):
        rng = np.random.default_rng(42)
        base = cv2.resize(rng.integers(0, 255, (h // 8, w // 8, 3), dtype=np.uint8), (w, h),
                          interpolation=cv2.INTER_CUBIC)
        for _ in range(140):                                   # boxes + lines = sharp edges/corners
            x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
            col = tuple(int(c) for c in rng.integers(0, 255, 3))
            cv2.rectangle(base, (x, y), (x + int(rng.integers(15, 90)), y + int(rng.integers(15, 90))), col, -1)
            cv2.line(base, (x, y), (int(rng.integers(0, w)), int(rng.integers(0, h))), col, 2)
        _TEXTURE = base
    return _TEXTURE


# ============================================================================ camera
class SimCapture:
    """Behaves like cv2.VideoCapture (isOpened / grab / retrieve / get / set / release)."""

    PX_PER_DEG = 8

    def __init__(self, side="left", fps=15.0, latency=None, jitter=None, width=640, height=360,
                 drop_after=None, name=None):
        d = SIDE_DEFAULTS.get(side, SIDE_DEFAULTS["left"])
        self.side = side
        self.name = name or side
        self.fps = float(fps)
        self.latency = float(d["latency"] if latency is None else latency)
        self.jitter = float(d["jitter"] if jitter is None else jitter)
        self.phase = d["phase"]
        self.shift = d["shift"]
        self.w, self.h = int(width), int(height)
        self.drop_after = int(drop_after) if drop_after else None
        self.rng = np.random.default_rng()
        self.t0 = time.time()
        self.cam_clock0 = self.t0 - float(self.rng.uniform(100, 1000))  # camera's own clock origin
        self.k = 0
        self.opened = True
        self._t_cap = self.t0
        self.texture = _texture(self.h * 2, 360 * self.PX_PER_DEG)

    @classmethod
    def from_spec(cls, spec: str, name: str = "left") -> "SimCapture":
        head, _, query = spec.partition("?")
        side = head.split(":", 1)[1] if ":" in head else ("right" if "right" in name else "left")
        q = {k: v[0] for k, v in parse_qs(query).items()}
        if q.get("scene") == "room":             # the dashboard's simulator: the 3D room of simworld/room.py
            from dashboard.simulator import RoomCapture
            cls = RoomCapture
        return cls(side=side, name=name,
                   fps=float(q.get("fps", 15)),
                   latency=float(q["latency"]) if "latency" in q else None,
                   jitter=float(q["jitter"]) if "jitter" in q else None,
                   width=int(q.get("width", 640)), height=int(q.get("height", 360)),
                   drop_after=q.get("drop_after"))

    # --- VideoCapture API ---
    def isOpened(self) -> bool:
        return self.opened

    def grab(self) -> bool:
        if not self.opened:
            return False
        self.k += 1
        if self.drop_after and self.k > self.drop_after and self.name not in _DROPS_DONE:
            _DROPS_DONE.add(self.name)                         # simulate ONE dropped stream
            self.opened = False
            return False
        t_cap = self.t0 + self.phase + self.k / self.fps
        now = time.time()
        if t_cap < now - 1.0:                                  # fell behind (slow PC): skip ahead
            self.k = int((now - self.t0) * self.fps)
            t_cap = self.t0 + self.phase + self.k / self.fps
        arrival = t_cap + self.latency + float(self.rng.exponential(self.jitter))
        wait = arrival - time.time()
        if wait > 0:
            time.sleep(wait)
        self._t_cap = t_cap
        return True

    def retrieve(self):
        return True, self._render(self._t_cap)

    def read(self):
        return (self.grab() and self.retrieve()) or (False, None)

    def get(self, prop) -> float:
        if prop == cv2.CAP_PROP_POS_MSEC:
            return (self._t_cap - self.cam_clock0) * 1000.0     # camera clock, NOT laptop clock
        if prop == cv2.CAP_PROP_FPS:
            return self.fps
        if prop == cv2.CAP_PROP_FRAME_WIDTH:
            return float(self.w)
        if prop == cv2.CAP_PROP_FRAME_HEIGHT:
            return float(self.h)
        return 0.0

    def set(self, prop, value) -> bool:
        return False

    def release(self) -> None:
        self.opened = False

    # --- drawing the fake view ---
    def _render(self, t: float) -> np.ndarray:
        _, x, _y, heading, moving = WORLD.pose_at(t)
        tex = self.texture
        th, tw = tex.shape[:2]
        zoom = 1.0 + 0.12 * (x % 4.0)                           # driving forward = scene grows
        cw, ch = int(self.w / zoom), int(self.h / zoom)
        cx = int(tw / 2 - heading * self.PX_PER_DEG) + self.shift   # turning left = scene slides right
        cols = np.arange(cx - cw // 2, cx - cw // 2 + cw) % tw
        top = th // 2 - ch // 2
        view = np.take(tex[top:top + ch], cols, axis=1)
        img = cv2.resize(view, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
        if moving:                                              # motion blur while the rover moves
            img = cv2.blur(img, (15, 3))
        if WORLD.led_on(t):                                     # the sync LED
            cv2.circle(img, (int(self.w * 0.82) + self.shift, int(self.h * 0.22)), 7, (255, 255, 255), -1)
        noise = self.rng.normal(0, 2.0, img.shape)              # sensor noise (also = "not frozen")
        return np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)


# ============================================================================ rover
class FakeRover(RoverLink):
    """A pretend ESP32 + rover. Same methods as RoverLink (drive_distance, turn, sync_blink,
    sync_clock, read, ...). Moves the simulated world so the fake cameras see the motion."""

    def __init__(self, world: SimWorld = WORLD, speed_mps=0.25, turn_dps=60.0, wall_at_m=None):
        self.transport = "sim"
        self.world = world
        self.speed = speed_mps
        self.turn_rate = turn_dps
        self.wall_at_m = wall_at_m
        self.t_boot = time.time() - 12.345                     # ESP32 clock started a while ago
        self.lock = threading.Lock()
        self.packets: list[Telemetry] = []
        self.lines: list[str] = []
        self.x = self.y = self.heading = 0.0
        self.action = None                                     # ("D", metres_left, dir, body_angle_rad) / ("T", deg_left, dir)
        self.move_failed = False
        self.blinks = []                                       # pending blink on-times
        self.sent: list[str] = []
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def esp_ms(self, t=None) -> int:
        return int(((t or time.time()) - self.t_boot) * 1000)

    # --- RoverLink interface ---
    def send(self, text: str) -> None:
        self.sent.append(text)
        parts = text.strip().split()
        if not parts:
            return
        cmd = parts[0].upper()
        with self.lock:
            if cmd in ("D", "PD") and len(parts) > 1:
                cm = float(parts[1])
                self.action = ("D", abs(cm) / 100.0, 1 if cm >= 0 else -1, 0.0)
                self.move_failed = False
            elif cmd == "C" and len(parts) > 2:                  # crab: move towards an angle, no turning
                deg, cm = float(parts[1]), float(parts[2])
                self.action = ("D", abs(cm) / 100.0, 1 if cm >= 0 else -1, np.radians(deg))
                self.move_failed = False
            elif cmd in ("T", "PT") and len(parts) > 1:
                deg = float(parts[1])
                self.action = ("T", abs(deg), 1 if deg >= 0 else -1)
                self.move_failed = False
            elif cmd in ("S", "E", "M", "V"):
                self.action = None
            elif cmd == "L":
                n = int(parts[1]) if len(parts) > 1 else 3
                start = time.time() + 0.05
                self.blinks += [start + i * 0.5 for i in range(n)]   # 100 ms on, 400 ms off
            elif cmd == "Q" and len(parts) > 1:
                self.lines.append(f"q,{parts[1]},{self.esp_ms()}")

    def read(self):
        with self.lock:
            packets, lines = self.packets, self.lines
            self.packets, self.lines = [], []
        return packets, lines

    def close(self, disarm: bool = True) -> None:
        self._running = False

    # --- physics + telemetry, 100 Hz ---
    def _loop(self) -> None:
        last, last_tel = time.time(), 0.0
        while self._running:
            time.sleep(0.01)
            now = time.time()
            dt, last = now - last, now
            with self.lock:
                moving = False
                if self.action and self.action[0] == "D":
                    _, left, direction, body = self.action
                    step = min(self.speed * dt, left)
                    travel = np.radians(self.heading) + body                 # direction of travel in the world
                    fwd_share = direction * np.cos(body)                     # forward part (ultrasonic sees this)
                    ahead = self.x + direction * step * np.cos(travel)
                    if fwd_share > 0.3 and self.wall_at_m is not None and ahead > self.wall_at_m - 0.20:
                        self.action, self.move_failed = None, True    # blocked by the safety stop
                    else:
                        self.x += direction * step * np.cos(travel)
                        self.y += direction * step * np.sin(travel)
                        left -= step
                        self.action = ("D", left, direction, body) if left > 1e-4 else None
                        moving = True
                elif self.action and self.action[0] == "T":
                    _, left, direction = self.action
                    step = min(self.turn_rate * dt, left)
                    self.heading += direction * step
                    left -= step
                    self.action = ("T", left, direction) if left > 1e-4 else None
                    moving = True
                for t_on in [b for b in self.blinks if b <= now]:      # LED blinks
                    self.blinks.remove(t_on)
                    self.world.add_blink(t_on, t_on + 0.1)
                    self.lines.append(f"B,{self.esp_ms(t_on)}")
                self.world.set_pose(now, self.x, self.y, self.heading, moving)

                if now - last_tel >= 0.1:                               # telemetry 10x per second
                    last_tel = now
                    dist = (self.wall_at_m - self.x) * 100 if self.wall_at_m is not None else 300.0
                    state = "STOP" if dist < 20 else "SLOW" if dist < 45 else "CLEAR"
                    pwm = 120 if moving else 0
                    turning = bool(self.action and self.action[0] == "T")
                    driving = bool(self.action and self.action[0] == "D")
                    self.packets.append(Telemetry(
                        self.esp_ms(now), dist, state, pwm, pwm, False, "MANUAL", self.x, self.y,
                        self.heading, float(np.hypot(self.x, self.y)), False, -1, turning, False, 0,
                        True, False, "FOLLOW", -55, -1, False, driving, self.move_failed))
