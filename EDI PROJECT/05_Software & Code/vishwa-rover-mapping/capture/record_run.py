"""Phase 4.5 - stop-and-shoot recorder: the rover moves, STOPS, and only then takes a stereo pair.

Why stop? Our two Wi-Fi cameras are not in sync (tens to hundreds of ms apart). If the rover
moves, left and right see slightly different moments -> wrong depth. Standing still removes
that problem completely. NASA's Mars rovers mapped the same way: drive a bit, stop, take a
stereo pair (Maimone, Cheng & Matthies, J. Field Robotics 2007).

Run:
    python -m capture.record_run --place lab --steps 20
    python -m capture.record_run --place lab --steps 20 --simulate      # no hardware
    python -m capture.record_run --place desk --no-rover --interval 3   # cameras only, move the rig by hand

EACH STEP
  1. move:   "D 30" (straight 30 cm, gyro holds the heading) or, every 4th step, "T 30" (turn)
  2. wait until the ESP32 reports: not driving, not turning, both motors at 0 -> t_stop
  3. wait settle_s (0.3 s) so shaking dies down
  4. take the best pair CAPTURED after t_stop + settle (camera delays corrected, see camera.py):
       - telemetry says stopped              (check 1)
       - the images themselves are still     (check 2: tiny change between frames)
       - sharpest of 3 frames per camera     (check 3: variance of Laplacian)
  5. check the rover did not creep while we were taking it (pose same within 1 cm / 0.5 deg)
  6. save left_####.png, right_####.png, one row in poses.csv
  If a move is BLOCKED (safety stop), the next step turns instead; 3 failures in a row -> stop.

OUTPUT   <recordings_dir>/run_<date>_<time>_<place>/
  left_0000.png ...   right_0000.png ...   (lossless PNG, full quality stream)
  poses.csv           one row per pair: rover pose + timings + quality checks
  telemetry.csv       every ESP32 status message during the run
  meta.json           settings, camera info, clock sync, timing used (NO passwords)
  summary.json        what happened: pairs saved, failures, average gap/sharpness
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import subprocess
import time
from pathlib import Path

import cv2

from common.config import ROOT, load_config, public_config, recordings_dir

POSE_FIELDS = ["idx", "step", "command", "move_ok", "t_stop", "t_left", "t_right", "gap_ms",
               "x_m", "y_m", "heading_deg", "ultrasonic_cm", "safety", "sharp_left", "sharp_right",
               "change_left", "change_right", "still", "pose_stable", "left_file", "right_file"]
TEL_FIELDS = ["t_rx", "esp_ms", "t_esp", "mode", "state", "distance_cm", "x_m", "y_m", "heading_deg",
              "out_left", "out_right", "driving", "turning", "move_failed", "battery_v", "rssi"]


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def make_run_dir(base: Path, place: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", place).strip("-") or "run"
    run = base / f"run_{dt.datetime.now():%Y%m%d_%H%M%S}_{safe}"
    run.mkdir(parents=True, exist_ok=False)
    return run


class RunRecorder:
    def __init__(self, cfg: dict, stereo, link, out_dir: Path, place: str = "", log=print):
        self.cfg = cfg
        self.cap = cfg.get("capture", {})
        self.stereo = stereo
        self.link = link                     # RoverLink / FakeRover, or None = cameras only
        self.out = Path(out_dir)
        self.place = place
        self.log = log
        self.latest = None                   # newest Telemetry
        self.offset = None                   # ESP32 clock -> laptop clock
        self._last_hb = 0.0
        self.idx = 0
        self.summary = {"pairs": 0, "failed_moves": 0, "not_still": 0, "pose_moved": 0,
                        "no_pair": 0, "aborted": ""}
        self._pose_f = open(self.out / "poses.csv", "w", newline="", encoding="utf-8")
        self._pose_w = csv.DictWriter(self._pose_f, POSE_FIELDS)
        self._pose_w.writeheader()
        self._tel_f = open(self.out / "telemetry.csv", "w", newline="", encoding="utf-8")
        self._tel_w = csv.DictWriter(self._tel_f, TEL_FIELDS)
        self._tel_w.writeheader()
        self._gaps, self._sharp = [], []

    # ------------------------------------------------------------- link helpers
    def esp_to_laptop(self, esp_ms: int) -> float:
        return esp_ms / 1000.0 - self.offset if self.offset is not None else time.time()

    def pump(self) -> None:
        """Read everything the ESP32 sent, log it, keep the newest. Call often."""
        if self.link is None:
            return
        now = time.time()
        if now - self._last_hb > 0.25:       # heartbeat: keeps the ESP32 link "alive"
            self.link.heartbeat()
            self._last_hb = now
        packets, _ = self.link.read()
        for t in packets:
            self.latest = t
            self._tel_w.writerow({
                "t_rx": f"{now:.3f}", "esp_ms": t.ms, "t_esp": f"{self.esp_to_laptop(t.ms):.3f}",
                "mode": t.mode, "state": t.state, "distance_cm": t.distance_cm, "x_m": t.x, "y_m": t.y,
                "heading_deg": t.heading_deg, "out_left": t.out_left, "out_right": t.out_right,
                "driving": int(t.driving), "turning": int(t.turning), "move_failed": int(t.move_failed),
                "battery_v": t.battery_v, "rssi": t.rssi})

    def wait(self, condition, timeout: float) -> bool:
        """Pump the link until condition() is True (or timeout). Returns condition()."""
        end = time.time() + timeout
        while time.time() < end:
            self.pump()
            if condition():
                return True
            time.sleep(0.01)
        return bool(condition())

    @staticmethod
    def _stopped(t) -> bool:
        return t is not None and not t.driving and not t.turning and t.out_left == 0 and t.out_right == 0

    # ------------------------------------------------------------- setup
    def setup(self) -> None:
        if self.link is not None:
            self.link.arm(False)              # the 15 s autonomy rule must not start mid-recording
            self.link.stop()
            clock = self.link.sync_clock(tries=10)
            if clock is None:
                raise RuntimeError("ESP32 did not answer the clock sync (Q) - check the link / firmware")
            self.offset, rtt = clock
            self.log(f"clocks aligned with the ESP32 (round trip {rtt * 1000:.1f} ms)")
            if not self.wait(lambda: self.latest is not None, 3.0):
                raise RuntimeError("no telemetry from the ESP32")
            if self.latest.mode != "MANUAL":
                self.link.stop()              # any human command puts it back in MANUAL
        if not self.stereo.wait_ready(15):
            raise RuntimeError(f"cameras not ready: {self.stereo.stats()}")
        meta = {
            "created": dt.datetime.now().isoformat(timespec="seconds"),
            "place": self.place, "git_commit": _git_commit(),
            "capture_settings": self.cap,
            "cameras": self.stereo.stats(),
            "camera_latency_s": {"left": self.stereo.left.model.latency_s, "right": self.stereo.right.model.latency_s},
            "clock_offset_s": self.offset,
            "calibration_file_present": (ROOT / self.cfg.get("paths", {}).get(
                "calibration_file", "calibration/stereo_params.yml")).exists(),
            "config": public_config(self.cfg),
        }
        (self.out / "meta.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")

    # ------------------------------------------------------------- one move
    def move(self, kind: str, value: float) -> tuple[bool, float]:
        """Send D/T, wait until it really finished. Returns (ok, t_stop on the laptop clock)."""
        timeout = float(self.cap.get("move_timeout_s", 15))
        (self.link.drive_distance if kind == "D" else self.link.turn)(value)
        flag = (lambda t: t.driving) if kind == "D" else (lambda t: t.turning)
        sent = time.time()
        # 1) see the move START. Only the driving/turning flag counts here: move_failed may still
        #    be left over from the PREVIOUS move until the ESP32 has processed this command.
        started = self.wait(lambda: self.latest is not None and flag(self.latest)
                            and self.esp_to_laptop(self.latest.ms) >= sent - 0.05, 0.8)
        # If we never saw it start (very short move, or refused at once), only trust "stopped"
        # messages stamped well after the command certainly reached the ESP32.
        trust_after = sent if started else sent + 0.3
        # 2) wait for two "stopped" messages in a row
        streak = {"n": 0, "t": None}

        def done():
            t = self.latest
            if self._stopped(t) and self.esp_to_laptop(t.ms) >= trust_after:
                streak["n"] += 1
                streak["t"] = streak["t"] or self.esp_to_laptop(t.ms)
            else:
                streak["n"], streak["t"] = 0, None
            return streak["n"] >= 2

        finished = self.wait(done, timeout)
        if not finished:
            self.link.stop()
            self.wait(lambda: self._stopped(self.latest), 2.0)
            return False, time.time()
        return not self.latest.move_failed, streak["t"]

    # ------------------------------------------------------------- one photo
    def capture(self, step: str, command: str, move_ok: bool, t_stop: float) -> bool:
        settle = float(self.cap.get("settle_s", 0.3))
        self.wait(lambda: time.time() >= t_stop + settle, settle + 1.0)
        before = self.latest
        pair = self.stereo.wait_pair_after(t_stop + settle, int(self.cap.get("frames_per_pick", 3)),
                                           timeout_s=4.0, still_diff_max=float(self.cap.get("still_diff_max", 4.0)))
        self.pump()
        after = self.latest
        if pair is None:
            self.summary["no_pair"] += 1
            self.log(f"  [{self.idx:04d}] no frames arrived after the stop - camera problem?")
            return False
        stable = True
        if before is not None and after is not None:      # did the rover creep while we shot?
            stable = (abs(after.x - before.x) < 0.01 and abs(after.y - before.y) < 0.01
                      and abs((after.heading_deg - before.heading_deg + 180.0) % 360.0 - 180.0) < 0.5)  # wraps at +-180
        level = int(self.cap.get("png_compression", 1))
        lf, rf = f"left_{self.idx:04d}.png", f"right_{self.idx:04d}.png"
        for name, frame in ((lf, pair.left), (rf, pair.right)):
            if not cv2.imwrite(str(self.out / name), frame.image, [cv2.IMWRITE_PNG_COMPRESSION, level]):
                raise RuntimeError(f"could not write {name} - disk full?")
        t = before
        self._pose_w.writerow({
            "idx": self.idx, "step": step, "command": command, "move_ok": int(move_ok),
            "t_stop": f"{t_stop:.3f}", "t_left": f"{pair.left.t_capture:.3f}", "t_right": f"{pair.right.t_capture:.3f}",
            "gap_ms": f"{pair.gap_ms:.1f}",
            "x_m": f"{t.x:.4f}" if t else "", "y_m": f"{t.y:.4f}" if t else "",
            "heading_deg": f"{t.heading_deg:.2f}" if t else "", "ultrasonic_cm": t.distance_cm if t else "",
            "safety": t.state if t else "",
            "sharp_left": f"{pair.sharp_left:.1f}", "sharp_right": f"{pair.sharp_right:.1f}",
            "change_left": f"{pair.change_left:.2f}", "change_right": f"{pair.change_right:.2f}",
            "still": int(pair.still), "pose_stable": int(stable), "left_file": lf, "right_file": rf})
        self._pose_f.flush()
        self._tel_f.flush()
        self.summary["pairs"] += 1
        self.summary["not_still"] += int(not pair.still)
        self.summary["pose_moved"] += int(not stable)
        self._gaps.append(abs(pair.gap_ms))
        self._sharp.append((pair.sharp_left + pair.sharp_right) / 2)
        warn = ("" if pair.still else "  NOT STILL") + ("" if stable else "  ROVER MOVED")
        pose = f"x {t.x:+.2f} y {t.y:+.2f} h {t.heading_deg:+.1f}" if t else "no rover"
        self.log(f"  [{self.idx:04d}] {step:<5} {pose}  gap {pair.gap_ms:+.0f} ms  "
                 f"sharp {pair.sharp_left:.0f}/{pair.sharp_right:.0f}{warn}")
        self.idx += 1
        return True

    # ------------------------------------------------------------- the whole run
    def run(self, steps: int, interval_s: float | None = None) -> dict:
        t0 = time.time()
        step_cm = float(self.cap.get("step_cm", 30))
        turn_every = int(self.cap.get("turn_every", 4))
        turn_deg = float(self.cap.get("turn_deg", 30))
        fails_in_row, turn_sign = 0, 1
        try:
            self.setup()
            self.capture("start", "", True, time.time())          # photo 0 = where we start
            for k in range(1, steps + 1):
                if self.link is None:                              # cameras only: a human moves the rig
                    if interval_s:
                        time.sleep(interval_s)
                    else:
                        input(f"step {k}/{steps}: move the cameras, hold still, press Enter ")
                    self.capture("manual", "", True, time.time())
                    continue
                turn = (turn_every > 0 and k % turn_every == 0) or fails_in_row > 0
                kind, value = ("T", turn_sign * turn_deg) if turn else ("D", step_cm)
                ok, t_stop = self.move(kind, value)
                if not ok:
                    self.summary["failed_moves"] += 1
                    fails_in_row += 1
                    self.log(f"  move {kind} {value:+.0f} failed/blocked ({fails_in_row} in a row)")
                    if kind == "T":
                        turn_sign = -turn_sign                     # try the other way next time
                    if fails_in_row >= 3:
                        self.summary["aborted"] = "3 failed moves in a row (boxed in?)"
                        break
                else:
                    fails_in_row = 0
                self.capture("turn" if kind == "T" else "drive", f"{kind} {value:+.0f}", ok, t_stop)
        except KeyboardInterrupt:
            self.summary["aborted"] = "stopped by user (Ctrl+C)"
        except Exception as exc:              # camera died, disk full, ... -> keep what we have
            self.summary["aborted"] = f"error: {exc}"
            self.log(f"!! run stopped: {exc}")
        finally:
            if self.link is not None:
                try:
                    self.link.stop()
                except Exception:
                    pass
            self._pose_f.close()
            self._tel_f.close()
        self.summary.update({
            "duration_s": round(time.time() - t0, 1),
            "mean_gap_ms": round(sum(self._gaps) / len(self._gaps), 1) if self._gaps else None,
            "mean_sharpness": round(sum(self._sharp) / len(self._sharp), 1) if self._sharp else None,
            "folder": str(self.out)})
        (self.out / "summary.json").write_text(json.dumps(self.summary, indent=2), encoding="utf-8")
        return self.summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Stop-and-shoot stereo recorder")
    ap.add_argument("--place", default="test", help="short name for the folder, e.g. lab, corridor")
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--simulate", action="store_true", help="no hardware: simulated cameras + rover")
    ap.add_argument("--no-rover", action="store_true", help="cameras only; you move them by hand")
    ap.add_argument("--interval", type=float, default=None, help="with --no-rover: auto photo every N s")
    ap.add_argument("--stream", choices=["record", "preview"], default="record")
    args = ap.parse_args()

    from capture.stereo_pair import StereoCamera
    cfg = load_config()
    sources = ("sim", "sim") if args.simulate else None
    if args.simulate:
        from capture.sim import FakeRover
        link = None if args.no_rover else FakeRover()
    elif args.no_rover:
        link = None
    else:
        from sensors.rover_link import RoverLink
        link = RoverLink(cfg["rover"])
    out = make_run_dir(recordings_dir(cfg), args.place)
    print(f"recording to {out}")
    stereo = StereoCamera.from_config(cfg, args.stream, sources=sources).start()
    try:
        summary = RunRecorder(cfg, stereo, link, out, args.place).run(args.steps, args.interval)
    finally:
        stereo.stop()
        if link is not None:
            link.close()
    print("\n===== run summary =====")
    for k, v in summary.items():
        print(f"{k:>15}: {v}")


if __name__ == "__main__":
    main()
