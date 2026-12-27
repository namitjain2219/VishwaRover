"""Saved runs and finished maps, prepared for the page (read only)."""
from __future__ import annotations

import base64
import csv
import datetime as dt
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from common.config import ROOT, project_dir, recordings_dir
from dashboard.hub import describe_change
from dashboard.video import shrink
from sensors.rover_link import Telemetry

PARTS = {"valid": "little depth in the picture", "fitness": "fits the map only partly", "rmse": "rough fit to the map",
         "agree": "camera and wheels disagree", "sharp": "blurry picture", "ultra": "front sensor disagrees with the depth"}


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _rows(path: Path) -> list[dict]:
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def _num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


class Library:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.calibration = ROOT / cfg.get("paths", {}).get("calibration_file", "calibration/stereo_params.yml")

    @property
    def recordings(self) -> Path:
        return recordings_dir(self.cfg)

    @property
    def results(self) -> Path:
        return project_dir(self.cfg.get("paths", {}).get("results_dir", "results"))

    def folders(self, name: str) -> tuple[Path | None, Path | None]:
        """(recording folder, map folder). Only plain folder names that really exist are accepted."""
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name or ""):
            return None, None
        rec, res = self.recordings / name, self.results / name
        return (rec if (rec / "poses.csv").exists() else None), (res if (res / "report.json").exists() else None)

    def runs(self) -> list[dict]:
        names = {p.parent.name for p in self.recordings.glob("run_*/poses.csv")}
        names |= {p.parent.name for p in self.results.glob("*/report.json")}
        out = []
        for name in names:
            rec, res = self.folders(name)
            if not rec and not res:
                continue
            meta, report = _json(rec / "meta.json") if rec else {}, _json(res / "report.json") if res else {}
            m = re.match(r"run_(\d{8}_\d{6})_(.*)", name)
            when = dt.datetime.strptime(m[1], "%Y%m%d_%H%M%S").timestamp() if m else (rec or res).stat().st_mtime
            sources = json.dumps((meta.get("cameras") or {}))
            sim = bool(meta.get("simulated") or '"source": "sim' in sources or "trajectory_error" in report)
            calibrated = bool(rec and ((rec / "stereo_params.yml").exists() or (self.calibration.exists() and not sim)))
            out.append({"name": name, "place": m[2] if m else name, "when": when, "simulated": sim,
                        "photos": len(_rows(rec / "poses.csv")) if rec else report.get("frames"),
                        "has_photos": bool(rec), "has_map": bool(res), "can_build": calibrated,
                        "why_not": "" if calibrated else ("Calibration needed" if rec else "The photos of this run are gone")})
        return sorted(out, key=lambda r: -r["when"])

    # ================================================================ floor plan + trust
    def floor(self, name: str) -> dict:
        _, res = self.folders(name)
        if not res:
            raise FileNotFoundError("This run has no finished map yet. Build it first.")
        report = _json(res / "report.json")
        grid_file, place = res / "floorplan_grid.npy", report.get("grid") or {}
        if not grid_file.exists() or not place:
            raise FileNotFoundError("This map has no floor plan. No depth points were found in its photos.")
        grid = np.load(grid_file, allow_pickle=False).astype(np.uint8)
        frames = []
        for r in _rows(res / "frames.csv"):
            parts = {k: _num(r.get(f"part_{k}")) for k in PARTS}
            known = {k: v for k, v in parts.items() if v is not None}
            weak = sorted((k for k, v in known.items() if v < 0.6), key=known.get)[:2]
            frames.append({"idx": int(r["idx"]), "x": _num(r["x_map"]), "y": _num(r["y_map"]), "h": _num(r["h_map"]),
                           "decision": r["decision"], "score": _num(r["score"]), "reasons": r["reasons"],
                           "weak": [PARTS[k] for k in weak]})
        return {"name": name, "nx": grid.shape[0], "ny": grid.shape[1], "cell": place["cell_m"], "origin": place["origin"],
                "grid": base64.b64encode(grid.tobytes()).decode(), "frames": frames,
                "floor": report.get("floor") or {}, "seconds": report.get("seconds"), "points": report.get("points"),
                "counts": {k: report.get(v, 0) for k, v in (("accept", "accepted"), ("downweight", "downweighted"), ("reject", "rejected"))}}

    def shape(self, name: str, kind: str) -> bytes:
        """3D shape for the page: 4-byte header length, JSON header, float32 xyz, uint8 rgb, uint32 triangles."""
        _, res = self.folders(name)
        file = {"cloud": "map_cloud.ply", "trust": "trust_cloud.ply", "mesh": "map_mesh.ply"}.get(kind)
        if not res or not file or not (res / file).exists():
            raise FileNotFoundError("This map has no 3D file.")
        return _shape(str(res / file), (res / file).stat().st_mtime)

    # ================================================================ replay
    def replay(self, name: str) -> dict:
        rec, _ = self.folders(name)
        if not rec:
            raise FileNotFoundError("The photos of this run are gone, so it can not be replayed.")
        frames = [{"idx": int(r["idx"]), "t": _num(r["t_stop"]), "x": _num(r["x_m"]), "y": _num(r["y_m"]),
                   "h": _num(r["heading_deg"]), "cm": _num(r.get("ultrasonic_cm")), "state": r.get("safety", ""),
                   "command": r.get("command", ""), "ok": r.get("move_ok", "1") == "1", "still": r.get("still", "1") == "1",
                   "gap": _num(r.get("gap_ms"))} for r in _rows(rec / "poses.csv")]
        frames = [f for f in frames if f["t"] is not None]
        if not frames:
            raise FileNotFoundError("This run has no photos to replay.")
        track, events, last = [], [], None
        for r in _rows(rec / "telemetry.csv"):
            try:
                t = Telemetry(int(r["esp_ms"]), float(r["distance_cm"]), r["state"], int(r["out_left"]), int(r["out_right"]),
                              False, r["mode"], float(r["x_m"]), float(r["y_m"]), float(r["heading_deg"]),
                              driving=r["driving"] == "1", turning=r["turning"] == "1", move_failed=r["move_failed"] == "1")
                at = float(r["t_esp"])
            except (KeyError, ValueError):
                continue
            events += [{"t": at, "level": lv, "text": tx} for tx, lv, _k, _g in describe_change(last, t)]
            last = t
            track.append([round(at, 2), t.x, t.y, t.heading_deg, t.distance_cm, t.state])
        saved = [{"t": _num(r["t"]), "level": r["level"], "text": r["text"]} for r in _rows(rec / "events.csv")]
        t0 = min([frames[0]["t"]] + [p[0] for p in track[:1]])
        t1 = max([frames[-1]["t"]] + [p[0] for p in track[-1:]])
        return {"name": name, "t0": t0, "t1": t1, "frames": frames, "track": track, "events": saved or events}

    def photo(self, name: str, side: str, idx: int, width: int) -> bytes:
        rec, _ = self.folders(name)
        path = rec / f"{side}_{idx:04d}.png" if rec and side in ("left", "right") else None
        if not path or not path.exists():
            raise FileNotFoundError("photo not found")
        return _photo(str(path), max(160, min(1280, width)))


