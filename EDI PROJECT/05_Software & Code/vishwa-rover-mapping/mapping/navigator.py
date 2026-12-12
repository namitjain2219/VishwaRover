"""Phase 9.2 + 9.3 - from the floor plan to rover moves.

floorplan.py can already find frontiers and an A* path on the 5 cm grid. This file turns that
path into the commands the ESP32 already understands, so map-based exploring and map-based
return home use the SAME moves as stop-and-shoot mapping:

    PT <deg>   turn on the spot by <deg>  (+ = left)        firmware turn.h
    PD <cm>    drive straight exactly <cm> (gyro-held)      firmware straight.h

  1 path       A* on the grid (blocked cells grown by the rover's half-width)
  2 waypoints  keep only the corners: from each kept point jump to the FARTHEST later point
               that can be reached in a straight line over safe cells (line of sight)
  3 moves      for each straight piece: turn to face it, then drive it in short steps
               (max_step_cm) so the rover stops often - safe, and each stop can be a photo

The ESP32 still has the last word on every move: ultrasonic stop, tilt stop, watchdog, geofence.
If the laptop link drops mid-plan, the ESP32 falls back to its own breadcrumb return home.

    python -m mapping.navigator results/<run>            # plan home from the end of a mapped run
    python -m mapping.navigator results/<run> --frontier # plan to the nearest unexplored edge
    python -m mapping.navigator results/<run> --from-frame 12   # plan home from frame 12's pose

Status: logic tested on synthetic grids (tests/test_navigator.py) and on simulated maps.
Not yet run on the real rover: the live explorer still uses the spin-scan (sensors/auto_explore.py).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from mapping.floorplan import GridSettings, OccupancyGrid


def wrap180(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


@dataclass
class Move:
    kind: str          # "turn" or "drive"
    value: float       # degrees (+ = left) or centimetres (+ = forward)

    @property
    def command(self) -> str:
        """Text for RoverLink.send(): explorer commands, accepted only in EXPLORE mode."""
        return f"PT {self.value:.0f}" if self.kind == "turn" else f"PD {self.value:.0f}"


@dataclass
class Plan:
    path: list            # raw A* cell centres [[x, y], ...]
    waypoints: list       # simplified corners, first = start, last = goal
    moves: list           # Move objects, in order
    length_m: float       # along the waypoints

    def commands(self) -> list[str]:
        return [m.command for m in self.moves]


def line_is_safe(ok: np.ndarray, grid: OccupancyGrid, a, b) -> bool:
    """True if every grid cell on the straight line a -> b is safe (sampled every half cell)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(2, int(np.ceil(np.linalg.norm(b - a) / (grid.s.cell_m / 2))) + 1)
    pts = a + (b - a) * np.linspace(0, 1, n)[:, None]
    ix, iy = grid.cells(pts)
    return bool(ok[ix, iy].all())


def simplify(path: list, grid: OccupancyGrid, ok: np.ndarray) -> list:
    """Keep only the corners of an A* path (greedy line of sight)."""
    if len(path) <= 2:
        return [list(p) for p in path]
    out, i = [list(path[0])], 0
    while i < len(path) - 1:
        j = len(path) - 1
        while j > i + 1 and not line_is_safe(ok, grid, path[i], path[j]):
            j -= 1
        out.append(list(path[j]))
        i = j
    return out


def to_moves(start_xy, heading_deg: float, waypoints: list, max_step_cm: float = 50.0,
             min_turn_deg: float = 3.0, min_drive_cm: float = 2.0) -> list[Move]:
    """Turn-then-drive moves that follow the waypoints from a starting pose."""
    moves, h = [], float(heading_deg)
    cur = np.asarray(start_xy, float)
    for wp in waypoints[1:]:
        wp = np.asarray(wp, float)
        d = wp - cur
        dist_cm = float(np.hypot(*d) * 100)
        if dist_cm < min_drive_cm:
            continue
        turn = wrap180(math.degrees(math.atan2(d[1], d[0])) - h)
        if abs(turn) >= min_turn_deg:
            moves.append(Move("turn", round(turn)))
            h = wrap180(h + round(turn))
        steps = max(1, math.ceil(dist_cm / max_step_cm))
        for k in range(steps):                   # equal short steps, e.g. 130 cm -> 3 x 43 cm
            moves.append(Move("drive", round(dist_cm / steps)))
        cur = wp
    return moves


