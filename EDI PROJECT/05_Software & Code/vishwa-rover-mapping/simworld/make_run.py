"""Make a FAKE mapping run inside the simulated 3D room - same folder layout as capture/record_run.py,
plus the TRUE answer, so the mapping code can be checked for accuracy with no hardware.

What goes in the folder:
  left_####.png / right_####.png   stereo pairs rendered from the true rover pose
  poses.csv                        what the ESP32 WOULD report: wheel+gyro pose WITH drift
                                   (distance 3% too long, every turn 4% too big, a little noise)
  truth.csv                        the real pose of every photo (never used by the mapper, only to score it)
  stereo_params.yml                the (perfect) calibration of the simulated cameras
  meta.json, summary.json, telemetry.csv (empty)  same as a real run

The route: drive forward in 30 cm steps, turn round in 30 deg steps (side views), drive back to
the start and turn round again -> the end looks at the same place as the start (loop closure).

    python -m simworld.make_run                 # -> <recordings>/run_<date>_sim-room
    python -m simworld.make_run --out D:/x --steps 5
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path

import cv2
import numpy as np

from capture.record_run import POSE_FIELDS, TEL_FIELDS
from simworld.room import Room, StereoRig, render


def plan_route(steps: int = 7, step_m: float = 0.30, turn_deg: float = 30.0) -> list[tuple[str, float]]:
    """Moves out and back: D x steps, turn 180, D x steps, turn 180."""
    half = [("D", step_m)] * steps + [("T", turn_deg)] * int(round(180 / turn_deg))
    return half + half


def true_poses(route, start=(0.0, 0.0, 0.0)):
    x, y, h = start
    out = [("start", "", (x, y, h))]
    for kind, v in route:
        if kind == "D":
            x, y = x + v * np.cos(np.radians(h)), y + v * np.sin(np.radians(h))
            out.append(("drive", f"D {v * 100:+.0f}", (x, y, h)))
        else:
            h = (h + v + 180) % 360 - 180
            out.append(("turn", f"T {v:+.0f}", (x, y, h)))
    return out


def drifted(poses, dist_scale=1.03, turn_scale=1.04, noise_m=0.003, noise_deg=0.3, seed=3):
    """What wheels + gyro would report: every step slightly wrong, errors add up."""
    rng = np.random.default_rng(seed)
    x, y, h = poses[0][2]
    out = [(x, y, h)]
    for (_, _, (x0, y0, h0)), (_, _, (x1, y1, h1)) in zip(poses, poses[1:]):
        d = np.hypot(x1 - x0, y1 - y0) * dist_scale + rng.normal(0, noise_m)
        dh = ((h1 - h0 + 180) % 360 - 180) * turn_scale + rng.normal(0, noise_deg)
        h += dh
        x, y = x + d * np.cos(np.radians(h)), y + d * np.sin(np.radians(h))
        out.append((x, y, (h + 180) % 360 - 180))      # the ESP32 reports -180..180
    return out


def make_run(out_dir: Path, room: Room | None = None, rig: StereoRig | None = None,
             steps: int = 7, step_m: float = 0.30, turn_deg: float = 30.0, log=print) -> Path:
    room, rig = room or Room(), rig or StereoRig()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    truth = true_poses(plan_route(steps, step_m, turn_deg))
    odo = drifted(truth)
    with open(out / "poses.csv", "w", newline="", encoding="utf-8") as fp, \
         open(out / "truth.csv", "w", newline="", encoding="utf-8") as ft:
        wp, wt = csv.DictWriter(fp, POSE_FIELDS), csv.writer(ft)
        wp.writeheader()
        wt.writerow(["idx", "x_m", "y_m", "heading_deg"])
        for i, ((step, cmd, (x, y, h)), (ox, oy, oh)) in enumerate(zip(truth, odo)):
            left, depth = render(room, rig, x, y, h, "left", seed=2 * i)
            right, _ = render(room, rig, x, y, h, "right", seed=2 * i + 1)
            lf, rf = f"left_{i:04d}.png", f"right_{i:04d}.png"
            cv2.imwrite(str(out / lf), left)
            cv2.imwrite(str(out / rf), right)
            ahead = depth[rig.height // 2 - 10: rig.height // 2 + 10, rig.width // 2 - 15: rig.width // 2 + 15]
            t = 1000.0 + 5 * i
            wp.writerow({"idx": i, "step": step, "command": cmd, "move_ok": 1, "t_stop": f"{t:.3f}",
                         "t_left": f"{t + 0.4:.3f}", "t_right": f"{t + 0.4:.3f}", "gap_ms": "0.0",
                         "x_m": f"{ox:.4f}", "y_m": f"{oy:.4f}", "heading_deg": f"{oh:.2f}",
                         "ultrasonic_cm": int(round((float(ahead.min()) + rig.cam_forward - 0.12) * 100)),
                         "safety": "CLEAR", "sharp_left": "200.0", "sharp_right": "200.0",
                         "change_left": "0.50", "change_right": "0.50", "still": 1, "pose_stable": 1,
                         "left_file": lf, "right_file": rf})
            wt.writerow([i, f"{x:.4f}", f"{y:.4f}", f"{h:.2f}"])
            log(f"  [{i:04d}] {step:<5} true x {x:+.2f} y {y:+.2f} h {h:+.0f}   odometry x {ox:+.2f} y {oy:+.2f} h {oh:+.1f}")
    with open(out / "telemetry.csv", "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, TEL_FIELDS).writeheader()
    rig.calibration().save(out / "stereo_params.yml")
    meta = {"created": dt.datetime.now().isoformat(timespec="seconds"), "place": "sim-room", "simulated": True,
            "rig": {"width": rig.width, "height": rig.height, "fx": rig.fx, "baseline": rig.baseline,
                    "cam_height": rig.cam_height, "cam_forward": rig.cam_forward},
            "camera_mount": {"forward_m": rig.cam_forward, "left_m": rig.baseline / 2,
                             "height_m": rig.cam_height, "pitch_deg": 0.0},
            "room": {"lo": room.lo.tolist(), "hi": room.hi.tolist(),
                     "boxes": [[list(b.lo), list(b.hi)] for b in room.boxes]}}
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"pairs": len(truth), "simulated": True}, indent=2), encoding="utf-8")
    return out


def main() -> None:
    from common.config import load_config, recordings_dir
    ap = argparse.ArgumentParser(description="Fake mapping run in the simulated room (with ground truth)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--steps", type=int, default=7, help="30 cm steps each way (7 = 2.1 m)")
    args = ap.parse_args()
    out = Path(args.out) if args.out else recordings_dir(load_config()) / f"run_{dt.datetime.now():%Y%m%d_%H%M%S}_sim-room"
    print(f"rendering a simulated run to {out}")
    make_run(out, steps=args.steps)
    print(f"done. Build the map with:\n  python -m mapping.build_map \"{out}\"")


if __name__ == "__main__":
    main()
