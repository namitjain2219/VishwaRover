"""The dashboard's simulator: a pretend rover + two pretend phones inside the simulated 3D room.

Builds on what already exists (capture/sim.py and simworld/room.py):
  SimRover     FakeRover that also follows the firmware's rules, so the page can be tested honestly:
               0.5 s drive watchdog, latched emergency stop, arming, the 15 s rule, explore, return home,
               obstacle slow / stop from a ray cast into the room, link timeout in a measured move.
  RoomCapture  SimCapture whose picture is the 3D room seen from the rover's true position, so depth
               and mapping work on what it records. Chosen with the source text  sim:left?scene=room
  BENCH        switches for faults (phone off, link cut, wheel stuck ...) used by the page and the tests

Differences from the real rover, on purpose: it is faster (0.25 m/s at power 150) and its
odometry is only 2 % wrong. Nothing here proves how the real motors, Wi-Fi or phones behave.
"""
from __future__ import annotations

import collections
import math
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from capture.sim import WORLD, FakeRover, SimCapture
from sensors.rover_link import Telemetry
from simworld.room import Room, StereoRig

# the firmware's own numbers (firmware/rover_esp32/config.h)
STOP_CM, SLOW_CM, HYSTERESIS_CM, MAX_RANGE_CM = 20, 45, 5, 400
SLOW_MIN_SCALE = 0.35
CMD_TIMEOUT_S, LINK_TIMEOUT_S, AUTO_IDLE_S = 0.5, 1.5, 15.0
AUTO_MAX_PWM, CRAB_MAX_PWM, TILT_HUMAN_MAX_PWM = 140, 120, 100
GEOFENCE_M, EXPLORE_MAX_S = 10.0, 300.0
CRUMB_SPACING_M, CRUMB_LOOP_CUT_M, ARRIVE_M = 0.5, 0.4, 0.25
BODY_RADIUS_M = 0.17
MPS_PER_PWM = 0.25 / 150


# ============================================================================ fault switches
@dataclass
class Bench:
    camera_off: dict = field(default_factory=lambda: {"left": False, "right": False})
    camera_frozen: dict = field(default_factory=lambda: {"left": False, "right": False})
    link_cut: bool = False
    obstacle: bool = False        # something held 16 cm in front of the sensor
    tilt: bool = False
    stuck: bool = False

    SWITCHES = ("left_off", "right_off", "left_frozen", "right_frozen", "link_cut", "obstacle", "tilt", "stuck")

    def reset(self) -> None:
        for name in self.SWITCHES:
            self.set(name, False)

    def set(self, name: str, on: bool) -> bool:
        if name not in self.SWITCHES:
            return False
        side, _, what = name.partition("_")
        if what == "off":
            self.camera_off[side] = on
        elif what == "frozen":
            self.camera_frozen[side] = on
        else:
            setattr(self, name, on)
        return True

    def as_dict(self) -> dict:
        return {"left_off": self.camera_off["left"], "right_off": self.camera_off["right"],
                "left_frozen": self.camera_frozen["left"], "right_frozen": self.camera_frozen["right"],
                "link_cut": self.link_cut, "obstacle": self.obstacle, "tilt": self.tilt, "stuck": self.stuck}


BENCH = Bench()


