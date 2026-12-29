"""The one owner of the rover link. Everything that talks to the rover goes through RoverHub.

  browser --> server --> RoverHub --> RoverLink / SimRover --> rover
  recorder, explorer --> SharedLink --^        (same commands as RoverLink, no second connection)

SAFETY RULES KEPT HERE (the ESP32 keeps its own rules underneath, unchanged):
  1. STOP latches in this program at once, is repeated until the rover confirms it, and blocks every
     command that could move the rover until Release. If the ESP32 restarts and forgets, it is sent again.
  2. Hold-to-drive needs a fresh message from the page every ~0.1 s. Each one must quote a status message
     the page received less than a moment ago, so a frozen page (or old messages arriving late) can not
     drive. Too old -> stop.
  3. The page in control must keep answering. Silent for page_lost_s -> stop, disarm, cancel a recording:
     with no page open there is nobody to press STOP, so the rover does not move.
  4. A drive press that was ended for any reason stays ended. It never resumes by itself.
  5. Autonomy is disarmed whenever this program starts.
"""
from __future__ import annotations

import collections
import math
import threading
import time

from sensors.auto_explore import Explorer
from sensors.rover_link import RoverLink, Telemetry

MOVES = {"M", "V", "D", "T", "C", "A", "O", "P", "PT", "PD", "PG", "X", "G", "K", "Y1"}   # blocked while stopped
DIRECTIONS = {"forward", "back", "left", "right", "slide_left", "slide_right"}
SEEN_CELL_M = 0.10            # size of the "front sensor looked here" squares
SEEN_MAX_M = 1.5              # do not claim floor further than this from one ultrasonic beam


class RunCancelled(RuntimeError):
    """Raised inside the recorder when it has lost the right to drive (STOP, page closed, link lost)."""


class EventLog:
    """What happened, in plain words. Newest last."""

    def __init__(self, size: int = 400):
        self._items = collections.deque(maxlen=size)
        self._lock = threading.Lock()
        self._next = 1
        self._last: dict = {}

    def add(self, text: str, level: str = "info", key: str | None = None, every_s: float = 0.0) -> None:
        """`key` + `every_s`: the same kind of event is not repeated more often than that."""
        now = time.time()
        with self._lock:
            if key and now - self._last.get(key, 0) < every_s:
                return
            if key:
                self._last[key] = now
            self._items.append({"id": self._next, "t": round(now, 3), "level": level, "text": text})
            self._next += 1

    def after(self, last_id: int) -> list[dict]:
        with self._lock:
            return [e for e in self._items if e["id"] > last_id]


class SharedLink(RoverLink):
    """Looks like a RoverLink to the recorder and explorer, but uses the hub's one connection."""

    def __init__(self, hub: "RoverHub", name: str, with_reading: bool = True):   # no super().__init__: opens nothing
        self.transport = "shared"
        self.hub, self.name = hub, name
        self.cancelled: str | None = None
        self._box = collections.deque(maxlen=500) if with_reading else None
        self._lines = collections.deque(maxlen=100)
        if with_reading:
            hub.attach(self)

    def deliver(self, packets, lines) -> None:
        self._box.extend(packets)
        self._lines.extend(lines)

    def _check(self) -> None:
        if self.cancelled:
            raise RunCancelled(self.cancelled)

    def send(self, text: str) -> None:
        self._check()
        self.hub.send_from_program(text)

    def read(self):
        self._check()
        packets, lines = [], []
        while self._box:
            packets.append(self._box.popleft())
        while self._lines:
            lines.append(self._lines.popleft())
        return packets, lines

    def close(self, disarm: bool = True) -> None:
        self.hub.detach(self)


