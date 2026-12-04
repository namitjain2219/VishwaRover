"""Phase 7.2 + 12.1 + 12.2 - look at a finished map, and measure it like a tape.

    python -m mapping.view_map results/<run>                 # 3D mesh
    python -m mapping.view_map results/<run> --trust         # green / yellow / red = trust filter
    python -m mapping.view_map results/<run> --measure       # SHIFT + click points, then Q:
                                                             # distance between each pair is printed
Mouse: drag = turn, scroll = zoom, SHIFT+drag = move.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import open3d as o3d


def distances(points: np.ndarray) -> list[float]:
    """Distance (m) between point 1-2, 3-4, ... (pairs of clicks)."""
    p = np.asarray(points, float)
    return [float(np.linalg.norm(p[i + 1] - p[i])) for i in range(0, len(p) - 1, 2)]


def view(folder: Path, report: dict | None = None, trust: bool = False) -> None:
    folder = Path(folder)
    if trust:
        geo = o3d.io.read_point_cloud(str(folder / "trust_cloud.ply"))
    else:
        geo = o3d.io.read_triangle_mesh(str(folder / "map_mesh.ply"))
        if len(geo.triangles) == 0:
            geo = o3d.io.read_point_cloud(str(folder / "map_cloud.ply"))
    axes = o3d.geometry.TriangleMesh.create_coordinate_frame(size=0.3)      # home spot: red = forward
    o3d.visualization.draw_geometries([geo, axes], window_name=f"Vishwa Rover map - {folder.name}")


def measure(folder: Path) -> list[float]:
    pc = o3d.io.read_point_cloud(str(Path(folder) / "map_cloud.ply"))
    vis = o3d.visualization.VisualizerWithEditing()
    vis.create_window(window_name="SHIFT+click two points per measurement, then press Q")
    vis.add_geometry(pc)
    vis.run()
    vis.destroy_window()
    picked = np.asarray(pc.points)[vis.get_picked_points()]
    d = distances(picked)
    for i, v in enumerate(d, 1):
        print(f"measurement {i}: {v * 100:.1f} cm")
    if len(picked) % 2:
        print("(last point had no partner - click points in pairs)")
    return d


def main() -> None:
    ap = argparse.ArgumentParser(description="View / measure a finished map")
    ap.add_argument("folder")
    ap.add_argument("--trust", action="store_true")
    ap.add_argument("--measure", action="store_true")
    args = ap.parse_args()
    if args.measure:
        measure(Path(args.folder))
    else:
        view(Path(args.folder), trust=args.trust)


if __name__ == "__main__":
    main()
