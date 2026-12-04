"""Phase 6.2 - slider tool: tune the depth settings on a saved stereo pair, by eye.

    python -m depth.tune_sgbm <run folder> [index]
    python -m depth.tune_sgbm --simulate                  # a pair from the simulated room

Move the sliders, watch the depth picture (warm = near, black = unknown) and the numbers
(valid % and time). Press S to save the values into config.yaml (depth: section), Q to quit.
"""
from __future__ import annotations

import argparse
import re

import cv2
import numpy as np

from common.config import ROOT, load_config
from depth.stereo_depth import DepthSettings, StereoDepth, colour_depth

SLIDERS = [  # name, max, to-setting
    ("num_disparities/16", 16, lambda v: ("num_disparities", max(1, v) * 16)),
    ("block_size", 21, lambda v: ("block_size", max(3, v) | 1)),
    ("uniqueness", 30, lambda v: ("uniqueness", v)),
    ("speckle_window", 300, lambda v: ("speckle_window", v)),
    ("min_texture x10", 100, lambda v: ("min_texture", v / 10)),
    ("CLAHE on", 1, lambda v: ("clahe", bool(v))),
    ("WLS on", 1, lambda v: ("wls", bool(v))),
]


def save_to_config(values: dict, path=ROOT / "config.yaml") -> None:
    """Write values into the depth: section of config.yaml, keeping every comment."""
    text = path.read_text(encoding="utf-8")
    for key, val in values.items():
        val_txt = str(val).lower() if isinstance(val, bool) else str(val)
        pattern = rf"(?m)^(depth:[^\n]*\n(?:[ \t].*\n|\n)*?[ \t]+{key}:[ \t]*)([^#\n]*?)([ \t]*(#.*)?)$"
        text, n = re.subn(pattern, lambda m: m.group(1) + val_txt + m.group(3), text, count=1)
        if n == 0:
            raise KeyError(f"depth.{key} not found in config.yaml")
    path.write_text(text, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Tune stereo depth with sliders")
    ap.add_argument("run", nargs="?")
    ap.add_argument("index", nargs="?", type=int, default=0)
    ap.add_argument("--simulate", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    if args.simulate or not args.run:
        from simworld.room import Room, StereoRig, render
        room, rig = Room(), StereoRig()
        calib = rig.calibration()
        left, right = render(room, rig, 1.0, 0.0, 15, "left")[0], render(room, rig, 1.0, 0.0, 15, "right")[0]
    else:
        from mapping.run_loader import load_calibration, load_run
        run = load_run(args.run)
        calib = load_calibration(run, cfg)
        left, right = run.images(run.frames[args.index])
    left, right = calib.rectify(left, right)
    s = DepthSettings.from_config(cfg, auto_range=False)
    win = "depth tuner (S = save to config.yaml, Q = quit)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    start = {"num_disparities/16": s.num_disparities // 16, "block_size": s.block_size, "uniqueness": s.uniqueness,
             "speckle_window": s.speckle_window, "min_texture x10": int(s.min_texture * 10),
             "CLAHE on": int(s.clahe), "WLS on": int(s.wls)}
    for name, mx, _ in SLIDERS:
        cv2.createTrackbar(name, win, start[name], mx, lambda _v: None)
    while True:
        chosen = dict(fn(cv2.getTrackbarPos(name, win)) for name, _, fn in SLIDERS)
        st = DepthSettings.from_config(cfg, auto_range=False, **chosen)
        r = StereoDepth(calib, st).compute(left, right, rectified=True)
        view = np.hstack([r.left_rect, colour_depth(r.depth, st.max_depth_m)])
        cv2.putText(view, f"valid {r.valid_fraction:.0%}   {r.ms:.0f} ms   near limit {st.min_depth_m:.2f} m",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.imshow(win, view)
        key = cv2.waitKey(100) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("s"):
            save_to_config(chosen)
            print("saved to config.yaml:", chosen)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
