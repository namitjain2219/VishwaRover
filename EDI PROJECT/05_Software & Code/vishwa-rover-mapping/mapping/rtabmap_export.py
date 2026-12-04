"""Phase 8.R1 - export a run in the KITTI stereo layout that RTAB-Map's command-line tool reads.

    python -m mapping.rtabmap_export <run folder> [--out <folder>]

  image_0/ image_1/   rectified LEFT / RIGHT, grey      (000000.png, 000001.png, ...)
  image_2/ image_3/   rectified LEFT / RIGHT, colour    (used with --color)
  calib.txt           P0..P3: rectified camera matrices (focal, centre, baseline in P1/P3)
  times.txt           one time (s) per frame
  wheel_poses.txt     the rover's wheel+gyro camera poses, KITTI format (for comparison only)
  kept.txt            which run frames were exported (the trust pre-filter drops the rest)

Pre-filter: frames taken while moving / with the rover creeping are dropped - RTAB-Map does its
own stereo, so it must never get an out-of-sync pair.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from common.config import load_config
from common.geometry import invert, rectified_to_camera, rover_pose
from mapping.run_loader import camera_mount, load_calibration, load_run


def _p_line(name: str, P: np.ndarray) -> str:
    return f"{name}: " + " ".join(f"{v:.12e}" for v in np.asarray(P, float).reshape(-1)[:12])


def export_kitti(run, cfg: dict, out: Path, log=print) -> dict:
    calib = load_calibration(run, cfg)
    T_rover_cam = camera_mount(run, cfg).rover_to_camera() @ rectified_to_camera(calib.R1)
    out = Path(out)
    for d in ("image_0", "image_1", "image_2", "image_3"):
        (out / d).mkdir(parents=True, exist_ok=True)
    kept, times, wheel = [], [], []
    T0 = None
    for f in run.frames:
        if not (f.still and f.pose_stable):
            log(f"  skip frame {f.idx}: not a still pair")
            continue
        left, right = calib.rectify(*run.images(f))
        k = len(kept)
        cv2.imwrite(str(out / "image_2" / f"{k:06d}.png"), left)
        cv2.imwrite(str(out / "image_3" / f"{k:06d}.png"), right)
        cv2.imwrite(str(out / "image_0" / f"{k:06d}.png"), cv2.cvtColor(left, cv2.COLOR_BGR2GRAY))
        cv2.imwrite(str(out / "image_1" / f"{k:06d}.png"), cv2.cvtColor(right, cv2.COLOR_BGR2GRAY))
        kept.append(f.idx)
        times.append(k * 1.0)                 # stop-and-shoot: real time between stops doesn't matter
        if f.has_pose:
            T = rover_pose(f.x, f.y, f.heading_deg) @ T_rover_cam
            T0 = T if T0 is None else T0
            wheel.append(invert(T0) @ T)
    P1, P2 = calib.P1, calib.P2
    (out / "calib.txt").write_text("\n".join([_p_line("P0", P1), _p_line("P1", P2),
                                              _p_line("P2", P1), _p_line("P3", P2)]) + "\n", encoding="utf-8")
    (out / "times.txt").write_text("\n".join(f"{t:.6e}" for t in times) + "\n", encoding="utf-8")
    (out / "kept.txt").write_text("\n".join(map(str, kept)) + "\n", encoding="utf-8")
    if len(wheel) == len(kept):
        (out / "wheel_poses.txt").write_text(
            "\n".join(" ".join(f"{v:.6e}" for v in T[:3].reshape(-1)) for T in wheel) + "\n", encoding="utf-8")
    log(f"exported {len(kept)}/{len(run.frames)} frames to {out}")
    return {"frames": len(kept), "kept": kept, "folder": str(out)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Export a run for RTAB-Map (KITTI stereo layout)")
    ap.add_argument("run")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    run = load_run(args.run)
    export_kitti(run, load_config(), Path(args.out) if args.out else run.folder / "kitti")


if __name__ == "__main__":
    main()
