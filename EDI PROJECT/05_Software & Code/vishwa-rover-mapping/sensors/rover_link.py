"""Talks to the ESP32 (habit #3: the link is in ONE place).

Same commands work over the USB cable (serial) or Wi-Fi (udp) - pick in config.yaml.
On a Raspberry Pi later, just set transport: serial and serial_port: /dev/ttyUSB0.
Only ONE program can use the link at a time (a COM port can't be shared).
"""
from __future__ import annotations

import socket
import time
from dataclasses import dataclass


@dataclass
class Telemetry:
    ms: int                   # ESP32 uptime in milliseconds
    distance_cm: float        # filtered ultrasonic distance (-1 = no reading yet)
    state: str                # safety: CLEAR / SLOW / STOP / FAULT
    out_left: int             # left side: PWM of the stronger left wheel (-255..255); 0 + 0 = not moving
    out_right: int
    estop: bool
    mode: str = "MANUAL"      # MANUAL / EXPLORE / HOME / PARKED
    x: float = 0.0            # metres from home
    y: float = 0.0
    heading_deg: float = 0.0  # + = turned left since home
    home_dist: float = 0.0
    armed: bool = False       # autonomy allowed
    auto_in_s: float = -1     # seconds until autonomy starts (-1 = not counting)
    turning: bool = False     # a turn-by-X command is running
    stuck: bool = False       # wheels pushed but not turning
    crumbs: int = 0           # breadcrumbs on the trail home
    gyro_ok: bool = False     # now: ADXL345 tilt sensor found (this rover has no gyro)
    need_help: bool = False   # parked because it could not get home
    home_step: str = ""       # return-home sub-step (FOLLOW / WAIT / BACK / DTURN / DFWD)
    rssi: int = 0             # Wi-Fi signal in dBm (0 = no Wi-Fi). -50 great, -70 ok, -80 weak
    battery_v: float = -1     # -1 = battery monitor not fitted
    battery_low: bool = False
    driving: bool = False     # a "drive exactly X cm" move is running
    move_failed: bool = False # last turn / measured move failed (blocked, stuck, timed out)
    # 4-wheel steering chassis (firmware with 33 fields)
    roll_deg: float = 0.0     # + = left side up   (log these with every photo to level the map)
    pitch_deg: float = 0.0    # + = nose up
    tilt_alarm: bool = False  # steeper than TILT_STOP_DEG: autonomy parked, human speed limited
    steer_deg: tuple = (0.0, 0.0, 0.0, 0.0)   # FL, FR, RL, RR steering angles (+ = wheel turned left)
    steer_busy: bool = False  # wheels still turning to a new angle (motors wait)

    @staticmethod
    def parse(line: str) -> "Telemetry | None":
        p = line.strip().split(",")
        if len(p) < 7 or p[0] != "T":
            return None
        try:
            t = Telemetry(int(p[1]), float(p[2]), p[3], int(p[4]), int(p[5]), p[6] == "1")
            if len(p) >= 20:   # newer firmware with position + autonomy fields
                t.mode = p[7]
                t.x, t.y, t.heading_deg, t.home_dist = map(float, p[8:12])
                t.armed = p[12] == "1"
                t.auto_in_s = float(p[13])
                t.turning, t.stuck = p[14] == "1", p[15] == "1"
                t.crumbs = int(p[16])
                t.gyro_ok, t.need_help = p[17] == "1", p[18] == "1"
                t.home_step = p[19]
            if len(p) >= 25:   # + Wi-Fi, battery, measured moves
                t.rssi = int(p[20])
                t.battery_v = float(p[21])
                t.battery_low, t.driving, t.move_failed = p[22] == "1", p[23] == "1", p[24] == "1"
            if len(p) >= 33:   # + 4-wheel steering: tilt + steering angles
                t.roll_deg, t.pitch_deg = float(p[25]), float(p[26])
                t.tilt_alarm = p[27] == "1"
                t.steer_deg = tuple(float(v) for v in p[28:32])
                t.steer_busy = p[32] == "1"
            return t
        except ValueError:
            return None


