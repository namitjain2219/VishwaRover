"""Spin-scan explorer: the laptop "brain" that drives when the ESP32 is in EXPLORE mode.

Idea (works with ONE forward ultrasonic sensor, before the cameras arrive):
  1. FORWARD  drive slowly; remember which 0.5 m grid cells we have visited
  2. on STOP / stuck  -> BACKUP a little
  3. SCAN     turn in 30 degree steps, read the distance at each step (like a lighthouse)
  4. choose the direction that is free AND leads to cells we have not visited,
     and stays inside the explore radius
  5. FACE that direction, go back to 1
  6. nothing new left to see (or time is up) -> tell the ESP32 "PG" = go home

The ESP32 still has the final say: safety stop, speed limit, geofence, watchdog.
Later (cameras) the slow spin-scan is replaced by the stereo depth view.

Run it:  python -m sensors.auto_explore      (= keyboard station that starts exploring at once)
Normally it runs inside  python -m sensors.drive_keyboard  after 15 s with no key pressed.
"""
from __future__ import annotations

import math
import random

from sensors.rover_link import RoverLink, Telemetry


def wrap180(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


class Explorer:
    def __init__(self, link: RoverLink, auto_cfg: dict):
        self.link = link
        self.speed = int(auto_cfg.get("explore_speed", 120))
        self.step_deg = float(auto_cfg.get("scan_step_deg", 30))
        self.radius = float(auto_cfg.get("explore_radius_m", 10.0))   # keep = GEOFENCE_M in config.h
        self.cell = float(auto_cfg.get("cell_m", 0.5))
        self.max_s = float(auto_cfg.get("explore_minutes", 5)) * 60
        self.straight_max_s = float(auto_cfg.get("straight_max_s", 8))
        self.backup_s = 0.8
        self.visited: set[tuple[int, int]] = set()
        self.reset(0.0)

    # ---------- bookkeeping ----------
    def reset(self, now: float) -> None:
        """Call when the ESP32 (re)enters EXPLORE. The visited map is kept between runs."""
        self.start = now
        self.state = "FORWARD"
        self.state_t = now
        self.scan: list[tuple[float, float]] = []      # (heading_deg, distance_cm)
        self.scan_left = 0
        self.turn_sent = None
        self.turn_seen = False
        self.settle_until = 0.0
        self.no_new_scans = 0
        self.done_sent = False
        self.status = "starting"

    def _cell(self, x: float, y: float) -> tuple[int, int]:
        return (math.floor(x / self.cell), math.floor(y / self.cell))

    def _go(self, state: str, now: float) -> None:
        self.state, self.state_t = state, now

    def _send_turn(self, deg: float, now: float) -> None:
        self.link.planner_turn(deg)
        self.turn_sent, self.turn_seen = now, False
        self.turn_deg, self.turn_from, self.turn_tries = deg, None, 1

    def _turn_done(self, t: Telemetry, now: float) -> bool:
        if t.turning:
            self.turn_seen = True
            return now - self.turn_sent > 9.5          # safety timeout (the rover itself gives up after 9 s)
        if self.turn_from is None:
            self.turn_from = t.heading_deg
        moved = abs((t.heading_deg - self.turn_from + 180) % 360 - 180)
        if self.turn_seen or moved > 3:
            return True
        if now - self.turn_sent > 0.6:
            if self.turn_tries >= 4:
                return True                            # give up on this turn, look from where we stand
            self.turn_tries += 1                       # the command got lost on the Wi-Fi: send it again
            self.turn_sent = now
            self.link.planner_turn(self.turn_deg)
        return False

    # ---------- choosing a direction ----------
    def score(self, x: float, y: float, heading: float, dist_cm: float) -> tuple[float, float]:
        """Returns (score, fraction of new cells) for driving in this direction."""
        free_m = (min(dist_cm, 300) / 100.0) if dist_cm >= 0 else 0.0
        if free_m < 0.35:
            return -1e9, 0.0                            # blocked
        look = min(free_m, 2.0)
        n = new = 0
        outside = False
        s = self.cell
        while s <= look + 1e-6:
            px = x + s * math.cos(math.radians(heading))
            py = y + s * math.sin(math.radians(heading))
            if math.hypot(px, py) > self.radius - 0.5:
                outside = True
                break
            n += 1
            if self._cell(px, py) not in self.visited:
                new += 1
            s += self.cell
        frac_new = new / n if n else 0.0
        sc = 0.4 * (look / 2.0) + 0.6 * frac_new - (0.6 if outside else 0.0) + random.uniform(0, 0.05)
        return sc, frac_new

    # ---------- main step: call ~10x per second ----------
    def step(self, t: Telemetry, now: float) -> None:
        self.visited.add(self._cell(t.x, t.y))

        if self.done_sent:
            self.link.heartbeat()
            return
        if now - self.start > self.max_s:
            self._finish("time limit reached")
            return

        if self.state == "FORWARD":
            outward = (t.x * math.cos(math.radians(t.heading_deg)) +
                       t.y * math.sin(math.radians(t.heading_deg))) > 0
            if t.state in ("STOP", "FAULT") or t.stuck:
                self.status = f"blocked at {t.distance_cm:.0f} cm -> backing up"
                self._go("BACKUP", now)
            elif t.home_dist > self.radius - 1.0 and outward:
                self.status = "near the edge of the explore circle -> scanning"
                self._start_scan(now)
            elif now - self.state_t > self.straight_max_s:
                self.status = "driven straight a while -> scanning for new areas"
                self._start_scan(now)
            else:
                self.status = "driving forward"
                self.link.planner_drive(self.speed, self.speed)

        elif self.state == "BACKUP":
            if now - self.state_t < self.backup_s:
                self.link.planner_drive(-self.speed, -self.speed)
            else:
                self._start_scan(now)

        elif self.state == "SCAN":
            if self.turn_sent is not None and not self._turn_done(t, now):
                self.link.heartbeat()
                return
            if self.turn_sent is not None:              # a turn just finished: let the sensor settle
                self.turn_sent = None
                self.settle_until = now + 0.7   # firmware needs ~0.5 s to believe a jump away (FAR_JUMP_PINGS)
            if now < self.settle_until:
                self.link.heartbeat()
                return
            self.scan.append((t.heading_deg, t.distance_cm))
            if self.scan_left > 0:
                self.scan_left -= 1
                self.status = f"scanning {len(self.scan)}/{int(360 / self.step_deg)}"
                self._send_turn(self.step_deg, now)
            else:
                self._choose(t, now)

        elif self.state == "FACE":
            if self._turn_done(t, now):
                self._go("FORWARD", now)
            else:
                self.link.heartbeat()

    def _start_scan(self, now: float) -> None:
        self.scan = []
        self.scan_left = int(360 / self.step_deg) - 1
        self.turn_sent = None
        self.settle_until = now + 0.7   # firmware needs ~0.5 s to believe a jump away (FAR_JUMP_PINGS)
        self.link.planner_drive(0, 0)
        self._go("SCAN", now)

    def _choose(self, t: Telemetry, now: float) -> None:
        # The sensor only sees a narrow beam. Use the SMALLEST reading of each direction and
        # its two neighbours (+-30 deg), so we pick gaps that are wide enough for the body.
        n = len(self.scan)
        options = []
        for i, (hd, d) in enumerate(self.scan):
            near = [self.scan[(i - 1) % n][1], d, self.scan[(i + 1) % n][1]]
            clearance = min(x for x in near if x >= 0) if any(x >= 0 for x in near) else -1
            options.append((hd, clearance))
        best = max(options, key=lambda hd: self.score(t.x, t.y, hd[0], hd[1])[0])
        best_score, best_new = self.score(t.x, t.y, best[0], best[1])
        if best_score < -1e8:
            self.status = "boxed in on all sides"
            self._finish("no free direction")
            return
        self.no_new_scans = self.no_new_scans + 1 if best_new == 0 else 0
        if self.no_new_scans >= 3:
            self._finish("nothing new nearby - area explored")
            return
        turn = wrap180(best[0] - t.heading_deg)
        self.status = f"best way: {best[0]:.0f} deg, {best[1]:.0f} cm free -> turning {turn:+.0f}"
        self._send_turn(turn, now)
        self._go("FACE", now)

    def _finish(self, why: str) -> None:
        self.status = f"done ({why}) -> going home"
        self.link.planner_done()
        self.done_sent = True


if __name__ == "__main__":
    from sensors.drive_keyboard import main
    main(start_explore=True)