def plan_route(grid: OccupancyGrid, start_xy, heading_deg: float, goal_xy,
               allow_unknown: bool = False, max_step_cm: float = 50.0) -> Plan | None:
    """A* + simplify + moves. None if the goal can't be reached over known-safe floor."""
    path = grid.plan(start_xy, goal_xy, allow_unknown=allow_unknown)
    if path is None:
        return None
    ok = grid.safe_mask(allow_unknown)
    ix, iy = grid.cells(np.array([start_xy]))
    ok[ix[0], iy[0]] = True
    path[0] = list(map(float, start_xy))         # start exactly where the rover is ...
    path[-1] = list(map(float, goal_xy))         # ... and end on the goal, not its cell centre
    wps = simplify(path, grid, ok)
    length = float(sum(np.hypot(*(np.subtract(b, a))) for a, b in zip(wps, wps[1:])))
    return Plan(path, wps, to_moves(start_xy, heading_deg, wps, max_step_cm), length)


def plan_home(grid: OccupancyGrid, start_xy, heading_deg: float, home_xy=(0.0, 0.0), **kw) -> Plan | None:
    """Map-based return home (Phase 9.3). Falls back to allowing unknown cells if needed."""
    return (plan_route(grid, start_xy, heading_deg, home_xy, **kw)
            or plan_route(grid, start_xy, heading_deg, home_xy, allow_unknown=True, **kw))


def nearest_frontier(grid: OccupancyGrid, start_xy, heading_deg: float, **kw) -> tuple[dict, Plan] | None:
    """Phase 9.2: the frontier with the SHORTEST reachable path (not just the nearest in a line)."""
    best = None
    for f in grid.frontiers():
        p = plan_route(grid, start_xy, heading_deg, f["xy"], **kw)
        if p is not None and (best is None or p.length_m < best[1].length_m):
            best = (f, p)
    return best


# ---------------------------------------------------------------------------- command line
def _pose_at(folder: Path, frame: int | None = None) -> tuple[float, float, float]:
    """Map pose of one frame of a built run (default: the last one)."""
    with open(folder / "frames.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    r = rows[-1] if frame is None else next(r for r in rows if int(r["idx"]) == frame)
    return float(r["x_map"]), float(r["y_map"]), float(r["h_map"])


def load_grid(folder: Path, cfg: dict | None = None) -> OccupancyGrid:
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    s = GridSettings.from_config(cfg or {})
    s.cell_m = float(report["grid"]["cell_m"])
    return OccupancyGrid.from_saved(np.load(folder / "floorplan_grid.npy"), report["grid"]["origin"], s)


def main() -> None:
    import cv2
    from common.config import load_config

    ap = argparse.ArgumentParser(description="Plan a map-based route (home, or nearest frontier)")
    ap.add_argument("folder", help="results/<run> folder written by mapping.build_map")
    ap.add_argument("--frontier", action="store_true", help="plan to the nearest unexplored edge instead of home")
    ap.add_argument("--step-cm", type=float, default=50.0)
    ap.add_argument("--from-frame", type=int, default=None, help="start from this frame's pose (default: last)")
    args = ap.parse_args()
    folder = Path(args.folder)
    grid = load_grid(folder, load_config())
    x, y, h = _pose_at(folder, args.from_frame)
    if args.frontier:
        found = nearest_frontier(grid, (x, y), h, max_step_cm=args.step_cm)
        plan = found[1] if found else None
        goal = "nearest frontier"
    else:
        plan, goal = plan_home(grid, (x, y), h, max_step_cm=args.step_cm), "home"
    print(f"rover at x {x:+.2f} y {y:+.2f} heading {h:+.0f} deg -> {goal}")
    if plan is None:
        print("no safe path found (the ESP32 breadcrumb return stays the fallback)")
        return
    print(f"path {plan.length_m:.2f} m, {len(plan.waypoints) - 1} straight piece(s), {len(plan.moves)} moves:")
    print("  " + "  ".join(plan.commands()))
    img = grid.render(plan.waypoints, grid.frontiers())
    out = folder / ("route_frontier.png" if args.frontier else "route_home.png")
    cv2.imwrite(str(out), img)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