class RoverLink:
    def __init__(self, rover_cfg: dict):
        self.transport = rover_cfg["transport"]
        self._buf = ""
        if self.transport == "serial":
            import serial  # pyserial
            self._ser = serial.Serial(rover_cfg["serial_port"], rover_cfg["baud"], timeout=0)
        elif self.transport == "udp":
            self._addr = (rover_cfg["udp_host"], int(rover_cfg["udp_port"]))
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.bind(("", 0))     # Windows refuses to listen on a socket that has neither sent nor been bound
            self._sock.setblocking(False)
        else:
            raise ValueError(f"Unknown transport: {self.transport!r} (use serial or udp)")

    # ---------- sending ----------
    def send(self, text: str) -> None:
        data = (text + "\n").encode()
        if self.transport == "serial":
            self._ser.write(data)
        else:
            self._sock.sendto(data, self._addr)

    # human commands (any of drive / stop / turn takes control back from autonomy)
    def drive(self, left: int, right: int) -> None:
        """Wheel speeds -255..255. Repeat >= 3x/sec or the ESP32 watchdog stops the motors."""
        self.send(f"M {int(left)} {int(right)}")

    def stop(self) -> None:          self.send("S")
    def turn(self, deg: float) -> None: self.send(f"T {deg:.0f}")
    def go_home(self) -> None:       self.send("G")
    def explore(self) -> None:       self.send("X")
    def arm(self, on: bool) -> None: self.send("Y1" if on else "Y0")
    def set_home(self) -> None:      self.send("Z")
    def emergency_stop(self) -> None: self.send("E")
    def release(self) -> None:       self.send("R")

    def drive_distance(self, cm: float) -> None:
        """Drive straight exactly `cm` (negative = backwards). Gyro keeps it straight."""
        self.send(f"D {cm:.0f}")

    # ---------- 4-wheel steering (human only: the ultrasonic sensor looks forward only) ----------
    def drive_vector(self, forward: int, side: int, turn: int = 0) -> None:
        """Drive any direction: forward, side (+ = left) and turn (+ = right), -255..255 each.
        Repeat >= 3x/sec like drive(). drive_vector(0, 100) = crab left."""
        self.send(f"V {int(forward)} {int(side)} {int(turn)}")

    def crab(self, deg: float, cm: float) -> None:
        """Move exactly `cm` towards `deg` (0 = forwards, 90 = left, -90 = right) without turning."""
        self.send(f"C {deg:.0f} {cm:.0f}")

    def arc(self, radius_cm: float, deg: float) -> None:
        """Drive forwards on a circle of `radius_cm`, turning `deg` (+ = left)."""
        self.send(f"A {radius_cm:.0f} {deg:.0f}")

    def orbit(self, radius_cm: float, deg: float) -> None:
        """Circle a point `radius_cm` straight ahead, cameras kept facing it (+ deg = rover slides right)."""
        self.send(f"O {radius_cm:.0f} {deg:.0f}")

    def steer_test(self, deg: float | None) -> None:
        """Hold all 4 wheels at `deg` to check servo trims; None = back to normal driving."""
        self.send("K" if deg is None else f"K {deg:.0f}")

    def sync_blink(self, times: int = 5) -> None:
        """Blink the sync LED; the ESP32 sends 'B,<esp_ms>' each time it turns ON (see read())."""
        self.send(f"L {int(times)}")

    def sync_clock(self, tries: int = 10, timeout_s: float = 0.5) -> tuple[float, float] | None:
        """Ping-pong with the ESP32 to line up clocks.
        Returns (offset_s, round_trip_s): laptop_time = esp_ms / 1000 - offset_s.
        Uses the fastest reply (least delay = most accurate). Blocks for up to tries x timeout_s."""
        best = None
        for i in range(tries):
            t0 = time.time()
            self.send(f"Q {i}")
            while time.time() - t0 < timeout_s:
                _, other = self.read()
                hit = next((o for o in other if o.startswith(f"q,{i},")), None)
                if hit:
                    t1 = time.time()
                    esp_s = int(hit.split(",")[2]) / 1000.0
                    rtt = t1 - t0
                    offset = esp_s - (t0 + t1) / 2
                    if best is None or rtt < best[1]:
                        best = (offset, rtt)
                    break
                time.sleep(0.002)
        return best

    # laptop alive but human idle
    def heartbeat(self) -> None:     self.send("H")

    # explorer commands (ESP32 ignores these unless it is in EXPLORE mode)
    def planner_drive(self, left: int, right: int) -> None: self.send(f"P {int(left)} {int(right)}")
    def planner_turn(self, deg: float) -> None: self.send(f"PT {deg:.0f}")
    def planner_done(self) -> None:  self.send("PG")
    def planner_distance(self, cm: float) -> None: self.send(f"PD {cm:.0f}")

    # ---------- receiving ----------
    def read(self) -> tuple[list[Telemetry], list[str]]:
        """Non-blocking. Returns (telemetry packets, other text lines like '# WiFi connected')."""
        lines: list[str] = []
        if self.transport == "serial":
            waiting = self._ser.in_waiting
            if waiting:
                self._buf += self._ser.read(waiting).decode(errors="ignore")
                *lines, self._buf = self._buf.split("\n")
        else:
            while True:
                try:
                    data, _ = self._sock.recvfrom(512)
                except (BlockingIOError, ConnectionResetError):
                    break
                lines.append(data.decode(errors="ignore"))

        packets, other = [], []
        for line in lines:
            t = Telemetry.parse(line)
            if t:
                packets.append(t)
            elif line.strip():
                other.append(line.strip())
        return packets, other

    def close(self, disarm: bool = True) -> None:
        """Clean exit: disarm first, so a normal quit never makes the rover drive off by itself."""
        try:
            if disarm:
                self.arm(False)
            self.stop()
        finally:
            (self._ser if self.transport == "serial" else self._sock).close()