class RoverHub:
    def __init__(self, cfg: dict, make_link, events: EventLog | None = None, simulated: bool = False):
        d = cfg.get("dashboard", {}) or {}
        self.cfg, self.make_link, self.simulated = cfg, make_link, simulated
        self.events = events or EventLog()
        self.hold_timeout_s = float(d.get("hold_timeout_s", 0.35))
        self.tick_age_s = float(d.get("page_delay_max_s", 0.8))
        self.page_lost_s = float(d.get("page_lost_s", 2.0))
        self.link_lost_s = float(d.get("link_lost_s", 1.0))
        self.period = 1.0 / float(cfg.get("rover", {}).get("send_rate_hz", 10))
        drive = cfg.get("drive", {})
        self.turn_speed = int(drive.get("turn_speed", 130))
        self.crab_speed = int(drive.get("crab_speed", 110))

        self.lock = threading.RLock()
        self.link: RoverLink | None = None
        self.link_error = ""
        self._retry_at = 0.0
        self.t: Telemetry | None = None
        self.t_rx = 0.0                              # monotonic time of the newest telemetry
        self._rx_times = collections.deque(maxlen=40)
        self.contact = "CONNECTING"                  # CONNECTING / OK / LOST
        self.lost_since: float | None = None
        self._shared: list[SharedLink] = []

        self.owner: str | None = None                # the browser tab that has control
        self.owner_seen = 0.0
        self.owner_closed = False                    # its page was closed: the next page may take over at once
        self.hold: dict | None = None
        self._dead_holds = collections.deque(maxlen=60)
        self._ticks = collections.OrderedDict()      # status number -> when it was sent

        self.stop_latched = False
        self.release_until = 0.0
        self.disarm_wanted = True                    # rule 5
        self._t_resend = 0.0
        self._t_send = 0.0
        self._stop_again_at = 0.0
        self._asked: dict | None = None              # one-time command that the rover has not confirmed yet

        self.recording: SharedLink | None = None
        self.explorer = Explorer(SharedLink(self, "explorer", with_reading=False), cfg.get("autonomy", {}) or {})
        self._last_mode = ""

        self.epoch = 0                               # +1 whenever the rover's own zero point changes
        self.path: list = [(0.0, 0.0)]
        self.seen: dict = {}                         # (ix, iy) -> 1 floor seen free, 2 echo
        self.seen_log: list = []                     # the same, in order, so pages can be sent only the news
        self._running = False
        self._thread: threading.Thread | None = None

    # ================================================================ life cycle
    def start(self) -> "RoverHub":
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="rover-hub", daemon=True)
        self._thread.start()
        return self

    def close(self) -> None:
        """Normal exit: stop and disarm, so quitting never makes the rover drive off."""
        self._running = False
        if self._thread:
            self._thread.join(2)
        with self.lock:
            if self.link:
                try:
                    if self.stop_latched:
                        self.link.emergency_stop()
                    self.link.close(disarm=True)
                except Exception:
                    pass
                self.link = None

    def attach(self, shared: SharedLink) -> None:
        with self.lock:
            self._shared.append(shared)

    def detach(self, shared: SharedLink) -> None:
        with self.lock:
            if shared in self._shared:
                self._shared.remove(shared)

    # ================================================================ sending
    def _raw(self, text: str) -> bool:
        """The only place that writes to the rover."""
        if self.link is None:
            return False
        try:
            self.link.send(text)
            return True
        except Exception as exc:                     # cable pulled, Wi-Fi gone
            self._link_failed(exc)
            return False

    def _send(self, text: str) -> bool:
        with self.lock:
            if self.stop_latched and text.split()[0].upper() in MOVES:
                return False
            return self._raw(text)

    def _ask(self, text: str, done, what: str = "") -> None:
        """Send a one-time command and repeat it until the rover's own status shows `done(status)`.
        Wi-Fi loses messages (29 Dec: 6 to 70 % of pings), and a lost "T 90" looked like a rover that ignores you."""
        now = time.monotonic()
        self._asked = {"text": text, "done": done, "what": what, "sent": now, "until": now + 3.0}
        self._send(text)

    def _repeat_asked(self, now: float) -> None:
        a = self._asked
        if a is None or self.t is None:
            return
        if self.t_rx > a["sent"] and a["done"](self.t):
            self._asked = None
        elif now > a["until"]:
            self._asked = None
            if a["what"]:
                self.events.add(f"The rover did not start: {a['what']}. Try again", "warn")
        elif self.contact == "OK" and self.t_rx - a["sent"] > 0.4:     # it had time to answer, and still shows nothing
            a["sent"] = now
            self._send(a["text"])

    def send_from_program(self, text: str) -> None:
        """Commands from the recorder / explorer. They may never lift a stop."""
        if text.split()[0].upper() in ("R", "Y1"):
            return
        self._send(text)

    def _link_failed(self, exc: Exception) -> None:
        self.link_error = _plain_link_error(exc, self.cfg)
        try:
            self.link.close(disarm=False)
        except Exception:
            pass
        self.link, self._retry_at = None, time.monotonic() + 1.5

    # ================================================================ the page in control
    def take_control(self, tab: str) -> None:
        with self.lock:
            self.owner_closed = False
            if tab == self.owner:
                self.owner_seen = time.monotonic()
                return
            if self.owner is not None:
                self._end_hold("control moved to another tab")
                self.events.add("Control moved to another browser tab", "info")
            self.owner, self.owner_seen = tab, time.monotonic()

    def page_closed(self, tab: str) -> None:
        """The connection of a tab ended. A held button stops at once; everything else gets
        page_lost_s, so reloading the page does not throw away a recording."""
        with self.lock:
            if tab == self.owner:
                self._end_hold("the page was closed")
                self.owner_closed = True

    def alive(self, tab: str, tick: int) -> None:
        with self.lock:
            sent = self._ticks.get(tick)
            if tab == self.owner and sent is not None and time.monotonic() - sent < self.page_lost_s:
                self.owner_seen, self.owner_closed = time.monotonic(), False

    def next_tick(self) -> int:
        with self.lock:
            n = next(reversed(self._ticks)) + 1 if self._ticks else 1
            self._ticks[n] = time.monotonic()
            while len(self._ticks) > 100:
                self._ticks.popitem(last=False)
            return n

    # ================================================================ human commands (return "" or why not)
    def _why_not(self, tab: str | None, moving: bool = True) -> str:
        if tab != self.owner:
            return "Another browser tab has control. Press Take control first."
        if moving and self.stop_latched:
            return "The rover is stopped. Press Release first."
        if self.contact != "OK":
            return "No contact with the rover, so the command was not sent."
        if moving and self.recording:
            return "The recording is driving the rover. Cancel it first."
        return ""

    def drive(self, tab: str, hold_id: str, direction: str, speed: int, tick: int) -> str:
        with self.lock:
            if hold_id in self._dead_holds:
                return ""                            # this press was already ended (rule 4)
            why = self._why_not(tab)
            if not why and direction not in DIRECTIONS:
                why = "Unknown direction."
            now = time.monotonic()
            if not why and now - self._ticks.get(tick, -1e9) > self.tick_age_s:
                why = "The page is running late, so the rover was stopped. Press again."
            if why:
                self._dead_holds.append(hold_id)
                if self.hold and self.hold["id"] == hold_id:
                    self._end_hold("the page was running late")
                return why
            fresh = self.hold is None or self.hold["id"] != hold_id or self.hold["dir"] != direction
            if self.hold and self.hold["id"] != hold_id:
                self._dead_holds.append(self.hold["id"])
            self._asked = None
            self.hold = {"id": hold_id, "dir": direction, "speed": max(0, min(255, int(speed))), "t": now}
            self._stop_again_at = 0.0
            if fresh:
                self._send_hold()
            return ""

    def _send_hold(self) -> None:
        d, v, t, c = self.hold["dir"], self.hold["speed"], self.turn_speed, self.crab_speed
        self._send({"forward": f"M {v} {v}", "back": f"M {-v} {-v}", "left": f"M {-t} {t}", "right": f"M {t} {-t}",
                    "slide_left": f"V 0 {c} 0", "slide_right": f"V 0 {-c} 0"}[d])
        self._t_send = time.monotonic()

    def release_drive(self, tab: str, hold_id: str | None = None) -> None:
        with self.lock:
            if tab == self.owner and self.hold and hold_id in (None, self.hold["id"]):
                self._end_hold("")

    def _end_hold(self, why: str) -> None:
        if not self.hold:
            return
        self._dead_holds.append(self.hold["id"])
        self.hold = None
        self._send("S")
        self._stop_again_at = time.monotonic() + 0.06   # once more: a Wi-Fi packet can get lost
        if why:
            self.events.add(f"Rover stopped: {why}", "warn")

    def move(self, tab: str, kind: str, value: float) -> str:
        """Measured moves: distance (cm), turn (degrees, + = left), slide (cm, + = left)."""
        with self.lock:
            why = self._why_not(tab)
            if why:
                return why
            limit = {"distance": 150, "turn": 180, "slide": 50}.get(kind)
            if limit is None or not math.isfinite(value) or not 1 <= abs(value) <= limit:
                return f"Choose a value from 1 to {limit}." if limit else "Unknown move."
            self._end_hold("")
            self._stop_again_at = 0.0
            text = {"distance": f"D {value:.0f}", "turn": f"T {value:.0f}",
                    "slide": f"C {90 if value > 0 else -90} {abs(value):.0f}"}[kind]
            failed = self.t.move_failed
            self._ask(text, lambda t: t.turning or t.driving or (t.move_failed and not failed), "turn" if kind == "turn" else "move")
            way = {"distance": ("forwards", "backwards"), "turn": ("left", "right"), "slide": ("to the left", "to the right")}
            unit = "°" if kind == "turn" else " cm"
            self.events.add(f"{'Turn' if kind == 'turn' else 'Move'} {abs(value):.0f}{unit} {way[kind][value < 0]}")
            return ""

    def halt(self, tab: str) -> str:
        """Ordinary stop (not latched)."""
        with self.lock:
            self._end_hold("")
            self._ask("S", lambda t: not (t.turning or t.driving or t.out_left or t.out_right or t.mode in ("EXPLORE", "HOME")))
            return ""

    def emergency_stop(self) -> None:
        """Any page may do this, in control or not."""
        with self.lock:
            again = self.stop_latched
            self.stop_latched, self.release_until = True, 0.0
            self._asked = None
            if self.hold:
                self._dead_holds.append(self.hold["id"])
                self.hold = None
            self._stop_again_at = 0.0
            sent = self._raw("E")
            self._t_resend = time.monotonic()
            self._cancel_recording("STOP was pressed")
            if not again:
                self.events.add("STOP pressed. Driving is blocked until Release" if sent else
                                "STOP pressed, but there is no contact with the rover", "danger")

    def release_stop(self, tab: str) -> str:
        with self.lock:
            if tab != self.owner:
                return "Another browser tab has control. Press Take control first."
            if self.contact != "OK":
                return "No contact with the rover. Release works again once it is back."
            if not self.stop_latched:
                return ""
            self.stop_latched, self.release_until = False, time.monotonic() + 1.5
            self._raw("R")
            self._t_resend = time.monotonic()
            self.events.add("Stop released. Driving is possible again", "ok")
            return ""

    def arm(self, tab: str, on: bool) -> str:
        with self.lock:
            if not on:                               # disarming is always allowed
                self.disarm_wanted = True
                self._asked = None
                self._raw("Y0")
                self._t_resend = time.monotonic()
                self.events.add("Autonomy disarmed")
                return ""
            why = self._why_not(tab)
            if why:
                return why
            self.disarm_wanted = False
            self._ask("Y1", lambda t: t.armed, "arming")
            self.events.add("Autonomy armed. The rover starts by itself 15 s after the last command", "warn")
            return ""

    def explore(self, tab: str) -> str:
        with self.lock:
            why = self._why_not(tab)
            if not why and self.t.state == "FAULT":
                why = "The front sensor is not working, so the rover will not explore."
            if why:
                return why
            self._end_hold("")
            self._stop_again_at = 0.0
            self._ask("X", lambda t: t.mode == "EXPLORE", "exploring")
            return ""

    def go_home(self, tab: str) -> str:
        with self.lock:
            why = self._why_not(tab)
            if why:
                return why
            self._end_hold("")
            self._stop_again_at = 0.0
            self._ask("G", lambda t: t.mode in ("HOME", "PARKED"), "driving home")
            return ""

    def set_home(self, tab: str) -> str:
        with self.lock:
            why = self._why_not(tab, moving=False) or ("Not while a recording runs." if self.recording else "")
            if why:
                return why
            if self.t.out_left or self.t.out_right:
                return "Stop the rover first, then set home."
            self._ask("Z", lambda t: abs(t.x) < 0.03 and abs(t.y) < 0.03 and abs(t.heading_deg) < 3, "setting home")
            self._new_epoch()
            self.events.add("Home set here. Position and path start again from zero", "ok")
            return ""

    # ================================================================ recording
    def begin_recording(self, tab: str) -> tuple[SharedLink | None, str]:
        with self.lock:
            why = self._why_not(tab)
            if not why and self.t.mode in ("EXPLORE", "HOME"):
                why = "The rover is driving by itself. Stop it first, then record."
            if why:
                return None, why
            self._end_hold("")
            self._stop_again_at = 0.0
            self.recording = SharedLink(self, "recorder")
            return self.recording, ""

    def end_recording(self) -> None:
        with self.lock:
            if self.recording:
                self.detach(self.recording)
                self.recording = None

    def _cancel_recording(self, why: str) -> None:
        if self.recording and not self.recording.cancelled:
            self.recording.cancelled = why

    def cancel_recording(self, why: str = "cancelled from the page") -> None:
        with self.lock:
            self._cancel_recording(why)
            self._asked = None
            self._send("S")

    # ================================================================ the loop
    def _loop(self) -> None:
        while self._running:
            try:
                self.step()
            except Exception as exc:                 # must never die: it is the one that stops the rover
                self.events.add(f"Rover link problem: {exc}", "warn", key="hub", every_s=5)
            time.sleep(0.003 if self.recording else 0.01)

    def step(self) -> None:
        now = time.monotonic()
        with self.lock:
            self._open_link(now)
            self._receive(now)
            self._watch_contact(now)
            self._watch_page(now)
            if self.hold and now - self.hold["t"] > self.hold_timeout_s:
                self._end_hold("the page stopped sending")
            self._repeat_until_confirmed(now)
            self._repeat_asked(now)
            if self._stop_again_at and now >= self._stop_again_at:
                self._stop_again_at = 0.0
                self._send("S")
            if now - self._t_send >= self.period:
                self._t_send = now
                if self.hold:
                    self._send_hold()
                elif self.t and self.t.mode == "EXPLORE" and self.contact == "OK" and self.owner and not self.stop_latched:
                    self.explorer.step(self.t, time.time())
                else:
                    self._send("H")

    def _open_link(self, now: float) -> None:
        if self.link is not None or now < self._retry_at:
            return
        self._retry_at = now + 1.5
        try:
            self.link = self.make_link()
            self.link_error = ""
        except Exception as exc:
            self.link_error = _plain_link_error(exc, self.cfg)

    def _receive(self, now: float) -> None:
        if self.link is None:
            return
        try:
            packets, lines = self.link.read()
        except Exception as exc:
            self._link_failed(exc)
            return
        for t in packets:
            self._on_telemetry(t, now)
        if packets or lines:
            for s in self._shared:
                s.deliver(packets, lines)

    def _watch_contact(self, now: float) -> None:
        fresh = self.t is not None and now - self.t_rx < self.link_lost_s
        if fresh and self.contact != "OK":
            if self.contact == "LOST":
                self.events.add(f"Contact with the rover is back after {now - (self.lost_since or now):.0f} s", "ok")
            else:
                self.events.add("Rover connected", "ok")
            self.contact, self.lost_since = "OK", None
        elif not fresh and self.contact == "OK":
            self.contact, self.lost_since = "LOST", now
            self._asked = None                       # never start an old move when the rover comes back
            self.events.add("Contact with the rover LOST", "danger")
            self._end_hold("contact lost")
        if self.contact == "LOST" and self.recording and now - self.lost_since > 2.0:
            self._cancel_recording("contact with the rover was lost")

    def _watch_page(self, now: float) -> None:
        if self.owner and now - self.owner_seen > self.page_lost_s:
            self.owner = None
            self._end_hold("the page stopped answering")
            self.events.add("The page in control closed or froze", "warn")
        if self.owner is None:                       # rule 3: nobody can press STOP
            self._asked = None
            busy = self.t and (self.t.mode in ("EXPLORE", "HOME") or self.t.driving or self.t.turning)
            if self.recording:
                self._cancel_recording("the page was closed")
            if self.t and (self.t.armed or busy) and not self.stop_latched:
                self.disarm_wanted = True
                if now - self._t_resend > 0.2:
                    self._raw("S")
                    self.events.add("No page is open, so the rover was stopped and disarmed", "warn", "nopage", 10)

    def _repeat_until_confirmed(self, now: float) -> None:
        """Wi-Fi messages can get lost, so the important ones are repeated until the status shows them."""
        if now - self._t_resend < 0.15 or self.t is None:
            return
        if self.stop_latched:
            if not self.t.estop or self.contact != "OK":
                self._raw("E")
                self._t_resend = now
        elif self.t.estop:
            if now < self.release_until:
                self._raw("R")
            elif self.contact == "OK":               # stopped by something else: show it, keep it
                self.stop_latched = True
                self.events.add("The rover reports an emergency stop", "danger")
            self._t_resend = now
        if self.disarm_wanted:
            if self.t.armed or self.contact != "OK" or not self._disarmed_once:
                self._disarmed_once = self.contact == "OK"
                self._raw("Y0")
                self._t_resend = now
            elif now - self.t_rx < 0.3:
                self.disarm_wanted = False

    _disarmed_once = False

    # ================================================================ telemetry -> position, floor seen, events
    def _new_epoch(self) -> None:
        self.epoch += 1
        self.path = [(0.0, 0.0)]
        self.seen, self.seen_log = {}, []

    def _on_telemetry(self, t: Telemetry, now: float) -> None:
        old, self.t, self.t_rx = self.t, t, now
        self._rx_times.append(now)
        if old and t.ms < old.ms - 500:
            self._new_epoch()
            self._asked = None
            self.disarm_wanted, self._disarmed_once = True, False
            self.events.add("The rover restarted. Position and path start again from zero", "danger")
        lx, ly = self.path[-1]
        if math.hypot(t.x - lx, t.y - ly) >= 0.02:
            self.path.append((t.x, t.y))
        self._look(t)
        if t.mode == "EXPLORE" and self._last_mode != "EXPLORE":
            self.explorer.reset(time.time())
        self._last_mode = t.mode
        for text, level, key, gap in describe_change(old, t):
            self.events.add(text, level, key, gap)

    def _look(self, t: Telemetry) -> None:
        """Mark the floor squares the front sensor just looked across (its beam is about 15 degrees wide)."""
        if t.distance_cm < 0 or t.state == "FAULT" or len(self.seen_log) > 40000:
            return
        reach = min(t.distance_cm / 100.0, SEEN_MAX_M)
        for a in range(-7, 8, 2):
            h = math.radians(t.heading_deg + a)
            r = 0.0
            while r < reach:
                self._mark(t.x + (0.12 + r) * math.cos(h), t.y + (0.12 + r) * math.sin(h), 1)
                r += SEEN_CELL_M / 2
        if t.distance_cm / 100.0 <= SEEN_MAX_M:
            h = math.radians(t.heading_deg)
            self._mark(t.x + (0.12 + reach) * math.cos(h), t.y + (0.12 + reach) * math.sin(h), 2)

    def _mark(self, x: float, y: float, kind: int) -> None:
        cell = (math.floor(x / SEEN_CELL_M), math.floor(y / SEEN_CELL_M))
        if self.seen.get(cell, 0) < kind:
            self.seen[cell] = kind
            self.seen_log.append((*cell, kind))

    # ================================================================ what the page shows
    def snapshot(self, tab: str | None = None) -> dict:
        with self.lock:
            now = time.monotonic()
            t, ok = self.t, self.contact == "OK"
            rx = [x for x in self._rx_times if x > now - 3]
            out = {
                "contact": self.contact, "link_error": self.link_error,
                "silent_s": round(now - self.t_rx, 1) if t else None,
                "rate_hz": round(len(rx) / 3, 1) if ok else 0,
                "transport": "simulator" if self.simulated else self.cfg.get("rover", {}).get("transport"),
                "control": "mine" if tab and tab == self.owner else ("other" if self.owner else "none"),
                "stop": {"on": self.stop_latched, "confirmed": bool(t and t.estop and ok)},
                "recording": bool(self.recording), "epoch": self.epoch,
                "holding": self.hold["dir"] if self.hold else None, "rover": None,
                "last_position": [t.x, t.y, t.heading_deg] if t else None}
            if t and ok:                             # old numbers are never shown as if they were live
                out["rover"] = {
                    "distance_cm": t.distance_cm, "state": t.state, "mode": t.mode, "x": t.x, "y": t.y,
                    "heading": t.heading_deg, "home_m": t.home_dist, "armed": t.armed, "auto_in_s": t.auto_in_s,
                    "moving": bool(t.out_left or t.out_right), "driving": t.driving, "turning": t.turning,
                    "stuck": t.stuck, "need_help": t.need_help, "move_failed": t.move_failed,
                    "tilt_ok": t.gyro_ok, "roll": t.roll_deg, "pitch": t.pitch_deg, "tilt_alarm": t.tilt_alarm,
                    "rssi": t.rssi or None, "battery_v": t.battery_v if t.battery_v >= 0 else None,
                    "battery_low": t.battery_low, "home_step": t.home_step if t.mode == "HOME" else "",
                    "explorer": self.explorer.status if t.mode == "EXPLORE" else ""}
            return out


