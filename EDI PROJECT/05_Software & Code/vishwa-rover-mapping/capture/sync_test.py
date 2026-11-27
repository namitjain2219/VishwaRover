"""Phase 4.4 - LED test: how late is each camera, and how far apart are the two?

Run (rover connected, both cameras looking at the ESP32's sync LED, room not too bright):
    python -m capture.sync_test                  # uses the preview stream (stream2)
    python -m capture.sync_test --stream record  # measure the full-quality stream too
    python -m capture.sync_test --simulate       # no hardware: built-in simulator

HOW IT WORKS (flash-based sync, like Shrestha et al., ACM MM 2006, using our own LED)
  1. Clock sync: RoverLink.sync_clock() lines up the ESP32 clock with the laptop clock
     (NTP-style ping-pong, keeps the fastest reply).
  2. Record a few seconds of BOTH cameras (small greyscale copies of EVERY frame).
  3. Send "L n": the ESP32 blinks n times and reports the exact ON time of each blink ("B,ms").
  4. FIND THE LED BY ITSELF (no clicking): the LED spot is where brightness jumps the most
     (95th percentile minus median over time). Up to 5 candidate spots are tried; the one whose
     blinks best match the ESP32's blink count wins.
  5. Each blink's appearance time = midpoint between the last dark frame and the first lit frame
     (removes the frame-time rounding on average). delay = appearance - ESP32 ON time.
  6. Results per camera: mean delay + spread. Sync error = left delay - right delay.
     Saved to calibration/camera_timing.yaml -> camera.py uses it to correct every timestamp.

Two delays are reported per camera:
  latency_s          delay left after the timestamp model (what camera.py subtracts)
  arrival_latency_s  plain "frame arrived on the laptop" delay (used when a source has no pts)
"""
from __future__ import annotations

import argparse
import datetime as dt
import threading
import time

import cv2
import numpy as np
import yaml

from common.config import ROOT, load_config, recordings_dir

REC_W = 320          # width of the small copies we store for every frame


# ------------------------------------------------------------------ recording
class FrameRecorder:
    """Listener for CameraStream: keeps (t_arrival, t_capture, small grey image) of every frame."""

    def __init__(self):
        self.lock = threading.Lock()
        self.rows = []

    def __call__(self, frame) -> None:
        img = frame.image
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        h, w = g.shape[:2]
        g = cv2.resize(g, (REC_W, max(1, round(h * REC_W / w))), interpolation=cv2.INTER_AREA)
        with self.lock:
            self.rows.append((frame.t_arrival, frame.t_capture, bool(frame.used_pts), g))

    def take(self):
        with self.lock:
            rows, self.rows = self.rows, []
        return rows


# ------------------------------------------------------------------ analysis (pure functions, unit-tested)
def candidate_spots(stack: np.ndarray, count: int = 5, radius: int = 6) -> list[tuple[int, int]]:
    """Places where brightness jumps the most over time (likely the LED)."""
    jump = np.percentile(stack, 95, axis=0) - np.median(stack, axis=0)
    jump = cv2.GaussianBlur(jump.astype(np.float32), (0, 0), 1.5)
    spots = []
    for _ in range(count):
        y, x = np.unravel_index(int(np.argmax(jump)), jump.shape)
        if jump[y, x] <= 5:                 # nothing blinks noticeably any more
            break
        spots.append((int(y), int(x)))
        jump[max(0, y - 4 * radius): y + 4 * radius + 1, max(0, x - 4 * radius): x + 4 * radius + 1] = 0
    return spots


def spot_series(stack: np.ndarray, spot: tuple[int, int], radius: int = 3) -> np.ndarray:
    """Average brightness of a small square around `spot`, for every frame."""
    y, x = spot
    return stack[:, max(0, y - radius): y + radius + 1, max(0, x - radius): x + radius + 1].mean(axis=(1, 2))


def find_rises(times: np.ndarray, series: np.ndarray) -> list[float]:
    """Times when the spot turns ON (midpoint between the last dark and first lit frame)."""
    lo, hi = float(np.median(series)), float(series.max())
    if hi - lo < 10:                        # no real blink (contrast too small)
        return []
    on = series > lo + 0.5 * (hi - lo)
    idx = np.nonzero(on[1:] & ~on[:-1])[0] + 1
    return [float((times[i - 1] + times[i]) / 2) for i in idx]