# ============================================================================ fast picture of the room
class RoomView:
    """Draws the room by warping flat wall pictures into place: about 40x faster than the exact ray
    tracer in simworld/room.py, which would take 0.6 s per picture."""

    PX_PER_M = 100

    def __init__(self, room: Room | None = None, rig: StereoRig | None = None):
        self.room, self.rig = room or Room(), rig or StereoRig()
        self.rng = np.random.default_rng(11)
        lo, hi = self.room.lo, self.room.hi
        self.walls = [self._face(lo, hi, axis, side, "room") for axis in range(3) for side in (0, 1)]
        self.boxes = []
        for k, b in enumerate(self.room.boxes):
            blo, bhi = np.array(b.lo, float), np.array(b.hi, float)
            self.boxes.append(((blo + bhi) / 2, [self._face(blo, bhi, a, s, k) for a in range(3) for s in (0, 1)
                                                 if not (a == 2 and s == 0)]))

    # ---------------------------------------------------------------- the wall pictures
    def _face(self, lo, hi, axis, side, what):
        u, v = [a for a in range(3) if a != axis]
        size = hi - lo
        w, h = int(round(size[u] * self.PX_PER_M)), int(round(size[v] * self.PX_PER_M))
        origin = lo.copy()
        origin[axis] = (lo if side == 0 else hi)[axis]
        eu, ev = np.zeros(3), np.zeros(3)
        eu[u], ev[v] = size[u], size[v]
        normal = np.zeros(3)
        normal[axis] = (1 if side == 0 else -1) * (1 if what == "room" else -1)      # room: inwards, box: outwards
        return {"tex": self._paint(what, axis, side, w, h), "origin": origin, "eu": eu, "ev": ev,
                "w": w, "h": h, "normal": normal}

    def _detail(self, w, h, strength):
        """Random detail at two sizes, so stereo matching has something to hold on to."""
        fine = cv2.resize(self.rng.random((h // 3 + 2, w // 3 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        coarse = cv2.resize(self.rng.random((h // 22 + 2, w // 22 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        return ((fine - 0.5) * 1.1 + (coarse - 0.5) * 0.8)[..., None] * strength

    def _paint(self, what, axis, side, w, h):
        """Texture rows run along v (upwards for walls), columns along u. Colours are BGR."""
        img = np.zeros((h, w, 3), np.float32)
        rng = self.rng
        if what == "room" and axis == 2 and side == 0:                      # floor: 40 cm tiles
            img[:] = (104, 128, 142)
            for i in range(0, h, 40):
                for j in range(0, w, 40):
                    img[i:i + 40, j:j + 40] += rng.uniform(-13, 13)
            img[::40], img[:, ::40] = 74, 74
            strength = 62
        elif what == "room" and axis == 2:                                  # ceiling
            img[:] = (196, 200, 202)
            strength = 26
        elif what == "room" and axis == 0 and side == 1 and self.room.plain_wall == "back":
            img[:] = (214, 217, 219)                                        # blank white paint: stereo fails here
            img[:12] = (92, 104, 112)
            return img.astype(np.uint8)
        elif what == "room":                                                # painted walls with posters
            img[:] = {(0, 0): (150, 160, 128), (1, 0): (160, 178, 188), (1, 1): (170, 158, 122)}[(axis, side)]
            colours = [(70, 92, 186), (150, 108, 46), (62, 150, 196), (96, 128, 74), (70, 62, 58), (182, 196, 208)]
            x = 30
            while x < w - 60:
                pw, ph, py = int(rng.integers(38, 76)), int(rng.integers(44, 74)), int(rng.integers(46, 82))
                c = np.array(colours[int(rng.integers(len(colours)))], np.float32)
                img[py - 3:py + ph + 3, x - 3:x + pw + 3] = (232, 236, 238)
                img[py:py + ph, x:x + pw] = c
                for _ in range(6):
                    ax, ay = x + int(rng.integers(3, pw - 12)), py + int(rng.integers(3, ph - 10))
                    cv2.rectangle(img, (ax, ay), (ax + int(rng.integers(5, 12)), ay + int(rng.integers(3, 9))),
                                  tuple(float(v) for v in 255 - c * 0.7), -1)
                x += pw + int(rng.integers(22, 70))
            img[:9] = (66, 78, 86)                                          # skirting board
            strength = 48
        else:                                                               # crates
            img[:] = [(82, 134, 178), (118, 128, 92), (92, 112, 158)][what % 3]
            step = 12
            for i in range(0, h, step):
                img[i:i + step] += rng.uniform(-16, 16)
                img[i:i + 1] = 48
            img[:4], img[-4:], img[:, :4], img[:, -4:] = 62, 62, 62, 62
            strength = 58
        return np.clip(img + self._detail(w, h, strength), 0, 255).astype(np.uint8)

    # ---------------------------------------------------------------- drawing
    def render(self, x, y, heading_deg, side="left") -> np.ndarray:
        T = self.rig.camera_to_world(x, y, heading_deg, side)
        R, c = T[:3, :3], T[:3, 3]
        out = np.zeros((self.rig.height, self.rig.width, 3), np.uint8)
        for f in self.walls:
            self._draw(out, f, R, c)
        for centre, faces in sorted(self.boxes, key=lambda b: -np.linalg.norm(b[0] - c)):
            for f in faces:
                if np.dot(f["normal"], c - f["origin"]) > 0:                # the side that faces us
                    self._draw(out, f, R, c)
        return out

    def _draw(self, out, f, R, c, near=0.03):
        # corners in camera axes, cut off at the near plane
        base = R.T @ (f["origin"] - c)
        du, dv = R.T @ f["eu"], R.T @ f["ev"]
        poly = [base, base + du, base + du + dv, base + dv]
        cut = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            if a[2] >= near:
                cut.append(a)
            if (a[2] >= near) != (b[2] >= near):
                cut.append(a + (b - a) * (near - a[2]) / (b[2] - a[2]))
        if len(cut) < 3:
            return
        K, H, W = self.rig.K, self.rig.height, self.rig.width
        p = np.array(cut)
        px = np.stack([K[0, 0] * p[:, 0] / p[:, 2] + K[0, 2], K[1, 1] * p[:, 1] / p[:, 2] + K[1, 2]], 1)
        px = np.clip(px, -30000, 30000)
        x0, y0 = np.maximum(np.floor(px.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(px.max(0)).astype(int) + 2, (W, H))
        if x1 <= x0 or y1 <= y0:
            return
        # texture pixel (s, t) -> picture pixel, then shifted to the region we draw
        M = K @ np.column_stack([du / f["w"], dv / f["h"], base + du * 0.5 / f["w"] + dv * 0.5 / f["h"]])
        M = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1.0]]) @ M
        size = (int(x1 - x0), int(y1 - y0))
        warped = cv2.warpPerspective(f["tex"], M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        mask = np.zeros((size[1], size[0]), np.uint8)
        cv2.fillConvexPoly(mask, np.round((px - (x0, y0)) * 16).astype(np.int32), 255, lineType=cv2.LINE_8, shift=4)
        cv2.copyTo(warped, mask, out[y0:y1, x0:x1])


_VIEW: RoomView | None = None
_VIEW_LOCK = threading.Lock()


def room_view() -> RoomView:
    global _VIEW
    with _VIEW_LOCK:
        if _VIEW is None:
            _VIEW = RoomView()
        return _VIEW


class RoomCapture(SimCapture):
    """A pretend phone standing on the pretend rover, looking into the 3D room."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.view = room_view()
        self.w, self.h = self.view.rig.width, self.view.rig.height
        self._noise = [self.rng.normal(0, 2.0, (self.h + 16, self.w + 16, 3)).astype(np.int8) for _ in range(3)]
        self._clean, self._clean_pose = None, None
        self._frozen = None
        if BENCH.camera_off[self.side]:
            self.opened = False

    def grab(self) -> bool:
        if BENCH.camera_off[self.side]:
            self.opened = False
            return False
        return super().grab()

    def _render(self, t: float) -> np.ndarray:
        if BENCH.camera_frozen[self.side] and self._frozen is not None:
            return self._frozen.copy()
        _, x, y, heading, moving = WORLD.pose_at(t)
        pose = (round(x, 4), round(y, 4), round(heading, 2))
        if pose != self._clean_pose:
            self._clean, self._clean_pose = self.view.render(*pose, self.side), pose
        img = self._clean
        if moving:
            img = cv2.blur(img, (5, 3))
        n = self._noise[int(self.rng.integers(3))]
        i, j = int(self.rng.integers(16)), int(self.rng.integers(16))
        img = np.clip(img.astype(np.int16) + n[i:i + self.h, j:j + self.w], 0, 255).astype(np.uint8)
        if WORLD.led_on(t):
            cv2.circle(img, (int(self.w * 0.82), int(self.h * 0.22)), 7, (255, 255, 255), -1)
        self._frozen = img
        return img


# ============================================================================ the pretend rover
def _wrap(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


class SimRover(FakeRover):
    """FakeRover plus the firmware's safety and autonomy rules (a port of autonomy.h + safety.h)."""

    TURN_DPS = 60.0

    def __init__(self, room: Room | None = None, odo_scale=1.02, turn_scale=1.015, auto_idle_s=AUTO_IDLE_S):
        self.room = room or room_view().room
        self.odo_scale, self.turn_scale, self.auto_idle_s = odo_scale, turn_scale, auto_idle_s
        self.tx = self.ty = self.th = 0.0                      # TRUE pose (what the cameras see)
        self.mode, self.armed, self.estop, self.need_help = "MANUAL", False, False, False
        self.safety, self.distance = "CLEAR", 300.0
        self.human = (0, 0, 0)                                 # left, right, side
        self.planner = (0, 0)
        self.t_human = self.t_drive = self.t_plan = self.t_laptop = 0.0
        self.t_mode = time.time()
        self.crumbs: list[tuple[float, float]] = []
        self.home_step, self.t_step, self.detours, self.left_to_go = "FOLLOW", 0.0, 0, 0.0
        self.out = (0, 0)
        self.t_stuck = 0.0
        self.stopped_at: float | None = time.time()            # when the wheels last came to rest (for tests)
        super().__init__(world=WORLD, turn_dps=self.TURN_DPS)
        self.sent = collections.deque(maxlen=400)              # FakeRover keeps every message for ever

    # ---------------------------------------------------------------- commands
    def send(self, text: str) -> None:
        self.sent.append(text)
        if BENCH.link_cut:
            return
        parts = text.strip().split()
        if not parts:
            return
        now, cmd = time.time(), parts[0].upper()
        num = []
        for p in parts[1:]:
            try:
                num.append(float(p))
            except ValueError:
                return
        with self.lock:
            self.t_laptop = now
            if cmd in ("M", "V", "D", "T", "C", "A", "O", "S", "K"):
                self.t_human = now
                self._set_mode("MANUAL")
                self.action, self.human = None, (0, 0, 0)
            if cmd == "M" and len(num) == 2:
                self.human, self.t_drive = (*num, 0), now
            elif cmd == "V" and len(num) == 3:
                f, side, t = num
                self.human, self.t_drive = (f + t, f - t, side), now
            elif cmd == "D" and num:
                self._start_drive(num[0], 0.0)
            elif cmd == "C" and len(num) == 2:
                self._start_drive(num[1], num[0])
            elif cmd == "T" and num:
                self._start_turn(num[0])
            elif cmd in ("O", "A"):
                self.move_failed = True
            elif cmd == "G":
                self.t_human = now
                self._set_mode("HOME")
            elif cmd == "X":
                self.t_human = now
                if self.safety != "FAULT":
                    self._set_mode("EXPLORE")
            elif cmd in ("Y1", "Y0"):
                self.t_human, self.armed = now, cmd == "Y1"
                if not self.armed:
                    self._set_mode("MANUAL")
            elif cmd == "Z":
                self.t_human = now
                self.x = self.y = self.heading = 0.0
                self.crumbs = []
            elif cmd == "E":
                self.estop, self.armed, self.human, self.action = True, False, (0, 0, 0), None
                self._set_mode("MANUAL")
            elif cmd == "R":
                self.estop, self.human, self.t_human = False, (0, 0, 0), now
            elif cmd in ("P", "PT", "PD", "PG") and self.mode == "EXPLORE":
                if cmd == "PG":
                    self._set_mode("HOME")
                elif cmd == "PT" and num:
                    self._start_turn(num[0]); self.t_plan = now
                elif cmd == "PD" and num:
                    self._start_drive(num[0], 0.0); self.t_plan = now
                elif cmd == "P" and len(num) == 2 and not self.action:
                    self.planner, self.t_plan = (num[0], num[1]), now
            elif cmd == "L":
                start = now + 0.05
                self.blinks += [start + i * 0.5 for i in range(int(num[0]) if num else 3)]
            elif cmd == "Q" and num:
                self.lines.append(f"q,{parts[1]},{self.esp_ms()}")

    def read(self):
        packets, lines = super().read()
        return ([], []) if BENCH.link_cut else (packets, lines)

    def _start_drive(self, cm: float, body_deg: float) -> None:
        self.action = ("D", abs(cm) / 100.0, 1 if cm >= 0 else -1, math.radians(body_deg))
        self.move_failed = False

    def _start_turn(self, deg: float) -> None:
        self.action = ("T", abs(deg), 1 if deg >= 0 else -1)
        self.move_failed = False

    def _set_mode(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode, self.t_mode, self.action, self.planner = mode, time.time(), None, (0, 0)
        self.home_step, self.detours = "FOLLOW", 0
        if mode != "PARKED":
            self.need_help = False

    # ---------------------------------------------------------------- sensing
    def _ping(self) -> None:
        if BENCH.obstacle:
            d = 16.0
        else:
            h = math.radians(self.th)
            origin = np.array([self.tx + 0.12 * math.cos(h), self.ty + 0.12 * math.sin(h), 0.10])
            a = h + np.radians(np.linspace(-7, 7, 7))
            rays = np.stack([np.cos(a), np.sin(a), np.full(7, 1e-9)], 1)
            t, _ = self.room.cast(origin, rays)
            d = min(float(t.min()) * 100, MAX_RANGE_CM)
        self.distance = round(d, 1)
        if self.safety in ("STOP", "FAULT") and d < STOP_CM + HYSTERESIS_CM or d < STOP_CM:
            self.safety = "STOP"
        else:
            self.safety = "SLOW" if d < SLOW_CM else "CLEAR"

    # ---------------------------------------------------------------- who drives (autonomy.h)
    def _choose(self, now: float):
        """(left, right, side) wanted this tick."""
        if self.estop:
            self.action = None
            return 0, 0, 0
        link = now - self.t_laptop < LINK_TIMEOUT_S
        if BENCH.tilt and self.mode in ("EXPLORE", "HOME"):
            self._set_mode("PARKED")
            self.need_help = True
        if self.mode == "MANUAL":
            if not link and self.action:                       # laptop gone in a measured move: stop
                self.action, self.move_failed = None, True
            if self.armed and not self.action and now - self.t_human > self.auto_idle_s:
                self._set_mode("EXPLORE" if link else "HOME")
            if self.action:
                return self._step_action()
            return self.human if now - self.t_drive < CMD_TIMEOUT_S else (0, 0, 0)
        if self.mode == "EXPLORE":
            if not link or math.hypot(self.x, self.y) > GEOFENCE_M or now - self.t_mode > EXPLORE_MAX_S:
                self._set_mode("HOME")
                return 0, 0, 0
            if self.action:
                return self._step_action()
            return (*self.planner, 0) if now - self.t_plan < CMD_TIMEOUT_S else (0, 0, 0)
        if self.mode == "HOME":
            return self._go_home(now)
        return 0, 0, 0

    def _step_action(self):
        if self.action[0] == "T":
            return -120 * self.action[2], 120 * self.action[2], 0
        _, _, direction, body = self.action
        if abs(math.cos(body)) > 0.5:
            v = 150 * direction * math.copysign(1, math.cos(body))
            return v, v, 0
        return 0, 0, 120 * direction * math.copysign(1, math.sin(body))

    def _go_home(self, now: float):
        tx, ty = self.crumbs[-1] if self.crumbs else (0.0, 0.0)
        blocked = self.safety in ("STOP", "FAULT") or BENCH.stuck
        if self.home_step == "FOLLOW":
            if math.hypot(tx - self.x, ty - self.y) < ARRIVE_M:
                if self.crumbs:
                    self.crumbs.pop(); self.detours = 0
                else:
                    self._set_mode("PARKED")
                return 0, 0, 0
            err = _wrap(math.degrees(math.atan2(ty - self.y, tx - self.x)) - self.heading)
            if self.action:                                    # finish the measured turn first, as autonomy.h does
                return self._step_action()
            if abs(err) > 25:
                self._start_turn(err)
                return 0, 0, 0
            if blocked:
                self.home_step, self.t_step = "WAIT", now
                return 0, 0, 0
            return AUTO_MAX_PWM - 2 * err, AUTO_MAX_PWM + 2 * err, 0
        if self.home_step == "WAIT":
            if not blocked:
                self.home_step = "FOLLOW"
            elif now - self.t_step > 3.0:
                self.detours += 1
                if self.detours > 4:
                    self._set_mode("PARKED")
                    self.need_help = True
                    return 0, 0, 0
                self.home_step, self.t_step = "BACK", now
            return 0, 0, 0
        if self.home_step == "BACK":
            if now - self.t_step > 1.2:
                self._start_turn((1 if self.detours % 2 else -1) * (45 if self.detours <= 2 else 90))
                self.home_step = "DTURN"
            return -100, -100, 0
        if self.home_step == "DTURN":
            if self.action:
                return self._step_action()
            self.home_step, self.t_step = "DFWD", now
            return 0, 0, 0
        if blocked:                                            # DFWD: past the obstacle, then aim again
            self.home_step, self.t_step = "WAIT", now
            return 0, 0, 0
        if now - self.t_step > 2.6:
            self.home_step = "FOLLOW"
        return 112, 112, 0

    # ---------------------------------------------------------------- physics
    def _move(self, L, R, side, dt, now) -> bool:
        """Applies the safety layer, moves the rover, returns True while it moves."""
        cap = 255 if self.mode == "MANUAL" else AUTO_MAX_PWM
        if BENCH.tilt:
            cap = min(cap, TILT_HUMAN_MAX_PWM)
        L, R = max(-cap, min(cap, L)), max(-cap, min(cap, R))
        side = max(-CRAB_MAX_PWM, min(CRAB_MAX_PWM, side))
        fwd = (L + R) / 2
        if fwd > 0 and L >= 0 and R >= 0:
            if self.safety in ("STOP", "FAULT"):
                L = R = fwd = 0
                if self.action and self.action[0] == "D":
                    self.action, self.move_failed = None, True
            elif self.safety == "SLOW":
                f = max(0.0, min(1.0, (self.distance - STOP_CM) / (SLOW_CM - STOP_CM)))
                k = SLOW_MIN_SCALE + (1 - SLOW_MIN_SCALE) * f
                L, R = max(L * k, min(L, 110)), max(R * k, min(R, 110))
                fwd = (L + R) / 2
        if BENCH.stuck and (L or R or side):
            self.t_stuck = now + 1.0
            self.out = (int(L), int(R))
            if self.action:
                self.action, self.move_failed = None, True
            return False
        if not (L or R or side):
            self.out = (0, 0)
            return False
        spin = (R - L) / 2
        dth = spin / 120 * self.TURN_DPS * dt
        ds, dl = fwd * MPS_PER_PWM * dt, side * MPS_PER_PWM * dt
        if self.action and self.action[0] == "T":
            dth = math.copysign(min(abs(dth), self.action[1]), dth)
            left = self.action[1] - abs(dth)
            self.action = ("T", left, self.action[2]) if left > 1e-3 else None
        elif self.action:
            step = min(abs(ds) + abs(dl), self.action[1])
            ds, dl = (math.copysign(step, ds), 0.0) if ds else (0.0, math.copysign(step, dl))
            left = self.action[1] - step
            self.action = ("D", left, *self.action[2:]) if left > 1e-4 else None
        h = math.radians(self.th)
        nx, ny = self.tx + ds * math.cos(h) - dl * math.sin(h), self.ty + ds * math.sin(h) + dl * math.cos(h)
        if self.room.inside_free_space(nx, ny, BODY_RADIUS_M):
            self.tx, self.ty = nx, ny
            ho = math.radians(self.heading)                     # what the rover BELIEVES: 2 % too far
            self.x += self.odo_scale * (ds * math.cos(ho) - dl * math.sin(ho))
            self.y += self.odo_scale * (ds * math.sin(ho) + dl * math.cos(ho))
        elif self.action:                                       # pushed against something it cannot see
            self.action, self.move_failed = None, True
        self.th = _wrap(self.th + dth)
        self.heading = _wrap(self.heading + dth * self.turn_scale)
        self.out = (int(L), int(R)) if (L or R) else (int(abs(side)), int(abs(side)))
        return True

    def _crumb(self) -> None:
        lx, ly = self.crumbs[-1] if self.crumbs else (0.0, 0.0)
        if math.hypot(self.x - lx, self.y - ly) < CRUMB_SPACING_M:
            return
        if math.hypot(self.x, self.y) < CRUMB_LOOP_CUT_M:
            self.crumbs = []
            return
        for i, (cx, cy) in enumerate(self.crumbs[:-2]):
            if math.hypot(self.x - cx, self.y - cy) < CRUMB_LOOP_CUT_M:
                self.crumbs = self.crumbs[:i + 1]
                return
        self.crumbs = (self.crumbs + [(self.x, self.y)])[-300:]

    def _loop(self) -> None:
        last, last_tel, last_ping = time.time(), 0.0, 0.0
        while self._running:
            time.sleep(0.01)
            now = time.time()
            dt, last = min(now - last, 0.1), now
            with self.lock:
                if now - last_ping >= 0.06:
                    last_ping = now
                    self._ping()
                if self.mode != "HOME":
                    self._crumb()
                moving = self._move(*self._choose(now), dt, now)
                if moving:
                    self.stopped_at = None
                elif self.stopped_at is None:
                    self.stopped_at = now
                for t_on in [b for b in self.blinks if b <= now]:
                    self.blinks.remove(t_on)
                    self.world.add_blink(t_on, t_on + 0.1)
                    self.lines.append(f"B,{self.esp_ms(t_on)}")
                self.world.set_pose(now, self.tx, self.ty, self.th, moving)
                if now - last_tel >= 0.1:
                    last_tel = now
                    idle = self.mode == "MANUAL" and self.armed and not self.estop
                    auto_in = max(0.0, self.auto_idle_s - (now - self.t_human)) if idle else -1
                    self.packets = self.packets[-50:] + [Telemetry(
                        self.esp_ms(now), self.distance, self.safety, *self.out, self.estop, self.mode,
                        round(self.x, 2), round(self.y, 2), round(self.heading, 1),
                        round(math.hypot(self.x, self.y), 2), self.armed, round(auto_in, 1),
                        bool(self.action and self.action[0] == "T"), now < self.t_stuck, len(self.crumbs),
                        True, self.need_help, self.home_step, -55, -1, False,
                        bool(self.action and self.action[0] == "D"), self.move_failed,
                        27.5 if BENCH.tilt else 0.4, 1.8 if BENCH.tilt else -0.6, BENCH.tilt)]