# ==================================================================== words
def _plain_link_error(exc: Exception, cfg: dict) -> str:
    text = str(exc)
    if "could not open port" in text or "FileNotFoundError" in text:
        port = cfg.get("rover", {}).get("serial_port", "the USB port")
        if "Access is denied" in text or "PermissionError" in text:
            return f"{port} is used by another program. Close the Arduino Serial Monitor or the other rover tool."
        return f"{port} not found. Plug in the USB cable, or check rover.serial_port in config.yaml."
    if "ClearCommError" in text or "device" in text.lower():
        return "The USB cable was unplugged."
    if isinstance(exc, OSError):
        return "The laptop has no network path to the rover. Is it on the same Wi-Fi?"
    return f"The rover link failed ({type(exc).__name__})."


def describe_change(a: Telemetry | None, b: Telemetry) -> list[tuple[str, str, str, float]]:
    """(text, level, key, minimum seconds between repeats) for everything that changed between two messages.
    Also used to rebuild the events of a saved run."""
    out = []
    if a is None:
        return out
    cm = f"{b.distance_cm:.0f} cm"
    if a.state != b.state:
        if b.state == "STOP":
            moving = a.out_left > 0 or a.out_right > 0
            out.append((f"Obstacle at {cm}, " + ("rover stopped" if moving else "forward is blocked"), "danger", "stop", 1.5))
        elif b.state == "SLOW" and a.state == "CLEAR":
            out.append((f"Something {cm} ahead, slowing down", "warn", "slow", 4))
        elif b.state == "FAULT":
            out.append(("The front sensor stopped answering. Forward is blocked", "danger", "fault", 1.5))
        elif a.state == "FAULT":
            out.append(("The front sensor works again", "ok", "faultok", 1.5))
        elif a.state == "STOP":
            out.append(("The way ahead is free again", "ok", "clear", 1.5))
    if a.mode != b.mode:
        out.append({"MANUAL": ("You have the controls", "info", "mode", 0),
                    "EXPLORE": ("The rover is exploring by itself", "warn", "mode", 0),
                    "HOME": ("The rover is driving itself home", "warn", "mode", 0),
                    "PARKED": ("Parked. The rover needs help to get home" if b.need_help else "Parked at home",
                               "danger" if b.need_help else "ok", "mode", 0)}.get(b.mode, (f"Mode {b.mode}", "info", "mode", 0)))
    if b.stuck and not a.stuck:
        out.append(("The wheels are pushed but do not turn: stuck", "danger", "stuck", 3))
    if b.tilt_alarm != a.tilt_alarm:
        out.append((f"Too steep: tilted {max(abs(b.roll_deg), abs(b.pitch_deg)):.0f}°" if b.tilt_alarm
                    else "The rover is level again", "danger" if b.tilt_alarm else "ok", "tilt", 1))
    if b.move_failed and not a.move_failed:
        out.append(("The last move was not finished: blocked, stuck or too slow", "warn", "failed", 1))
    if (a.driving and not b.driving or a.turning and not b.turning) and not b.move_failed and b.mode == "MANUAL" and not b.estop:
        out.append((f"Move finished at x {b.x:.2f} m, y {b.y:.2f} m, heading {b.heading_deg:.0f}°", "info", "done", 0))
    return out
