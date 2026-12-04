"""Phase 8.9 / 13 - how accurate is the map? Numbers, not "looks OK".

    python -m mapping.evaluate results/run_A results/run_B ...     # comparison table of finished maps

Measures:
  trajectory error  (simulated runs) where the map thinks each photo was vs where it really was,
                    for the wheels-only path and for the final map path
  surface error     (simulated runs) distance from every map point to the TRUE room surfaces
  wall flatness     (any run) RMS of points around the biggest flat surfaces (RANSAC planes)
  size              (any run) extent of the map along its main axes - compare with a tape
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import open3d as o3d

from common.geometry import invert, planar


def _errors(est, true) -> dict:
    est, true = np.asarray(est, float), np.asarray(true, float)
    pos = np.hypot(est[:, 0] - true[:, 0], est[:, 1] - true[:, 1])
    head = np.abs((est[:, 2] - true[:, 2] + 180) % 360 - 180)
    return {"mean_cm": round(float(pos.mean() * 100), 1), "max_cm": round(float(pos.max() * 100), 1),
            "end_cm": round(float(pos[-1] * 100), 1), "mean_deg": round(float(head.mean()), 2),
            "max_deg": round(float(head.max()), 2)}


def trajectory_errors(run, rows, T_rover_cam) -> dict:
    true = [f.true_pose for f in run.frames]
    wheels = [(f.x, f.y, f.heading_deg) for f in run.frames]
    mapped = [planar(r["T"] @ invert(T_rover_cam)) for r in rows]
    tracked = [planar(r.get("T_track", r["T"]) @ invert(T_rover_cam)) for r in rows]
    out = {"map": _errors(mapped, true), "before_loop_closure": _errors(tracked, true)}
    if all(w[0] is not None for w in wheels):
        out["wheels_only"] = _errors(wheels, true)
    return out


def surface_error(points: np.ndarray, room_meta: dict) -> dict:
    """Distance of map points to the true surfaces of a simulated room (cm)."""
    from simworld.room import Box, Room
    room = Room(lo=tuple(room_meta["lo"]), hi=tuple(room_meta["hi"]),
                boxes=[Box(tuple(a), tuple(b)) for a, b in room_meta["boxes"]])
    d = room.distance_to_surface(np.asarray(points, float)) * 100
    return {"median_cm": round(float(np.median(d)), 2), "p90_cm": round(float(np.percentile(d, 90)), 2),
            "within_3cm": round(float((d <= 3).mean()), 3)}


def wall_flatness(pc: o3d.geometry.PointCloud, planes: int = 3, dist: float = 0.03) -> list[dict]:
    """Biggest flat surfaces: how many points, and how far points stray from the plane (RMS cm)."""
    out, rest = [], pc
    for _ in range(planes):
        if len(rest.points) < 500:
            break
        model, idx = rest.segment_plane(distance_threshold=dist, ransac_n=3, num_iterations=500)
        pts = np.asarray(rest.points)[idx]
        n, d0 = np.array(model[:3]), model[3]
        res = (pts @ n + d0) / np.linalg.norm(n)
        out.append({"points": len(idx), "rms_cm": round(float(np.sqrt(np.mean(res ** 2)) * 100), 2),
                    "normal": [round(float(v), 2) for v in n / np.linalg.norm(n)]})
        rest = rest.select_by_index(idx, invert=True)
    return out


def extent(pc: o3d.geometry.PointCloud) -> list[float]:
    """Size of the map (m) along its 3 main axes (oriented bounding box)."""
    if len(pc.points) < 10:
        return []
    return sorted([round(float(v), 2) for v in pc.get_oriented_bounding_box().extent], reverse=True)


def evaluate_folder(folder: Path, run_dir: Path | None = None) -> dict:
    folder = Path(folder)
    rep = json.loads((folder / "report.json").read_text(encoding="utf-8")) if (folder / "report.json").exists() else {}
    pc = o3d.io.read_point_cloud(str(folder / "map_cloud.ply"))
    out = {"folder": folder.name, "engine": rep.get("engine"), "points": len(pc.points),
           "size_m": extent(pc), "flat": wall_flatness(pc), "seconds": rep.get("seconds")}
    meta_path = (Path(run_dir) / "meta.json") if run_dir else None
    if meta_path and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if "room" in meta and len(pc.points):
            out["surface_error"] = surface_error(np.asarray(pc.points), meta["room"])
    if "trajectory_error" in rep:
        out["trajectory_error"] = rep["trajectory_error"]["map"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Accuracy numbers for finished maps (engine comparison)")
    ap.add_argument("results", nargs="+", help="results/<run> folders")
    ap.add_argument("--run", default=None, help="the run folder (for simulated runs: true room)")
    args = ap.parse_args()
    rows = [evaluate_folder(Path(r), args.run) for r in args.results]
    print(f"{'map':<34}{'engine':<9}{'points':>8}  {'size (m)':<18}{'flat rms cm':<14}{'surface err cm':<16}{'s':>6}")
    for r in rows:
        flat = ",".join(str(p["rms_cm"]) for p in r["flat"][:2])
        se = r.get("surface_error", {}).get("median_cm", "-")
        print(f"{r['folder'][:33]:<34}{str(r['engine']):<9}{r['points']:>8}  {str(r['size_m']):<18}{flat:<14}{str(se):<16}{str(r['seconds']):>6}")


if __name__ == "__main__":
    main()
