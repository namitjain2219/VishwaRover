"""Phase 8.7 + 9.2 + 9.3 - the 2D floor map (occupancy grid), frontiers and path planning.

Top view in 5 cm squares:
  BLOCKED (black)  >= 3 map points between 6 cm and 1 m above the floor (things the rover would hit)
  FREE    (white)  floor seen by the cameras, or where the rover itself drove
  UNKNOWN (grey)   never seen
FRONTIER = free square next to unknown: "the edge of what we know" -> where to explore next.
A* = shortest safe path on the grid (blocked squares grown by the rover's half-width first).
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass

import cv2
import numpy as np

UNKNOWN, FREE, BLOCKED = 0, 1, 2


@dataclass
class GridSettings:
    cell_m: float = 0.05
    floor_max_m: float = 0.06      # points below this are floor
    obstacle_max_m: float = 1.0    # points above this can't hit the rover (table tops, ceiling)
    min_points: int = 3
    rover_radius_m: float = 0.17   # half the diagonal of the 4WS chassis footprint, roughly

    @classmethod
    def from_config(cls, cfg: dict) -> "GridSettings":
        c = (cfg.get("mapping", {}) or {}).get("floorplan", {}) or {}
        return cls(**{k: v for k, v in c.items() if k in cls.__dataclass_fields__})


class OccupancyGrid:
    def __init__(self, points: np.ndarray, rover_xy: np.ndarray, s: GridSettings | None = None, margin_m: float = 0.5):
        self.s = s or GridSettings()
        pts = np.asarray(points, float)
        xy = np.vstack([pts[:, :2], np.asarray(rover_xy, float).reshape(-1, 2)])
        self.origin = xy.min(axis=0) - margin_m                  # world (x, y) of cell (0, 0)
        size = np.ceil((xy.max(axis=0) + margin_m - self.origin) / self.s.cell_m).astype(int) + 1
        self.nx, self.ny = int(size[0]), int(size[1])
        self.grid = np.full((self.nx, self.ny), UNKNOWN, np.uint8)  # index [ix, iy]
        z = pts[:, 2]
        floor = pts[z < self.s.floor_max_m]
        obst = pts[(z >= self.s.floor_max_m) & (z <= self.s.obstacle_max_m)]
        self._mark(floor, FREE)
        counts = np.zeros((self.nx, self.ny), np.int32)
        ix, iy = self.cells(obst[:, :2])
        np.add.at(counts, (ix, iy), 1)
        self.grid[counts >= self.s.min_points] = BLOCKED
        r = max(1, int(round(self.s.rover_radius_m / self.s.cell_m)))
        for x, y in np.asarray(rover_xy, float).reshape(-1, 2):   # the rover drove here: free
            cx, cy = self.cells(np.array([[x, y]]))
            self.grid[max(cx[0] - r, 0):cx[0] + r + 1, max(cy[0] - r, 0):cy[0] + r + 1][
                self.grid[max(cx[0] - r, 0):cx[0] + r + 1, max(cy[0] - r, 0):cy[0] + r + 1] == UNKNOWN] = FREE

    # ---------------------------------------------------------------- cells <-> metres
    def cells(self, xy: np.ndarray):
        idx = np.floor((np.asarray(xy, float).reshape(-1, 2) - self.origin) / self.s.cell_m).astype(int)
        return np.clip(idx[:, 0], 0, self.nx - 1), np.clip(idx[:, 1], 0, self.ny - 1)

    def centre(self, ix, iy) -> np.ndarray:
        return self.origin + (np.array([ix, iy], float).T + 0.5) * self.s.cell_m

    def _mark(self, pts, value) -> None:
        if len(pts):
            ix, iy = self.cells(pts[:, :2])
            self.grid[ix, iy] = np.where(self.grid[ix, iy] == BLOCKED, BLOCKED, value)

    def stats(self) -> dict:
        a = self.s.cell_m ** 2
        return {"free_m2": round(float((self.grid == FREE).sum() * a), 2),
                "blocked_m2": round(float((self.grid == BLOCKED).sum() * a), 2),
                "known_m2": round(float((self.grid != UNKNOWN).sum() * a), 2)}

    # ---------------------------------------------------------------- frontiers (9.2)
    def frontiers(self, min_cells: int = 4, min_unknown_m2: float = 0.25) -> list[dict]:
        """Edges between free floor and a BIG unknown area (small grey holes inside the explored
        room are just spots no camera happened to see - not worth driving to)."""
        free = self.grid == FREE
        unknown = (self.grid == UNKNOWN).astype(np.uint8)
        n_u, lab_u, st, _ = cv2.connectedComponentsWithStats(unknown, connectivity=4)
        big = st[:, cv2.CC_STAT_AREA] * self.s.cell_m ** 2 >= min_unknown_m2
        big[0] = False                                       # label 0 = not unknown
        unknown = big[lab_u].astype(np.uint8)
        near_unknown = cv2.dilate(unknown, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8)) > 0
        edge = (free & near_unknown).astype(np.uint8)
        n, labels = cv2.connectedComponents(edge, connectivity=8)
        out = []
        for k in range(1, n):
            ix, iy = np.nonzero(labels == k)
            if len(ix) >= min_cells:
                out.append({"xy": self.centre(ix.mean(), iy.mean()).tolist(), "cells": int(len(ix))})
        return sorted(out, key=lambda f: -f["cells"])

    # ---------------------------------------------------------------- A* path (9.3)
    def safe_mask(self, allow_unknown: bool = False) -> np.ndarray:
        blocked = self.grid == BLOCKED
        if not allow_unknown:
            blocked = blocked | (self.grid == UNKNOWN)
        r = max(1, int(round(self.s.rover_radius_m / self.s.cell_m)))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        grown = cv2.dilate((self.grid == BLOCKED).astype(np.uint8), k) > 0
        return ~(grown | blocked)

    def plan(self, start_xy, goal_xy, allow_unknown: bool = False) -> list | None:
        ok = self.safe_mask(allow_unknown)
        (sx,), (sy,) = self.cells(np.array([start_xy]))
        (gx,), (gy,) = self.cells(np.array([goal_xy]))
        ok[sx, sy] = True                    # we are standing here, so it is free
        if not ok[gx, gy]:
            return None
        steps = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
                 (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        openq = [(0.0, (sx, sy))]
        came, cost = {(sx, sy): None}, {(sx, sy): 0.0}
        done: set = set()
        while openq:
            _, cur = heapq.heappop(openq)
            if cur in done:                  # an older, longer copy of a cell already expanded
                continue
            done.add(cur)
            if cur == (gx, gy):
                path = []
                while cur is not None:
                    path.append(self.centre(*cur).tolist())
                    cur = came[cur]
                return path[::-1]
            for dx, dy, c in steps:
                nx_, ny_ = cur[0] + dx, cur[1] + dy
                if not (0 <= nx_ < self.nx and 0 <= ny_ < self.ny) or not ok[nx_, ny_]:
                    continue
                if dx and dy and not (ok[cur[0] + dx, cur[1]] and ok[cur[0], cur[1] + dy]):
                    continue                 # diagonal would squeeze past a blocked corner
                new = cost[cur] + c
                if new < cost.get((nx_, ny_), 1e18):
                    cost[(nx_, ny_)] = new
                    came[(nx_, ny_)] = cur
                    heapq.heappush(openq, (new + np.hypot(gx - nx_, gy - ny_), (nx_, ny_)))
        return None

    @classmethod
    def from_saved(cls, grid: np.ndarray, origin, s: GridSettings | None = None) -> "OccupancyGrid":
        """Rebuild a grid saved by build_map (floorplan_grid.npy + report.json grid.origin)."""
        g = cls.__new__(cls)
        g.s = s or GridSettings()
        g.grid = np.asarray(grid, np.uint8).copy()
        g.nx, g.ny = g.grid.shape
        g.origin = np.asarray(origin, float)
        return g

    # ---------------------------------------------------------------- picture
    def render(self, path_xy=None, frontiers=None, px_per_cell: int = 6) -> np.ndarray:
        """Floor plan image: x to the right, y (left of the start direction) up, 1 m scale bar."""
        colours = {UNKNOWN: (190, 190, 190), FREE: (255, 255, 255), BLOCKED: (30, 30, 30)}
        img = np.zeros((self.ny, self.nx, 3), np.uint8)
        g = self.grid.T[::-1]                                      # rows = y (top = max y)
        for k, c in colours.items():
            img[g == k] = c
        img = cv2.resize(img, (self.nx * px_per_cell, self.ny * px_per_cell), interpolation=cv2.INTER_NEAREST)

        def px(xy):
            ix = (xy[0] - self.origin[0]) / self.s.cell_m * px_per_cell
            iy = (self.ny - (xy[1] - self.origin[1]) / self.s.cell_m) * px_per_cell
            return int(ix), int(iy)

        if path_xy is not None and len(path_xy) > 1:
            pts = np.array([px(p) for p in path_xy], np.int32)
            cv2.polylines(img, [pts], False, (200, 120, 0), 2, cv2.LINE_AA)
        for f in frontiers or []:
            cv2.circle(img, px(f["xy"]), 6, (0, 140, 255), -1, cv2.LINE_AA)
        cv2.circle(img, px((0.0, 0.0)), 8, (40, 170, 40), -1, cv2.LINE_AA)      # home
        bar = int(1.0 / self.s.cell_m * px_per_cell)
        h = img.shape[0]
        cv2.line(img, (15, h - 18), (15 + bar, h - 18), (0, 0, 200), 3)
        cv2.putText(img, "1 m", (15, h - 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 200), 1, cv2.LINE_AA)
        cv2.putText(img, "green = home   blue = path   orange = frontier", (15, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1, cv2.LINE_AA)
        return img