@lru_cache(maxsize=80)
def _photo(path: str, width: int) -> bytes:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError("photo damaged")
    return cv2.imencode(".jpg", shrink(img, width), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()


@lru_cache(maxsize=3)
def _shape(path: str, _mtime: float) -> bytes:
    xyz, rgb, tri = read_ply(path)
    head = json.dumps({"points": len(xyz), "triangles": len(tri), "lo": xyz.min(0).tolist(), "hi": xyz.max(0).tolist()}).encode()
    head += b" " * (-(len(head) + 4) % 4)
    rgb4 = np.concatenate([rgb, np.full((len(rgb), 1), 255, np.uint8)], 1)
    return len(head).to_bytes(4, "little") + head + xyz.tobytes() + rgb4.tobytes() + tri.tobytes()


TYPES = {"double": "<f8", "float": "<f4", "uchar": "u1", "uint8": "u1", "int": "<i4", "uint": "<u4", "int32": "<i4",
         "uint32": "<u4", "float32": "<f4", "float64": "<f8", "short": "<i2", "ushort": "<u2", "char": "i1"}


def read_ply(path: str):
    """Binary PLY written by Open3D -> (float32 xyz, uint8 rgb, uint32 triangles). Done by hand so the
    server does not have to load Open3D (about 200 MB of memory) just to pass a file on."""
    with open(path, "rb") as f:
        elements, line = [], b""
        while line != b"end_header":
            line = f.readline().strip()
            p = line.decode("ascii", "replace").split()
            if not line and f.tell() > 5000:
                raise ValueError("not a PLY file")
            if p[:1] == ["format"] and p[1] != "binary_little_endian":
                raise ValueError("only binary PLY files are supported")
            if p[:1] == ["element"]:
                elements.append((p[1], int(p[2]), []))
            elif p[:1] == ["property"]:
                elements[-1][2].append(p[1:])
        xyz, rgb, tri = None, None, np.zeros((0, 3), np.uint32)
        for name, count, props in elements:
            if name == "vertex":
                v = np.frombuffer(f.read(count * np.dtype([(p[1], TYPES[p[0]]) for p in props]).itemsize),
                                  np.dtype([(p[1], TYPES[p[0]]) for p in props]))
                xyz = np.stack([v["x"], v["y"], v["z"]], 1).astype(np.float32)
                rgb = np.stack([v["red"], v["green"], v["blue"]], 1).astype(np.uint8) if "red" in v.dtype.names \
                    else np.full((count, 3), 200, np.uint8)
            elif name == "face":
                d = np.dtype([("n", TYPES[props[0][1]]), ("v", TYPES[props[0][2]], (3,))])
                tri = np.frombuffer(f.read(count * d.itemsize), d)["v"].astype(np.uint32)
    if xyz is None or not len(xyz):
        raise ValueError("this 3D file is empty")
    return xyz, rgb, tri
