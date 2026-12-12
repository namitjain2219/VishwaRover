"""Proposed conceptual 3D model of Vishwa Rover V1 + a tiny z-buffer renderer (NumPy only).

Dimensions (mm) come from the repository: 180 x 180 mm wheel square and 65 mm wheels
(firmware/rover_esp32/config.h), BO motor 70 x 22.5 x 18.8, MG90S servo, 6 mm MDF decks,
M3 x 40 mm standoffs, 20 x 20 aluminium camera post, camera bar ~34 cm with two phones in
landscape, lenses ~16 cm apart (Components_and_Project_Goal.pdf Part C). Heights of the servo
stack and post are estimates. This is a CONCEPT, not a CAD model of the built rover.

Axes: x = right, y = forward, z = up. Units mm.
"""
from __future__ import annotations

import math

import numpy as np

# ------------------------------------------------------------------ colours (linear-ish RGB 0..1)
COL = {
    "tyre": (0.20, 0.20, 0.22), "hub": (0.80, 0.62, 0.15), "motor": (0.86, 0.70, 0.20),
    "alu": (0.70, 0.72, 0.75), "mdf": (0.62, 0.50, 0.36), "servo": (0.17, 0.33, 0.62),
    "pcb_blue": (0.12, 0.35, 0.70), "pcb_black": (0.09, 0.09, 0.10), "pcb_green": (0.18, 0.45, 0.24),
    "pcb_purple": (0.42, 0.22, 0.58), "battery": (0.16, 0.22, 0.30), "brass": (0.78, 0.62, 0.25),
    "phone": (0.20, 0.21, 0.24), "screen": (0.13, 0.16, 0.22), "lens": (0.03, 0.03, 0.04),
    "sonar": (0.14, 0.42, 0.75), "sonar_can": (0.78, 0.80, 0.82), "red": (0.75, 0.18, 0.15),
    "clamp": (0.25, 0.27, 0.30), "led": (0.95, 0.95, 0.98), "display": (0.15, 0.55, 0.95),
}

TRIS: list = []          # (v0, v1, v2, colour, group)


def _quad(a, b, c, d, col, grp):
    TRIS.append((a, b, c, col, grp))
    TRIS.append((a, c, d, col, grp))


def box(x0, x1, y0, y1, z0, z1, col, grp="body", R=None, origin=None):
    p = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    if R is not None:
        o = np.asarray(origin, float)
        p = (p - o) @ R.T + o
    c = COL[col] if isinstance(col, str) else col
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for i, j, k, l in f:
        _quad(p[i], p[j], p[k], p[l], c, grp)


def cyl(axis, cx, cy, cz, r, a0, a1, col, n=40, grp="body"):
    """Cylinder along axis 'x' | 'y' | 'z' from a0 to a1."""
    c = COL[col] if isinstance(col, str) else col
    ang = np.linspace(0, 2 * math.pi, n + 1)

    def P(a, t):
        u, v = r * math.cos(t), r * math.sin(t)
        if axis == "x":
            return np.array([a, cy + u, cz + v])
        if axis == "y":
            return np.array([cx + u, a, cz + v])
        return np.array([cx + u, cy + v, a])

    centre0 = P(a0, 0) * 0 + (np.array([a0, cy, cz]) if axis == "x" else np.array([cx, a0, cz]) if axis == "y" else np.array([cx, cy, a0]))
    centre1 = P(a1, 0) * 0 + (np.array([a1, cy, cz]) if axis == "x" else np.array([cx, a1, cz]) if axis == "y" else np.array([cx, cy, a1]))
    for t0, t1 in zip(ang[:-1], ang[1:]):
        _quad(P(a0, t0), P(a0, t1), P(a1, t1), P(a1, t0), c, grp)
        TRIS.append((centre0, P(a0, t1), P(a0, t0), c, grp))
        TRIS.append((centre1, P(a1, t0), P(a1, t1), c, grp))