def match_delays(led_times: list[float], rises: list[float], max_delay_s: float = 2.0) -> list[float]:
    """For each LED ON time, the first unused rise after it -> its delay."""
    delays, used = [], set()
    for t_led in led_times:
        for j, t_r in enumerate(rises):
            if j not in used and t_led - 0.05 <= t_r <= t_led + max_delay_s:
                delays.append(t_r - t_led)
                used.add(j)
                break
    return delays


def analyse_camera(rows, led_times: list[float], max_delay_s: float = 2.0) -> dict:
    """Find the LED in one camera's recording and measure its delay."""
    if len(rows) < 10:
        return {"ok": False, "why": f"only {len(rows)} frames recorded"}
    t_arr = np.array([r[0] for r in rows])
    t_cap = np.array([r[1] for r in rows])
    stack = np.stack([r[3] for r in rows]).astype(np.float32)
    best = None
    for spot in candidate_spots(stack):
        series = spot_series(stack, spot)
        rises_cap = find_rises(t_cap, series)
        d_cap = match_delays(led_times, rises_cap, max_delay_s)
        score = len(d_cap) - 0.5 * abs(len(rises_cap) - len(led_times))   # matched blinks, few extras
        if best is None or score > best[0]:
            best = (score, spot, series, d_cap, match_delays(led_times, find_rises(t_arr, series), max_delay_s))
    if best is None or not best[3]:
        return {"ok": False, "why": "LED not found - is it in view of this camera? room too bright?"}
    _, spot, series, d_cap, d_arr = best
    # frame period = total time / frames. (Not the median gap: Wi-Fi delivers frames in bursts,
    # which makes many gaps look short.)
    period = float((t_arr[-1] - t_arr[0]) / (len(t_arr) - 1)) if len(t_arr) > 1 else 0.0
    return {
        "ok": True,
        "blinks_seen": len(d_cap),
        "spot_xy_small": [spot[1], spot[0]],
        "latency_ms": round(float(np.mean(d_cap)) * 1000, 1),
        "latency_spread_ms": round(float(np.std(d_cap)) * 1000, 1),
        "arrival_latency_ms": round(float(np.mean(d_arr)) * 1000, 1) if d_arr else None,
        "frame_period_ms": round(period * 1000, 1),
        "fps": round(1 / period, 1) if period > 0 else None,
        "uses_pts": bool(np.mean([r[2] for r in rows]) > 0.5),
        "series_contrast": round(float(series.max() - np.median(series)), 1),
    }


# ------------------------------------------------------------------ the test
def run_sync_test(link, stereo, blinks: int = 5, warmup_s: float = 1.5, max_delay_s: float = 2.0,
                  log=print) -> dict:
    """Full LED test. `link` = RoverLink (or sim FakeRover), `stereo` = started StereoCamera
    built with use_timing=False. Returns the result dict (does not save)."""
    log("1/4 clock sync with the ESP32 ...")
    clock = link.sync_clock(tries=15)
    if clock is None:
        raise RuntimeError("ESP32 did not answer the clock sync (Q). Is the rover connected?")
    offset, rtt = clock
    log(f"    clocks aligned (round trip {rtt * 1000:.1f} ms - smaller = more exact)")

    log("2/4 recording both cameras ...")
    if not stereo.wait_ready(10):
        raise RuntimeError("cameras did not deliver frames - check preview first")
    recs = {"left": FrameRecorder()}
    stereo.left.add_listener(recs["left"])
    if not stereo.shared:
        recs["right"] = FrameRecorder()
        stereo.right.add_listener(recs["right"])
    time.sleep(warmup_s)                                   # some dark frames before the first blink

    log(f"3/4 blinking the LED {blinks} times ...")
    link.read()                                            # drop old messages
    link.sync_blink(blinks)
    led_esp_ms, t_end = [], time.time() + blinks * 0.5 + 4.0
    while time.time() < t_end and len(led_esp_ms) < blinks:
        _, lines = link.read()
        led_esp_ms += [int(l.split(",")[1]) for l in lines if l.startswith("B,")]
        time.sleep(0.01)
    time.sleep(max_delay_s if len(led_esp_ms) else 0.5)   # let the last blink travel through the cameras
    for side, rec in recs.items():
        (stereo.left if side == "left" else stereo.right).remove_listener(rec)
    if not led_esp_ms:
        raise RuntimeError("ESP32 sent no 'B,' blink reports - old firmware? (needs the L command)")
    led_times = [ms / 1000.0 - offset for ms in led_esp_ms]   # ESP32 clock -> laptop clock

    log("4/4 finding the LED + measuring ...")
    result = {"measured": dt.datetime.now().isoformat(timespec="seconds"),
              "blinks_sent": blinks, "blinks_reported": len(led_times),
              "clock_offset_s": round(offset, 4), "clock_rtt_ms": round(rtt * 1000, 2)}
    for side, rec in recs.items():
        result[side] = analyse_camera(rec.take(), led_times, max_delay_s)
    if stereo.shared:
        result["right"] = dict(result["left"])
    L, R = result["left"], result["right"]
    if L.get("ok") and R.get("ok"):
        result["sync_error_ms"] = round(L["latency_ms"] - R["latency_ms"], 1)
    return result


