"""Phase 8.10 - ONE command: recorded run folder -> 3D map + floor plan + trust report.

    python -m mapping.build_map <run folder>                    # our own pipeline (Open3D)
    python -m mapping.build_map <run folder> --engine rtabmap   # RTAB-Map (Path R)
    python -m mapping.build_map <run folder> --view             # open the 3D map at the end

Our pipeline, for every stop-and-shoot frame:
  1 depth        rectify -> SGBM -> filters                         (depth/stereo_depth.py)
  2 cloud        depth -> 3D points, cleaned                         (cloud.py)
  3 first guess  wheel+gyro step, cross-checked by visual odometry   (visual_odometry.py)
  4 fine fit     ICP of the new cloud onto the last few frames       (icp.py)
  5 trust        accept / downweight / reject                        (trust.py)
  6 loop check   back at an old keyframe? -> extra link              (loop_closure.py)
then: pose graph straightens the path -> TSDF fusion with the final poses (tsdf.py)
      -> mesh + cloud + trust-coloured cloud + floor plan + frontiers (floorplan.py)

OUTPUT  results/<run name>/
  map_mesh.ply  map_cloud.ply  trust_cloud.ply  floorplan.png
  frames.csv    one row per frame: poses, trust score + parts, ICP numbers, why rejected
  report.json   summary (frames kept, loop closures, area, timings, accuracy if simulated)
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import numpy as np
import open3d as o3d

from common.config import load_config, project_dir
from common.geometry import (camera_world_pose, invert, planar, pose_difference, rectified_to_camera, rover_pose,
                             transform)
from depth.stereo_depth import DepthSettings, StereoDepth
from depth.ultrasonic_check import compare, stereo_ahead_cm
from mapping import cloud as clouds
from mapping.floorplan import GridSettings, OccupancyGrid
from mapping.icp import flatten, refine
from mapping.loop_closure import (KeyframeSelector, LoopSettings, candidates, edge_transform, information,
                                  optimise)
from mapping.run_loader import camera_mount, load_calibration, load_run
from mapping.trust import TRUST_COLOURS, TrustFilter, TrustInputs
from mapping.tsdf import Fusion
from mapping.visual_odometry import VisualOdometry


class MapBuilder:
    def __init__(self, run, cfg: dict, log=print):
        self.run, self.cfg, self.log = run, cfg, log
        m = cfg.get("mapping", {}) or {}
        self.m = m
        self.calib = load_calibration(run, cfg)
        self.depth = StereoDepth(self.calib, DepthSettings.from_config(cfg))
        self.mount = camera_mount(run, cfg)
        self.T_rover_cam = self.mount.rover_to_camera() @ rectified_to_camera(self.calib.R1)
        self.vo = VisualOdometry()
        self.trust = TrustFilter(cfg)
        self.loop = LoopSettings.from_config(cfg)
        self.voxel = float(m.get("voxel_m", 0.02))
        self.local_frames = int(m.get("icp_local_frames", 5))
        self.us = m.get("ultrasonic", {}) or {}
        # ICP may only nudge the guess: a bigger "correction" is usually ICP sliding along a
        # flat floor/wall, not a real fix (measured on simulated runs)
        self.icp_jump = (float(m.get("icp_max_move_m", 0.08)), float(m.get("icp_max_turn_deg", 5.0)))

    # ------------------------------------------------------------------ helpers
    def odo_pose(self, f) -> np.ndarray | None:
        return rover_pose(f.x, f.y, f.heading_deg) @ self.T_rover_cam if f.has_pose else None

    def _local_map(self, rows) -> o3d.geometry.PointCloud:
        pc = o3d.geometry.PointCloud()
        for r in rows[-self.local_frames:]:
            pc += clouds.to_world(r["cloud"], r["T"])
        pc = pc.voxel_down_sample(self.voxel)
        return clouds.with_normals(pc, self.voxel * 3)

    def _pick_guess(self, prev, cur_feat, f, T_odo, T_odo_prev):
        """Step guess: visual odometry if it is good and agrees with the wheels, else the wheels."""
        d_odo = invert(T_odo_prev) @ T_odo if (T_odo is not None and T_odo_prev is not None) else None
        vo = self.vo.motion(prev["features"], prev["depth"], cur_feat, self.calib.P1)
        d_vo = self._flat_step(vo.T_prev_cur) if vo.T_prev_cur is not None else None
        source = "none"
        step = np.eye(4)
        if d_vo is not None and d_odo is not None:
            m_, deg = pose_difference(d_vo, d_odo)
            step, source = (d_vo, "vo") if (m_ < 0.15 and deg < 10) else (d_odo, "wheels")
        elif d_odo is not None:
            step, source = d_odo, "wheels"
        elif d_vo is not None:
            step, source = d_vo, "vo"
        return prev["T"] @ step, source, vo.inliers, d_odo

    def _flat_step(self, T_prev_cur: np.ndarray) -> np.ndarray:
        """A camera step, with the rover kept on the floor (no tilt, no height change)."""
        R = self.T_rover_cam
        rover_step = R @ T_prev_cur @ invert(R)
        return invert(R) @ rover_pose(*planar(rover_step)) @ R

    # ------------------------------------------------------------------ pass 1: poses + trust
    def track(self) -> list[dict]:
        rows, kf_sel, keyframes = [], KeyframeSelector(self.loop), []
        odo_edges, loop_edges = [], []
        T_odo_prev = None
        for f in self.run.frames:
            t0 = time.perf_counter()
            left, right = self.run.images(f)
            d = self.depth.compute(left, right)
            pc = clouds.frame_cloud(self.depth, d, self.voxel)
            clouds.with_normals(pc, self.voxel * 3)
            feat = self.vo.features(d.left_rect)
            T_odo = self.odo_pose(f)
            row = {"frame": f, "cloud": pc, "features": feat, "depth": d.depth, "valid": d.valid_fraction,
                   "T_odo": T_odo, "vo_inliers": None, "source": "start", "icp": None, "loop": None}
            if not rows:
                T = T_odo if T_odo is not None else self.T_rover_cam.copy()
                row.update(T=T, placed=True)
            else:
                guess, source, inl, d_odo = self._pick_guess(rows[-1], feat, f, T_odo, T_odo_prev)
                target = self._local_map([r for r in rows if r["decision"] != "reject"] or rows[-1:])
                icp = refine(pc, target, guess, self.T_rover_cam, max_jump=self.icp_jump)
                row.update(T=icp.T, vo_inliers=inl, source=source, icp=icp, placed=source != "none" or icp.used)
                row["agree"] = pose_difference(invert(rows[-1]["T"]) @ icp.T, d_odo) if d_odo is not None else (None, None)
                odo_edges.append((len(rows) - 1, len(rows), edge_transform(rows[-1]["T"], icp.T),
                                  information(rows[-1]["cloud"], pc, edge_transform(rows[-1]["T"], icp.T))))
            T_odo_prev = T_odo
            # ultrasonic cross-check, in the rover frame
            pts, _ = self.depth.points(d, step=4)
            us = compare(stereo_ahead_cm(transform(self.T_rover_cam, pts), float(self.us.get("forward_m", 0.12)),
                                         float(self.us.get("height_m", 0.10))), f.ultrasonic_cm)
            row["ultra"] = us
            icp = row["icp"]
            agree = row.get("agree", (None, None))
            row["trust"] = self.trust.score(TrustInputs(
                still=f.still, pose_stable=f.pose_stable, valid=row["valid"], sharpness=f.sharpness or None,
                fitness=icp.fitness if icp else None, rmse_m=icp.rmse if icp else None,
                agree_m=agree[0], agree_deg=agree[1], ultra_diff_cm=us["diff_cm"], placed=row["placed"]))
            row["decision"] = row["trust"].decision
            # loop closure
            i = len(rows)
            # the last photo is always checked: runs usually end at the start, and a last turn of 29.9
            # instead of 30 degrees must not decide whether that is noticed
            if row["decision"] != "reject" and (kf_sel(row["T"]) or f is self.run.frames[-1]):
                poses = [r["T"] for r in rows] + [row["T"]]
                for j in candidates(i, poses, keyframes, self.loop):
                    if len(self.vo.match(rows[j]["features"], feat)) < self.loop.min_matches:
                        continue
                    target = clouds.with_normals(clouds.to_world(rows[j]["cloud"], rows[j]["T"]), self.voxel * 3)
                    lc = refine(pc, target, row["T"], self.T_rover_cam, max_jump=(0.6, 25.0))
                    if lc.used and lc.fitness >= self.loop.min_fitness and lc.rmse <= self.loop.max_rmse_m:
                        rel = invert(rows[j]["T"]) @ lc.T          # camera i -> camera j
                        loop_edges.append((i, j, rel, information(pc, rows[j]["cloud"], rel)))
                        row["loop"] = j
                        break
                keyframes.append(i)
            row["ms"] = (time.perf_counter() - t0) * 1000
            rows.append(row)
            x, y, h = planar(row["T"] @ invert(self.T_rover_cam))
            tr = row["trust"]
            self.log(f"  [{f.idx:04d}] {row['source']:<6} x {x:+.2f} y {y:+.2f} h {h:+6.1f}  "
                     f"depth {row['valid']:.0%}  trust {tr.score:.2f} {tr.decision:<10}"
                     f"{' loop->' + str(row['loop']) if row['loop'] is not None else ''}"
                     f"{'  (' + '; '.join(tr.reasons) + ')' if tr.reasons else ''}")
        self.odo_edges, self.loop_edges = odo_edges, loop_edges
        return rows

    # ------------------------------------------------------------------ pass 2: straighten + fuse
    def straighten(self, rows) -> None:
        for r in rows:
            r["T_track"] = r["T"]
        if not self.loop_edges:
            return
        opt = optimise([r["T"] for r in rows], self.odo_edges, self.loop_edges)
        for r, T in zip(rows, opt):
            r["T"] = flatten(T, self.T_rover_cam)
        self.log(f"pose graph: {len(self.loop_edges)} loop closure(s) -> path straightened")

    def fuse(self, rows, out: Path) -> dict:
        kept = [r for r in rows if r["decision"] != "reject"] or rows
        world = np.vstack([clouds.points_of(r["cloud"], r["T"]) for r in kept])
        fusion = Fusion(self.calib.P1, *self.calib.out_size,
                        world.min(0) - 0.2, world.max(0) + 0.2, voxel_m=self.voxel,
                        trunc_m=4 * self.voxel, max_depth_m=self.depth.s.max_depth_m,
                        downweight_depth_m=float(self.m.get("downweight_depth_m", 2.0)),
                        max_voxels=int(self.m.get("tsdf_max_voxels", 60_000_000)))
        trust_pc = o3d.geometry.PointCloud()
        for r in rows:
            if r["decision"] == "reject":
                continue
            left, right = self.run.images(r["frame"])
            left_rect, _ = self.calib.rectify(left, right)   # cheap remap; depth reused from pass 1
            if left_rect.ndim == 2:
                left_rect = cv2.cvtColor(left_rect, cv2.COLOR_GRAY2BGR)
            fusion.add(left_rect, r["depth"], r["T"], r["decision"])
            pc = clouds.to_world(o3d.geometry.PointCloud(r["cloud"]), r["T"])
            pc.paint_uniform_color(TRUST_COLOURS[r["decision"]])
            trust_pc += pc
        for r in rows:                                   # rejected frames shown in red, for the report
            if r["decision"] == "reject":
                pc = clouds.to_world(o3d.geometry.PointCloud(r["cloud"]), r["T"]).voxel_down_sample(self.voxel * 2)
                pc.paint_uniform_color(TRUST_COLOURS["reject"])
                trust_pc += pc
        cloud = fusion.cloud()
        mesh = fusion.mesh(cloud)
        o3d.io.write_triangle_mesh(str(out / "map_mesh.ply"), mesh)
        o3d.io.write_point_cloud(str(out / "map_cloud.ply"), cloud)
        o3d.io.write_point_cloud(str(out / "trust_cloud.ply"), trust_pc.voxel_down_sample(self.voxel))
        # floor plan from the fused cloud + where the rover drove
        # only poses we trust may clear cells to "free" (a wrong pose could erase a real obstacle)
        good = [r for r in rows if r.get("placed", True) and r["decision"] != "reject"] or rows[:1]
        path = np.array([planar(r["T"] @ invert(self.T_rover_cam))[:2] for r in good])
        pts = np.asarray(cloud.points)
        if len(pts) == 0:
            return {"fused_frames": fusion.frames, "points": 0}
        grid = OccupancyGrid(pts, path, GridSettings.from_config(self.cfg))
        fr = grid.frontiers()
        cv2.imwrite(str(out / "floorplan.png"), grid.render(path, fr))
        np.save(out / "floorplan_grid.npy", grid.grid)
        return {"fused_frames": fusion.frames, "points": len(pts), "triangles": len(mesh.triangles),
                "floor": grid.stats(), "frontiers": fr[:10],
                "grid": {"origin": grid.origin.tolist(), "cell_m": grid.s.cell_m}}

    # ------------------------------------------------------------------ everything
    def build(self, out: Path) -> dict:
        t0 = time.time()
        out.mkdir(parents=True, exist_ok=True)
        self.log(f"building map of {self.run.name}: {len(self.run.frames)} frames, "
                 f"baseline {self.calib.baseline_m * 100:.1f} cm, focal {self.calib.focal_px:.0f} px")
        rows = self.track()
        self.straighten(rows)
        fused = self.fuse(rows, out)
        self.write_frames(rows, out)
        dec = [r["decision"] for r in rows]
        report = {"run": self.run.name, "engine": "open3d", "folder": str(out), "frames": len(rows),
                  "accepted": dec.count("accept"), "downweighted": dec.count("downweight"),
                  "rejected": dec.count("reject"), "loop_closures": len(self.loop_edges),
                  "seconds": round(time.time() - t0, 1),
                  "ms_per_frame": round(float(np.mean([r["ms"] for r in rows])), 0), **fused}
        if self.run.has_truth:
            from mapping.evaluate import trajectory_errors
            report["trajectory_error"] = trajectory_errors(self.run, rows, self.T_rover_cam)
        (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    def write_frames(self, rows, out: Path) -> None:
        cols = ["idx", "step", "decision", "score", "reasons", "source", "x_wheels", "y_wheels", "h_wheels",
                "x_map", "y_map", "h_map", "valid", "icp_fitness", "icp_rmse_cm", "vo_inliers", "loop_with",
                "stereo_ahead_cm", "ultrasonic_cm", "ultra_diff_cm"] + [f"part_{k}" for k in
                                                                       ("valid", "fitness", "rmse", "agree", "sharp", "ultra")]
        with open(out / "frames.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols)
            w.writeheader()
            for r in rows:
                f, tr, icp, us = r["frame"], r["trust"], r["icp"], r["ultra"]
                xm, ym, hm = planar(r["T"] @ invert(self.T_rover_cam))
                row = {"idx": f.idx, "step": f.step, "decision": tr.decision, "score": tr.score,
                       "reasons": "; ".join(tr.reasons), "source": r["source"],
                       "x_wheels": f.x, "y_wheels": f.y, "h_wheels": f.heading_deg,
                       "x_map": round(xm, 4), "y_map": round(ym, 4), "h_map": round(hm, 2),
                       "valid": round(r["valid"], 3),
                       "icp_fitness": round(icp.fitness, 3) if icp else "",
                       "icp_rmse_cm": round(icp.rmse * 100, 2) if icp and np.isfinite(icp.rmse) else "",
                       "vo_inliers": r["vo_inliers"] if r["vo_inliers"] is not None else "",
                       "loop_with": r["loop"] if r["loop"] is not None else "",
                       "stereo_ahead_cm": us["stereo_cm"], "ultrasonic_cm": us["ultrasonic_cm"],
                       "ultra_diff_cm": us["diff_cm"]}
                row.update({f"part_{k}": v for k, v in tr.parts.items()})
                w.writerow(row)


def build(run_dir, engine: str | None = None, out_dir=None, cfg: dict | None = None, log=print) -> dict:
    cfg = cfg or load_config()
    run = load_run(run_dir)
    engine = engine or (cfg.get("mapping", {}) or {}).get("engine", "open3d")
    out = Path(out_dir) if out_dir else project_dir(cfg.get("paths", {}).get("results_dir", "results")) / run.name
    if engine == "rtabmap":
        from mapping.rtabmap_run import build_with_rtabmap
        return build_with_rtabmap(run, cfg, out, log=log)
    return MapBuilder(run, cfg, log).build(out)


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the 3D map + floor plan of a recorded run")
    ap.add_argument("run", help="run folder (from record_run.py or simworld.make_run)")
    ap.add_argument("--engine", choices=["open3d", "rtabmap"], default=None, help="default: config.yaml mapping.engine")
    ap.add_argument("--out", default=None)
    ap.add_argument("--view", action="store_true", help="open the 3D map when done")
    args = ap.parse_args()
    report = build(args.run, args.engine, args.out)
    print("\n===== map report =====")
    for k, v in report.items():
        print(f"{k:>18}: {v}")
    if args.view:
        from mapping.view_map import view
        view(Path(report["folder"]) if "folder" in report else Path(args.out or ""), report)


if __name__ == "__main__":
    main()