def rot_x(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


# ------------------------------------------------------------------ the rover
W = 90.0                  # half of the 180 mm wheel square
R_WHEEL = 32.5
DECK_L = 118.0            # lower deck bottom (estimate: servo stack above the wheel)
DECK_T = 6.0
STANDOFF = 40.0
DECK_U = DECK_L + DECK_T + STANDOFF
POST_TOP = 345.0          # camera bar height (estimate)


def build(upper_deck=True, phones=True):
    TRIS.clear()
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * W, sy * W
            # wheel (rolls forward: axle along x) on the outside of the motor
            cyl("x", 0, cy, R_WHEEL, R_WHEEL, cx - 13.5 + sx * 6, cx + 13.5 + sx * 6, "tyre", grp="wheel")
            cyl("x", 0, cy, R_WHEEL, 14, cx + sx * 6 + sx * 13.6 - 0.5, cx + sx * 6 + sx * 13.6 + 0.5, "hub", grp="wheel")
            # BO motor inboard of the wheel
            x_in = cx - sx * 8
            box(min(x_in, x_in - sx * 62), max(x_in, x_in - sx * 62), cy - 11, cy + 11, R_WHEEL - 9.5, R_WHEEL + 9.5, "motor")
            # aluminium fork: two plates + top plate
            for side in (-1, 1):
                box(cx - 30, cx + 30, cy + side * 16 - 2, cy + side * 16 + 2, R_WHEEL - 4, 82, "alu")
            box(cx - 32, cx + 32, cy - 18, cy + 18, 82, 86, "alu")
            # MDF servo housing + MG90S on top (steering axis vertical)
            box(cx - 18, cx + 18, cy - 16, cy + 16, 86, DECK_L, "mdf")
            box(cx - 11, cx + 11, cy - 6, cy + 6, 94, DECK_L - 2, "servo")
    # decks
    box(-125, 125, -125, 125, DECK_L, DECK_L + DECK_T, "mdf", grp="deckL")
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("z", sx * 105, sy * 105, 0, 3, DECK_L + DECK_T, DECK_U, "brass")
    # lower deck electronics
    z = DECK_L + DECK_T
    box(-35, 35, -60, -20, z, z + 22, "battery", grp="elec")                 # 2S pack
    box(-34, 34, -58, -22, z + 22, z + 23, (0.75, 0.2, 0.15), grp="elec")
    for i, x in enumerate((-80, 50)):                                       # 2x DRV8833
        box(x, x + 18, 30, 48, z, z + 5, "pcb_purple", grp="elec")
    box(-80, -30, -10, 15, z, z + 14, "pcb_blue", grp="elec")              # XL4015
    box(-75, -55, 0, 10, z + 14, z + 15, "display", grp="elec")
    box(10, 40, -10, 15, z, z + 12, "pcb_black", grp="elec")               # UBEC
    box(-25, 25, 60, 95, z, z + 3, "pcb_green", grp="elec")                # perfboard
    box(60, 75, -95, -70, z, z + 18, "red", grp="elec")                    # fuse
    # HC-SR04 at the front centre, ~9 cm above the floor
    box(-22, 22, 126, 128, 78, 100, "sonar", grp="sonar")
    for x in (-13, 13):
        cyl("y", x, 0, 89, 8, 128, 140, "sonar_can", grp="sonar")
    box(-6, 6, 118, 126, 98, DECK_L, "alu")
    if upper_deck:
        box(-115, 115, -115, 115, DECK_U, DECK_U + DECK_T, "mdf", grp="deckU")
        zu = DECK_U + DECK_T
        box(-14, 14, 60, 112, zu, zu + 6, "pcb_black", grp="elec")       # ESP32, antenna forward
        box(-10, 10, 72, 108, zu + 6, zu + 7, (0.6, 0.6, 0.62), grp="elec")
        box(-10, 10, -10, 10, zu, zu + 4, "pcb_blue", grp="elec")         # MPU-6050
        # camera post (aluminium angle) + struts
        box(-10, 10, -40, -20, zu, POST_TOP - 20, "alu")
        for sx in (-1, 1):
            box(sx * 55 - 3, sx * 55 + 3, -32, -28, zu, zu + 6, "alu")
            p0 = np.array([sx * 55, -30, zu + 6]); p1 = np.array([sx * 8, -30, 270])
            _strut(p0, p1, 3)
        # camera bar 340 mm
        box(-170, 170, -36, -24, POST_TOP - 20, POST_TOP - 8, "alu")
        if phones:
            # two phones, landscape, tilted ~10 deg down, lenses ~160 mm apart, same way round
            R = rot_x(-10)
            for x0 in (-165, 5):
                o = (x0 + 80, -30, POST_TOP + 30)
                box(x0, x0 + 160, -28, -19, POST_TOP - 6, POST_TOP + 68, "phone", grp="phone", R=R, origin=o)
                box(x0 + 3, x0 + 157, -28.4, -27.9, POST_TOP - 3, POST_TOP + 65, "screen", grp="phone", R=R, origin=o)
                # clamp
                box(x0 + 65, x0 + 95, -34, -15, POST_TOP - 10, POST_TOP + 72, "clamp", grp="phone", R=R, origin=o)
                # rear (forward-facing) lens near the same end of each phone
                lx = x0 + 18
                lens = np.array([lx, -18.5, POST_TOP + 50])
                _lens(lens, R, o)


def _strut(p0, p1, r):
    d = p1 - p0
    n = np.cross(d, [0, 1, 0]); n = n / np.linalg.norm(n) * r
    m = np.array([0, r, 0.0])
    c = COL["alu"]
    a, b, cc, dd = p0 - n - m, p0 + n - m, p0 + n + m, p0 - n + m
    A, B, CC, DD = a + d, b + d, cc + d, dd + d
    for q in [(a, b, B, A), (b, cc, CC, B), (cc, dd, DD, CC), (dd, a, A, DD)]:
        _quad(*q, c, "body")


def _lens(centre, R, o):
    n = 24
    c = COL["lens"]
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = centre + [7 * math.cos(t0), 0, 7 * math.sin(t0)]
        p1 = centre + [7 * math.cos(t1), 0, 7 * math.sin(t1)]
        q = [(p - o) @ R.T + o for p in (centre + [0, 1.5, 0], p0 + [0, 1.5, 0], p1 + [0, 1.5, 0])]
        TRIS.append((q[0], q[1], q[2], c, "phone"))


# ------------------------------------------------------------------ renderer
def look_at(eye, target, up=(0, 0, 1)):
    f = np.asarray(target, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return np.stack([r, u, -f])


def render(view="iso", size=(1600, 1200), bg=(0.082, 0.090, 0.102), scale=None, ss=2,
           light=(-0.4, -0.7, 0.9), edges=True, extra=None, persp=None):
    """Orthographic render. view: 'iso' | 'front' | 'side' | 'top' | (azimuth, elevation) degrees."""
    W_, H_ = size[0] * ss, size[1] * ss
    views = {"iso": (-35, 24), "front": (0, 0), "side": (90, 0), "top": (0, 90), "rear_iso": (145, 22)}
    az, el = views[view] if isinstance(view, str) else view
    a, e = math.radians(az), math.radians(el)
    eye_dir = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    up = (0, 1, 0) if el > 80 else (0, 0, 1)
    M = look_at(eye_dir * 1000, (0, 0, 0), up)
    tris = TRIS + (extra or [])
    V = np.array([[t[0], t[1], t[2]] for t in tris])          # (N,3,3)
    cols = np.array([t[3] for t in tris])
    P = V @ M.T                                                # camera space: x right, y up, z towards viewer(-f)
    xs, ys = P[..., 0], P[..., 1]
    if persp:                                                  # camera persp mm away from the centre
        k = persp / (persp - P[..., 2])
        xs, ys = xs * k, ys * k
    if scale is None:
        span = max(xs.max() - xs.min(), (ys.max() - ys.min()) * W_ / H_)
        scale = 0.86 * W_ / span
    else:
        scale *= ss
    cx = (xs.max() + xs.min()) / 2; cy = (ys.max() + ys.min()) / 2
    sx = (xs - cx) * scale + W_ / 2
    sy = H_ / 2 - (ys - cy) * scale
    depth = P[..., 2]                                         # bigger = closer to the viewer
    # shading
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    nl = np.linalg.norm(n, axis=1, keepdims=True); nl[nl == 0] = 1; n /= nl
    vdir = eye_dir
    flip = (n @ vdir) < 0
    n[flip] *= -1
    L = np.asarray(light, float); L /= np.linalg.norm(L)
    lam = np.clip(n @ L, 0, 1)
    rim = np.clip(n @ vdir, 0, 1)
    shade = 0.32 + 0.55 * lam + 0.18 * rim
    rgb = np.clip(cols * shade[:, None], 0, 1)
    img = np.zeros((H_, W_, 3)); img[:] = bg
    zbuf = np.full((H_, W_), -1e18)
    idbuf = np.full((H_, W_), -1, np.int32)
    for i in range(len(V)):
        x0, x1, x2 = sx[i]; y0, y1, y2 = sy[i]
        minx, maxx = int(max(min(x0, x1, x2), 0)), int(min(max(x0, x1, x2) + 1, W_))
        miny, maxy = int(max(min(y0, y1, y2), 0)), int(min(max(y0, y1, y2) + 1, H_))
        if minx >= maxx or miny >= maxy:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(minx, maxx) + 0.5, np.arange(miny, maxy) + 0.5)
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
        sub = zbuf[miny:maxy, minx:maxx]
        upd = inside & (z > sub)
        sub[upd] = z[upd]
        img[miny:maxy, minx:maxx][upd] = rgb[i]
        idbuf[miny:maxy, minx:maxx][upd] = i
    if edges:   # thin dark outline where the surface (triangle group / normal) changes
        key = np.where(idbuf >= 0, (np.round(n[idbuf.clip(0)] * 4) @ [100, 10, 1]).astype(int) * 7 + (idbuf.clip(0) // 1000000), -999)
        zz = np.where(idbuf >= 0, zbuf, -1e9)
        e = np.zeros((H_, W_), bool)
        e[:, 1:] |= key[:, 1:] != key[:, :-1]
        e[1:, :] |= key[1:, :] != key[:-1, :]
        e[:, 1:] |= np.abs(zz[:, 1:] - zz[:, :-1]) > 4
        e[1:, :] |= np.abs(zz[1:, :] - zz[:-1, :]) > 4
        img[e] = img[e] * 0.45
    # downsample (anti-alias)
    img = img.reshape(H_ // ss, ss, W_ // ss, ss, 3).mean(axis=(1, 3))
    def proj(p):
        q = np.asarray(p, float) @ M.T
        k = persp / (persp - q[2]) if persp else 1.0
        return ((q[0] * k - cx) * scale / ss + size[0] / 2, size[1] / 2 - (q[1] * k - cy) * scale / ss)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8), proj, scale / ss