def save_timing(result: dict, stream_name: str, path=None) -> None:
    """Merge the measured delays into calibration/camera_timing.yaml (used by camera.py)."""
    path = path or ROOT / "calibration" / "camera_timing.yaml"
    data = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for side in ("left", "right"):
        r = result.get(side, {})
        if not r.get("ok"):
            continue
        data.setdefault(side, {})[stream_name] = {
            "latency_s": round(r["latency_ms"] / 1000, 4),
            "arrival_latency_s": round((r["arrival_latency_ms"] or r["latency_ms"]) / 1000, 4),
            "spread_ms": r["latency_spread_ms"], "fps": r["fps"], "uses_pts": r["uses_pts"],
            "blinks_seen": r["blinks_seen"], "measured": result["measured"]}
    if "sync_error_ms" in result:
        data.setdefault("sync_error_ms", {})[stream_name] = result["sync_error_ms"]
    path.parent.mkdir(parents=True, exist_ok=True)
    header = "# Written by capture/sync_test.py - camera delays measured with the LED test.\n"
    path.write_text(header + yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def print_report(result: dict, stream_name: str) -> None:
    print(f"\n===== LED sync test ({stream_name}) =====")
    print(f"ESP32 clock aligned with the laptop (round trip {result['clock_rtt_ms']} ms)")
    for side in ("left", "right"):
        r = result[side]
        if not r.get("ok"):
            print(f"{side:>5}: FAILED - {r.get('why')}")
            continue
        print(f"{side:>5}: delay {r['latency_ms']:6.1f} ms (+-{r['latency_spread_ms']:.0f})  "
              f"arrival {r['arrival_latency_ms']} ms  fps {r['fps']}  blinks {r['blinks_seen']}/{result['blinks_reported']}"
              f"  {'camera timestamps used' if r['uses_pts'] else 'no camera timestamps (arrival time only)'}")
    if "sync_error_ms" in result:
        err = result["sync_error_ms"]
        frame_ms = min(result["left"]["frame_period_ms"], result["right"]["frame_period_ms"])
        print(f"left-right sync error: {err:+.1f} ms  (one frame = {frame_ms:.0f} ms)")
        if abs(err) > frame_ms:
            print("-> more than one frame apart: ALWAYS use stop-and-shoot for mapping (record_run.py).")
        else:
            print("-> within one frame: live pairing is usable at slow speed; stop-and-shoot is still best.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Measure camera delays with the ESP32 sync LED")
    ap.add_argument("--blinks", type=int, default=5)
    ap.add_argument("--stream", choices=["preview", "record"], default="preview")
    ap.add_argument("--simulate", action="store_true", help="no hardware: simulated cameras + rover")
    ap.add_argument("--no-save", action="store_true", help="don't update camera_timing.yaml")
    args = ap.parse_args()

    from capture.stereo_pair import StereoCamera
    cfg = load_config()
    cams = cfg.get("cameras", {})
    stream_name = cams.get("record_stream" if args.stream == "record" else "preview_stream", args.stream)
    if args.simulate:
        from capture.sim import FakeRover
        link, sources = FakeRover(), ("sim", "sim")
    else:
        from sensors.rover_link import RoverLink
        link, sources = RoverLink(cfg["rover"]), None
    stereo = StereoCamera.from_config(cfg, args.stream, use_timing=False, sources=sources).start()
    try:
        result = run_sync_test(link, stereo, args.blinks)
    finally:
        stereo.stop()
        link.close()
    print_report(result, stream_name)
    out = recordings_dir(cfg) / f"sync_test_{dt.datetime.now():%Y%m%d_%H%M%S}.yaml"
    out.write_text(yaml.safe_dump(result, sort_keys=False), encoding="utf-8")
    print(f"full result: {out}")
    if not args.no_save and not args.simulate:
        save_timing(result, stream_name)
        print("saved delays to calibration/camera_timing.yaml (camera.py will use them)")
    elif args.simulate:
        print("(simulation: camera_timing.yaml NOT changed)")


if __name__ == "__main__":
    main()
