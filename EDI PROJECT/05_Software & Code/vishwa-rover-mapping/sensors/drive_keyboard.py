"""Rover control station: drive by keyboard, and let the rover explore by itself when you stop.

Run from the project folder:   python -m sensors.drive_keyboard
Click the window first so it gets your key presses.

  HOLD  W / S / A / D   drive forward / back / spin left / spin right (release = stop)
  Z / C                 turn exactly 90 deg left / right
  SPACE                 stop
  Y                     arm / disarm autonomy (the 15-second rule)
  X                     explore now          G   go home now
  H                     set HOME = here
  F / B                 drive exactly 30 cm forward / back (stop-and-shoot mapping)
  L                     blink the camera sync LED 5 times
  + / -                 speed up / down
  E                     EMERGENCY STOP       R   release it
  Q                     quit (also disarms, so the rover won't drive off)

The 15-second rule (only when ARMED):
  * no key for 15 s, laptop connected  -> rover EXPLORES (this program's explorer drives it)
  * no key for 15 s, link lost         -> rover drives itself back HOME along its trail
  * press ANY key during autonomy      -> you are in control again, instantly
The ESP32 safety stop, speed limit and watchdog work under every mode.
"""
from __future__ import annotations

import time

import cv2
import numpy as np

from common.config import load_config
from sensors.auto_explore import Explorer
from sensors.rover_link import RoverLink, Telemetry

STATE_COLOUR = {"CLEAR": (80, 200, 80), "SLOW": (0, 200, 255), "STOP": (60, 60, 255), "FAULT": (200, 80, 200)}
MODE_COLOUR = {"MANUAL": (255, 255, 255), "EXPLORE": (255, 200, 80), "HOME": (0, 200, 255), "PARKED": (180, 180, 180)}
FONT = cv2.FONT_HERSHEY_SIMPLEX


def put(img, text, y, colour=(220, 220, 220), scale=0.6, x=15, thick=1):
    cv2.putText(img, text, (x, y), FONT, scale, colour, thick, cv2.LINE_AA)


def draw(t: Telemetry | None, you: str, speed: int, explorer_status: str) -> np.ndarray:
    img = np.zeros((330, 600, 3), np.uint8)
    put(img, f"You: {you}   speed {speed}", 28, (255, 255, 255), 0.65, thick=2)
    if not t:
        put(img, "waiting for ESP32...", 90, (150, 150, 150), 0.8)
        return img
    put(img, t.mode, 75, MODE_COLOUR.get(t.mode, (255, 255, 255)), 1.2, thick=3)
    put(img, "ARMED" if t.armed else "not armed (Y)", 75, (80, 200, 80) if t.armed else (150, 150, 150), 0.6, x=330)
    if t.auto_in_s >= 0:
        put(img, f"autonomy in {t.auto_in_s:4.1f} s - press any key to stay in control", 105, (0, 200, 255), 0.5)
    col = STATE_COLOUR.get(t.state, (255, 255, 255))
    put(img, f"{t.state}  {t.distance_cm:.0f} cm", 145, col, 0.9, thick=2)
    put(img, f"motors L {t.out_left:4d}  R {t.out_right:4d}", 145, (200, 200, 200), 0.55, x=330)
    put(img, f"pos x {t.x:5.2f}  y {t.y:5.2f} m   heading {t.heading_deg:6.1f}   home {t.home_dist:4.1f} m", 180)
    put(img, f"trail {t.crumbs} crumbs   gyro {'OK' if t.gyro_ok else 'MISSING'}   home-step {t.home_step}", 205)
    batt = f"{t.battery_v:.2f} V" if t.battery_v >= 0 else "n/a"
    wifi = f"{t.rssi} dBm" if t.rssi else "USB"
    put(img, f"battery {batt}   wifi {wifi}", 225, (60, 60, 255) if t.battery_low else (200, 200, 200), 0.5)
    flags = []
    if t.turning: flags.append("TURNING")
    if t.driving: flags.append("MOVING 30cm")
    if t.move_failed: flags.append("LAST MOVE FAILED")
    if t.battery_low: flags.append("BATTERY LOW")
    if t.stuck: flags.append("STUCK!")
    if t.need_help: flags.append("NEEDS HELP - could not get home")
    if t.estop: flags.append("EMERGENCY STOP - press R")
    if flags:
        put(img, "  ".join(flags), 252, (60, 60, 255), 0.55, thick=2)
    if t.mode == "EXPLORE" and explorer_status:
        put(img, f"explorer: {explorer_status}", 278, (255, 200, 80), 0.5)
    put(img, "WASD hold | Z/C 90deg | F/B 30cm | L sync blink | SPACE stop", 302, (120, 120, 120), 0.4)
    put(img, "Y arm | X explore | G home | H set home | E estop | R release | Q quit", 320, (120, 120, 120), 0.4)
    return img


