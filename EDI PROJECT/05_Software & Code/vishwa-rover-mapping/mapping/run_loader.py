"""Phase 8.1 - read a recorded run folder (made by capture/record_run.py or simworld/make_run.py).

    run = load_run("D:/VishwaRover-data/run_20261204_101500_lab")
    for f in run.frames:  left, right = run.images(f);  f.x, f.y, f.heading_deg ...

Which calibration is used: the run's own stereo_params.yml if it has one (simulated runs do),
otherwise the project one (calibration/stereo_params.yml). Which camera mount: the run's
meta.json if it has one, otherwise config.yaml -> mapping.camera_mount.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from common.config import ROOT
from common.geometry import CameraMount


def _num(row: dict, key: str, default=None):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        return default


@dataclass
class Frame:
    idx: int
    step: str
    left_file: str
    right_file: str
    x: float | None              # wheel + gyro pose from the ESP32 (None if no rover)
    y: float | None
    heading_deg: float | None
    ultrasonic_cm: float | None
    still: bool
    pose_stable: bool
    move_ok: bool
    sharpness: float
    gap_ms: float
    true_pose: tuple | None = None   # only for simulated runs (truth.csv)

    @property
    def has_pose(self) -> bool:
        return self.x is not None and self.y is not None and self.heading_deg is not None


@dataclass
class Run:
    folder: Path
    frames: list[Frame]
    meta: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.folder.name

    def images(self, f: Frame) -> tuple[np.ndarray, np.ndarray]:
        left = cv2.imread(str(self.folder / f.left_file), cv2.IMREAD_COLOR)
        right = cv2.imread(str(self.folder / f.right_file), cv2.IMREAD_COLOR)
        if left is None or right is None:
            raise FileNotFoundError(f"missing image for frame {f.idx} in {self.folder}")
        return left, right

    @property
    def has_truth(self) -> bool:
        return all(f.true_pose is not None for f in self.frames)


def load_run(folder) -> Run:
    folder = Path(folder)
    poses = folder / "poses.csv"
    if not poses.exists():
        raise FileNotFoundError(f"{poses} not found - is this a run folder from record_run.py?")
    truth = {}
    if (folder / "truth.csv").exists():
        with open(folder / "truth.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                truth[int(r["idx"])] = (float(r["x_m"]), float(r["y_m"]), float(r["heading_deg"]))
    frames = []
    with open(poses, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            i = int(r["idx"])
            sl, sr = _num(r, "sharp_left", 0.0), _num(r, "sharp_right", 0.0)
            frames.append(Frame(
                idx=i, step=r.get("step", ""), left_file=r["left_file"], right_file=r["right_file"],
                x=_num(r, "x_m"), y=_num(r, "y_m"), heading_deg=_num(r, "heading_deg"),
                ultrasonic_cm=_num(r, "ultrasonic_cm"),
                still=r.get("still", "1") == "1", pose_stable=r.get("pose_stable", "1") == "1",
                move_ok=r.get("move_ok", "1") == "1", sharpness=min(sl, sr),
                gap_ms=abs(_num(r, "gap_ms", 0.0)), true_pose=truth.get(i)))
    meta = {}
    if (folder / "meta.json").exists():
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    return Run(folder, frames, meta)


def load_calibration(run: Run, cfg: dict):
    from calibration.stereo_model import StereoCalibration
    own = run.folder / "stereo_params.yml"
    if own.exists():
        return StereoCalibration.load(own)
    return StereoCalibration.load(ROOT / cfg.get("paths", {}).get("calibration_file", "calibration/stereo_params.yml"))


def camera_mount(run: Run, cfg: dict) -> CameraMount:
    m = run.meta.get("camera_mount")
    if m:
        return CameraMount(**{k: float(v) for k, v in m.items() if k in CameraMount.__dataclass_fields__})
    return CameraMount.from_config(cfg)
