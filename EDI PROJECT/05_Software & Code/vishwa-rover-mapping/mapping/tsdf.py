"""Phase 8.6 - TSDF fusion: many noisy depth pictures -> one smooth 3D surface.

The room is split into tiny cubes (voxels, 2 cm). Each depth picture lets every cube it looks at
"vote" with its signed distance to the surface seen along that pixel:
    + in front of the surface (free air)   0 on the surface   - just behind it
Votes are clipped to +-1 truncation distance (8 cm) and AVERAGED over all pictures, so noise
cancels and a single wrong reading is outvoted (Curless & Levoy, SIGGRAPH 1996).
The surface is where the average crosses zero.

Written with plain NumPy (not Open3D's TSDF classes): easy to read, and the Open3D 0.20 Windows
build returns empty surfaces from its own TSDF classes (checked on this laptop).

Trust: "accept" frames give all their depth; "downweight" frames only their near part (<= 2 m),
because stereo error grows with distance squared - the near part is the part worth believing.
"""
from __future__ import annotations

import numpy as np
import open3d as o3d

from common.geometry import invert, transform

MAX_VOXELS = 60_000_000          # 20 B/voxel (tsdf + weight + rgb float32) -> ~1.2 GB; voxel grows past it


class Fusion:
    def __init__(self, P: np.ndarray, width: int, height: int, lo, hi, voxel_m: float = 0.02,
                 trunc_m: float = 0.08, max_depth_m: float = 4.0, downweight_depth_m: float = 2.0,
                 max_voxels: int = MAX_VOXELS):
        self.fx, self.fy, self.cx, self.cy = P[0, 0], P[1, 1], P[0, 2], P[1, 2]
        self.w, self.h = width, height
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        vol = float(np.prod(hi - lo))
        self.voxel = max(voxel_m, (vol / max(1, int(max_voxels))) ** (1 / 3))
        self.trunc = max(trunc_m, 3 * self.voxel)
        self.lo = lo
        self.n = np.maximum(np.ceil((hi - lo) / self.voxel).astype(int), 2)
        self.tsdf = np.ones(tuple(self.n), np.float32)
        self.weight = np.zeros(tuple(self.n), np.float32)
        self.color = np.zeros(tuple(self.n) + (3,), np.float32)
        self.max_depth, self.downweight_depth = max_depth_m, downweight_depth_m
        self.frames = 0

    def _frustum_box(self, T_world_cam: np.ndarray, far: float):
        """Index range of voxels the camera can possibly see (saves a lot of work)."""
        corners = np.array([[(u - self.cx) / self.fx * far, (v - self.cy) / self.fy * far, far]
                            for u in (0, self.w) for v in (0, self.h)] + [[0, 0, 0]])
        pts = transform(T_world_cam, corners)
        a = np.floor((pts.min(0) - self.trunc - self.lo) / self.voxel).astype(int)
        b = np.ceil((pts.max(0) + self.trunc - self.lo) / self.voxel).astype(int)
        return np.clip(a, 0, self.n), np.clip(b, 0, self.n)

    def add(self, bgr: np.ndarray, depth_m: np.ndarray, T_world_cam: np.ndarray, decision: str = "accept") -> None:
        if decision == "reject":
            return
        limit = self.max_depth if decision == "accept" else self.downweight_depth
        a, b = self._frustum_box(T_world_cam, limit)
        if np.any(b <= a):
            return
        ii, jj, kk = np.meshgrid(*[np.arange(a[d], b[d]) for d in range(3)], indexing="ij")
        idx = np.stack([ii.ravel(), jj.ravel(), kk.ravel()], 1)
        centres = self.lo + (idx + 0.5) * self.voxel
        pc = transform(invert(T_world_cam), centres)                  # voxel centres in the camera frame
        z = pc[:, 2]
        front = z > 0.05
        u = np.full(len(z), -1, int)
        v = np.full(len(z), -1, int)
        u[front] = np.round(pc[front, 0] / z[front] * self.fx + self.cx).astype(int)
        v[front] = np.round(pc[front, 1] / z[front] * self.fy + self.cy).astype(int)
        ok = front & (u >= 0) & (u < self.w) & (v >= 0) & (v < self.h)
        d = np.full(len(z), np.nan, np.float32)
        d[ok] = depth_m[v[ok], u[ok]]
        ok &= np.isfinite(d) & (d > 0) & (d <= limit)
        sdf = d - z                                                   # + = voxel in front of the surface
        ok &= sdf >= -self.trunc                                      # far behind: we know nothing
        if not ok.any():
            return
        idx, sdf, u, v = idx[ok], np.minimum(1.0, sdf[ok] / self.trunc), u[ok], v[ok]
        t = tuple(idx.T)
        w_old = self.weight[t]
        w_new = w_old + 1.0
        self.tsdf[t] = (self.tsdf[t] * w_old + sdf) / w_new
        rgb = bgr[v, u, ::-1].astype(np.float32) / 255.0
        self.color[t] = (self.color[t] * w_old[:, None] + rgb) / w_new[:, None]
        self.weight[t] = w_new
        self.frames += 1

    # ---------------------------------------------------------------- surfaces
    def cloud(self, min_weight: float = 1.0) -> o3d.geometry.PointCloud:
        """Points where the average vote crosses zero between two neighbouring voxels,
        placed by linear interpolation; normal = direction the vote increases (towards free air)."""
        seen = self.weight >= min_weight
        grad = np.stack(np.gradient(self.tsdf), -1)
        pts, cols, nrm = [], [], []
        for axis in range(3):
            sl_a = [slice(None)] * 3
            sl_b = [slice(None)] * 3
            sl_a[axis], sl_b[axis] = slice(0, -1), slice(1, None)
            ta, tb = self.tsdf[tuple(sl_a)], self.tsdf[tuple(sl_b)]
            m = seen[tuple(sl_a)] & seen[tuple(sl_b)] & (np.sign(ta) != np.sign(tb)) \
                & (np.abs(ta) < 1) & (np.abs(tb) < 1)
            ia = np.argwhere(m)
            if not len(ia):
                continue
            fa, fb = ta[m], tb[m]
            frac = fa / (fa - fb)
            p = self.lo + (ia + 0.5) * self.voxel
            p[:, axis] += frac * self.voxel
            ib = ia.copy()
            ib[:, axis] += 1
            ca, cb = self.color[tuple(ia.T)], self.color[tuple(ib.T)]
            pts.append(p)
            cols.append(ca + (cb - ca) * frac[:, None])
            nrm.append(grad[tuple(ia.T)])
        out = o3d.geometry.PointCloud()
        if pts:
            n = np.vstack(nrm)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            out.points = o3d.utility.Vector3dVector(np.vstack(pts))
            out.colors = o3d.utility.Vector3dVector(np.clip(np.vstack(cols), 0, 1))
            out.normals = o3d.utility.Vector3dVector(n)
        return out

    def mesh(self, cloud: o3d.geometry.PointCloud | None = None, depth: int = 9) -> o3d.geometry.TriangleMesh:
        """Watertight-ish surface from the fused points (Poisson reconstruction), trimmed where
        there was little data, so it doesn't invent walls nobody looked at."""
        pc = cloud if cloud is not None else self.cloud()
        if len(pc.points) < 100:
            return o3d.geometry.TriangleMesh()
        with o3d.utility.VerbosityContextManager(o3d.utility.VerbosityLevel.Error):
            m, dens = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(pc, depth=depth)
        dens = np.asarray(dens)
        m.remove_vertices_by_mask(dens < np.quantile(dens, 0.05))
        m = m.crop(pc.get_axis_aligned_bounding_box())
        m.compute_vertex_normals()
        return m