def main(start_explore: bool = False) -> None:
    cfg = load_config()
    link = RoverLink(cfg["rover"])
    auto_cfg = cfg.get("autonomy", {})
    explorer = Explorer(link, auto_cfg)
    speed = int(cfg["drive"]["default_speed"])
    turn = int(cfg["drive"]["turn_speed"])
    hold_s = float(cfg["drive"].get("hold_ms", 700)) / 1000.0
    period = 1.0 / float(cfg["rover"]["send_rate_hz"])

    if auto_cfg.get("arm_on_start", False) or start_explore:
        link.arm(True)
    if start_explore:
        link.explore()

    latest: Telemetry | None = None
    last_mode = ""
    drive_cmd, drive_until = (0, 0), 0.0
    last_send = 0.0
    you = "idle"
    try:
        while True:
            now = time.time()
            key = cv2.waitKey(20) & 0xFF
            if key != 255:
                k = chr(key).lower()
                # ANY key during autonomy = take control back (except "explore"/"go home" requests)
                if latest and latest.mode != "MANUAL" and k not in ("x", "g", "q"):
                    link.stop()
                if k == "q":
                    break
                moves = {"w": (speed, speed), "s": (-speed, -speed), "a": (-turn, turn), "d": (turn, -turn)}
                if k in moves:
                    drive_cmd, drive_until = moves[k], now + hold_s
                    you = {"w": "forward", "s": "back", "a": "spin left", "d": "spin right"}[k]
                elif k == " ":
                    drive_until = 0; link.stop(); you = "stop"
                elif k == "z":
                    link.turn(90); you = "turn 90 left"
                elif k == "c":
                    link.turn(-90); you = "turn 90 right"
                elif k == "y":
                    link.arm(not (latest and latest.armed)); you = "arm/disarm"
                elif k == "x":
                    link.explore(); you = "explore request"
                elif k == "g":
                    link.go_home(); you = "go-home request"
                elif k == "h":
                    link.set_home(); you = "home set here"
                elif k == "f":
                    link.drive_distance(30); you = "forward 30 cm"
                elif k == "b":
                    link.drive_distance(-30); you = "back 30 cm"
                elif k == "l":
                    link.sync_blink(5); you = "sync LED blink x5"
                elif k in ("+", "="):
                    speed = min(255, speed + 15)
                elif k == "-":
                    speed = max(0, speed - 15)
                elif k == "e":
                    link.emergency_stop(); you = "EMERGENCY STOP"
                elif k == "r":
                    link.release(); you = "released"

            packets, other = link.read()
            for msg in other:
                print(msg)
            if packets:
                latest = packets[-1]
                if latest.mode == "EXPLORE" and last_mode != "EXPLORE":
                    explorer.reset(now)
                last_mode = latest.mode

            if now - last_send >= period:
                last_send = now
                if now < drive_until:                       # human is holding a drive key
                    link.drive(*drive_cmd)
                elif latest and latest.mode == "EXPLORE":   # explorer drives
                    explorer.step(latest, now)
                    you = "idle (rover exploring)"
                else:                                       # nobody driving: just "I'm alive"
                    link.heartbeat()
                    if you in ("forward", "back", "spin left", "spin right"):
                        you = "idle"

            cv2.imshow("Vishwa Rover control", draw(latest, you, speed, explorer.status))
    finally:
        link.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
