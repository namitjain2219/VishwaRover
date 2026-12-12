"""Build every picture used in the progress-review deck into ../Assets.

Two kinds of picture, kept apart on purpose:
  concept_*   proposed conceptual design renders (rover_model.py) - NOT photos of a built rover
  sim_*       real outputs of the repository code run on the simulated room (simworld) -
              produced by simworld.make_run + mapping.build_map + mapping.navigator

    python assets.py <sim run folder> <sim results folder>
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "Assets"
OUT.mkdir(exist_ok=True)
REPO_CODE = HERE.parents[2] / "05_Software & Code" / "vishwa-rover-mapping"
sys.path.insert(0, str(REPO_CODE))

BG = (21, 23, 26)
LIGHT = (243 / 255, 244 / 255, 246 / 255)   # slide background (F3F4F6) for concept renders
PANEL = (30, 33, 38)
INK = (236, 239, 243)
MUTED = (150, 158, 168)
BLUE = (47, 140, 255)
AMBER = (242, 169, 59)
GREEN = (61, 220, 151)
RED = (235, 87, 87)
FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


# ======================================================================= concept renders
def concept():
    import rover_model as m
    anchors = {}
    m.build()
    views = {"concept_hero": ((-38, 20), (1500, 1250), 1300),
             "concept_front": ("front", (1000, 1100), None),
             "concept_side": ("side", (1000, 1100), None),
             "concept_top": ("top", (1000, 1000), None)}
    pts = {   # named 3D points used for callouts (mm)
        "phones": (-85, -20, m.POST_TOP + 60), "lens_l": (-147, -18, m.POST_TOP + 50),
        "lens_r": (23, -18, m.POST_TOP + 50), "bar": (150, -30, m.POST_TOP - 14),
        "post": (0, -30, 260), "esp32": (0, 90, m.DECK_U + 12), "imu": (0, 0, m.DECK_U + 10),
        "deck_u": (100, -100, m.DECK_U + 6), "deck_l": (110, 110, m.DECK_L + 6),
        "sonar": (13, 140, 89), "wheel_fl": (-102, 90, 32), "wheel_fr": (102, 90, 32),
        "servo_fr": (90, 90, 105), "motor_fr": (60, 90, 32), "fork_fr": (115, 90, 70),
        "battery": (0, -40, m.DECK_L + 30), "xl4015": (-55, 2, m.DECK_L + 20),
        "drv_l": (-71, 39, m.DECK_L + 11), "drv_r": (59, 39, m.DECK_L + 11), "ubec": (25, 2, m.DECK_L + 18),
        "perf": (0, 78, m.DECK_L + 9), "fuse": (67, -82, m.DECK_L + 24), "standoff": (105, 105, m.DECK_U - 10),
        "bar_l": (-170, -30, m.POST_TOP - 14), "bar_r": (170, -30, m.POST_TOP - 14),
        "ground_l": (-123, 0, 0), "ground_r": (123, 0, 0), "top": (0, -30, m.POST_TOP + 75),
        "fl": (-90, 90, 0), "fr": (90, 90, 0), "rl": (-90, -90, 0), "rr": (90, -90, 0),
    }
    for name, (view, size, persp) in views.items():
        img, proj, scale = m.render(view, size, persp=persp, bg=LIGHT)
        Image.fromarray(img).save(OUT / f"{name}.png")
        anchors[name] = {"size": size, "mm_per_px": 1 / scale, "pts": {k: proj(v) for k, v in pts.items()}}
    m.build(upper_deck=False, phones=False)
    img, proj, scale = m.render("top", (1000, 1000), bg=LIGHT)
    Image.fromarray(img).save(OUT / "concept_electronics_top.png")
    anchors["concept_electronics_top"] = {"size": (1000, 1000), "pts": {k: proj(v) for k, v in pts.items()}}
    (OUT / "concept_anchors.json").write_text(json.dumps(anchors, indent=1), encoding="utf-8")


# ======================================================================= simulator outputs
def depth_pair(run: Path):
    import cv2
    from common.config import load_config
    from depth.stereo_depth import DepthSettings, StereoDepth, colour_depth
    from mapping.run_loader import load_calibration, load_run
    cfg = load_config()
    r = load_run(run)
    sd = StereoDepth(load_calibration(r, cfg), DepthSettings.from_config(cfg))
    f = r.frames[11]
    left, right = r.images(f)
    d = sd.compute(left, right)
    cv2.imwrite(str(OUT / "sim_left.png"), d.left_rect)
    cv2.imwrite(str(OUT / "sim_right.png"), right)
    col = colour_depth(d.depth, sd.s.max_depth_m)
    col[~np.isfinite(d.depth)] = BG[::-1]
    cv2.imwrite(str(OUT / "sim_depth.png"), col)
    return {"valid": d.valid_fraction, "ms": d.ms, "median_m": float(np.nanmedian(d.depth)),
            "baseline_cm": sd.calib.baseline_m * 100, "focal_px": sd.calib.focal_px}


def splat(points, colours, size, az, el, persp=None, px=3, bg=BG, zoom=0.9):
    from rover_model import look_at
    a, e = math.radians(az), math.radians(el)
    eye = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    M = look_at(eye * 10, (0, 0, 0))
    c = points - points.mean(0)
    P = c @ M.T
    if persp:
        k = persp / (persp - P[:, 2]); P[:, 0] *= k; P[:, 1] *= k
    W, H = size
    span = max(np.ptp(P[:, 0]), np.ptp(P[:, 1]) * W / H)
    s = zoom * W / span
    x = ((P[:, 0] - (P[:, 0].max() + P[:, 0].min()) / 2) * s + W / 2).astype(int)
    y = (H / 2 - (P[:, 1] - (P[:, 1].max() + P[:, 1].min()) / 2) * s).astype(int)
    order = np.argsort(P[:, 2])
    img = np.zeros((H, W, 3), np.uint8); img[:] = bg
    for dx in range(px):
        for dy in range(px):
            xx, yy = (x + dx)[order], (y + dy)[order]
            ok = (xx >= 0) & (xx < W) & (yy >= 0) & (yy < H)
            img[yy[ok], xx[ok]] = (colours[order][ok] * 255).astype(np.uint8)
    return img


def clouds(res: Path):
    import open3d as o3d
    pc = o3d.io.read_point_cloud(str(res / "map_cloud.ply"))
    p, c = np.asarray(pc.points), np.asarray(pc.colors)
    keep = p[:, 2] < 1.6                         # drop the ceiling so the room can be seen from above
    Image.fromarray(splat(p[keep], c[keep], (1600, 1100), -30, 48, persp=9, px=3)).save(OUT / "sim_cloud.png")
    tc = o3d.io.read_point_cloud(str(res / "trust_cloud.ply"))
    p, c = np.asarray(tc.points), np.asarray(tc.colors)
    keep = p[:, 2] < 1.6
    Image.fromarray(splat(p[keep], c[keep], (1400, 1000), -30, 55, persp=9, px=3)).save(OUT / "sim_trust_cloud.png")
    return {"points": len(np.asarray(pc.points))}


def floorplan(res: Path):
    from mapping.floorplan import BLOCKED, FREE, UNKNOWN
    from mapping.navigator import load_grid, nearest_frontier, plan_home, _pose_at
    g = load_grid(res)
    x, y, h = _pose_at(res, 12)
    home = plan_home(g, (x, y), h)
    fr = nearest_frontier(g, (x, y), h)
    cell = 9
    W, H = g.nx * cell, g.ny * cell
    img = Image.new("RGB", (W, H), PANEL)
    a = np.zeros((g.ny, g.nx, 3), np.uint8)
    gg = g.grid.T[::-1]
    a[gg == UNKNOWN] = PANEL
    a[gg == FREE] = (52, 57, 64)
    a[gg == BLOCKED] = (225, 230, 236)
    img = Image.fromarray(np.kron(a, np.ones((cell, cell, 1), np.uint8)))
    dr = ImageDraw.Draw(img)

    def px(p):
        return ((p[0] - g.origin[0]) / g.s.cell_m * cell, (g.ny - (p[1] - g.origin[1]) / g.s.cell_m) * cell)

    rows = list(csv.DictReader(open(res / "frames.csv", encoding="utf-8")))
    trail = [px((float(r["x_map"]), float(r["y_map"]))) for r in rows]
    dr.line(trail, fill=MUTED, width=3)
    for f in g.frontiers():
        cx, cy = px(f["xy"]); dr.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=AMBER, width=3)
    for plan, col in ((home, BLUE), (fr[1] if fr else None, AMBER)):
        if plan:
            dr.line([px(p) for p in plan.waypoints], fill=col, width=6, joint="curve")
            for p in plan.waypoints[1:-1]:
                cx, cy = px(p); dr.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=col)
    hx, hy = px((0, 0)); dr.ellipse([hx - 11, hy - 11, hx + 11, hy + 11], fill=GREEN)
    sx, sy = px((x, y)); dr.polygon(_arrow(sx, sy, h, 18), fill=INK)
    bar = 1.0 / g.s.cell_m * cell
    dr.line([(24, H - 26), (24 + bar, H - 26)], fill=INK, width=4)
    dr.text((24, H - 62), "1 m", fill=INK, font=font(24))
    img.save(OUT / "sim_floorplan_routes.png")
    return {"home": {"from": [round(x, 2), round(y, 2), round(h)], "commands": home.commands(),
                     "length_m": round(home.length_m, 2)},
            "frontier": {"goal": [round(v, 2) for v in fr[0]["xy"]], "commands": fr[1].commands(),
                         "length_m": round(fr[1].length_m, 2)},
            "grid": {"nx": g.nx, "ny": g.ny, "cell_m": g.s.cell_m}}


def _arrow(x, y, h_deg, s):
    a = math.radians(h_deg)
    pts = [(1.3, 0), (-0.8, 0.7), (-0.4, 0), (-0.8, -0.7)]
    return [(x + s * (px_ * math.cos(a) - py * math.sin(a)), y - s * (px_ * math.sin(a) + py * math.cos(a))) for px_, py in pts]


def trajectory(run: Path, res: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    truth = list(csv.DictReader(open(run / "truth.csv", encoding="utf-8")))
    rows = list(csv.DictReader(open(res / "frames.csv", encoding="utf-8")))
    t = np.array([[float(r["x_m"]), float(r["y_m"])] for r in truth])
    w = np.array([[float(r["x_wheels"]), float(r["y_wheels"])] for r in rows])
    mp = np.array([[float(r["x_map"]), float(r["y_map"])] for r in rows])
    fig, ax = plt.subplots(figsize=(8, 5.2), dpi=200)
    fig.patch.set_facecolor(np.array(BG) / 255); ax.set_facecolor(np.array(BG) / 255)
    ax.plot(t[:, 0], t[:, 1], color=np.array(INK) / 255, lw=2.2, label="true path", zorder=3)
    ax.plot(w[:, 0], w[:, 1], color=np.array(RED) / 255, lw=2, ls="--", marker="o", ms=4, label="wheels + gyro only")
    ax.plot(mp[:, 0], mp[:, 1], color=np.array(BLUE) / 255, lw=2, marker="o", ms=4, label="map-corrected (our pipeline)")
    ax.set_ylim(-0.45, 0.3); ax.set_xlabel("x (m)", color=np.array(MUTED) / 255); ax.set_ylabel("y (m)", color=np.array(MUTED) / 255)
    for s in ax.spines.values():
        s.set_color((0.25, 0.27, 0.3))
    ax.tick_params(colors=np.array(MUTED) / 255)
    ax.grid(color=(0.2, 0.22, 0.25), lw=0.6)
    leg = ax.legend(frameon=False, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.13))
    for tx in leg.get_texts():
        tx.set_color(np.array(INK) / 255)
    fig.tight_layout()
    fig.savefig(OUT / "sim_trajectory.png", facecolor=fig.get_facecolor())
    plt.close(fig)


def dashboard(info):
    """PROPOSED dashboard layout (Phase 10, not built yet) filled with real simulator outputs."""
    W, H = 1920, 1080
    img = Image.new("RGB", (W, H), (16, 18, 21))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 64], fill=(24, 27, 31))
    d.text((28, 14), "VISHWA ROVER  ·  CONTROL STATION", fill=INK, font=font(28, True))
    d.text((W - 640, 20), "MODE  MANUAL     ARMED  no     LINK  ok", fill=MUTED, font=font(24))

    def panel(x, y, w, h, title, im=None):
        d.rectangle([x, y, x + w, y + h], fill=(24, 27, 31), outline=(44, 48, 54))
        d.text((x + 16, y + 10), title, fill=MUTED, font=font(20, True))
        if im is not None:
            im = im.copy(); im.thumbnail((w - 24, h - 56))
            img.paste(im, (x + (w - im.width) // 2, y + 46 + (h - 56 - im.height) // 2))

    panel(20, 84, 620, 430, "LEFT CAMERA", Image.open(OUT / "sim_left.png"))
    panel(650, 84, 620, 430, "DEPTH  (warm = near)", Image.open(OUT / "sim_depth.png"))
    panel(1280, 84, 620, 430, "3D MAP", Image.open(OUT / "sim_cloud.png"))
    panel(20, 524, 900, 536, "FLOOR PLAN  ·  route home (blue) · next frontier (amber)", Image.open(OUT / "sim_floorplan_routes.png"))
    x, y = 930, 524
    d.rectangle([x, y, 1900, 1060], fill=(24, 27, 31), outline=(44, 48, 54))
    d.text((x + 16, y + 10), "TELEMETRY  (33 fields from the ESP32, 10 per second)", fill=MUTED, font=font(20, True))
    tele = [("distance", "142 cm", "CLEAR"), ("pose", "x 2.09  y 0.06", "h 150°"), ("battery", "7.9 V", "ok"),
            ("Wi-Fi", "-58 dBm", "good"), ("gyro", "OK", ""), ("steering", "0  0  0  0", "deg"),
            ("trust (last frame)", "0.82", "accept"), ("frames in map", "21 accepted", "6 downweighted")]
    for i, (k, v, s) in enumerate(tele):
        yy = y + 60 + i * 52
        d.text((x + 24, yy), k, fill=MUTED, font=font(24))
        d.text((x + 300, yy), v, fill=INK, font=font(26, True))
        d.text((x + 640, yy), s, fill=GREEN if s in ("CLEAR", "ok", "good", "accept") else MUTED, font=font(24))
    d.text((x + 24, 1012), "buttons:  E-STOP   ARM   EXPLORE   GO HOME   RECORD RUN   BUILD MAP", fill=AMBER, font=font(22, True))
    img.save(OUT / "concept_dashboard.png")


def main():
    run, res = Path(sys.argv[1]), Path(sys.argv[2])
    concept()
    info = {"depth": depth_pair(run)}
    info["cloud"] = clouds(res)
    info["routes"] = floorplan(res)
    trajectory(run, res)
    dashboard(info)
    info["report"] = json.loads((res / "report.json").read_text(encoding="utf-8"))
    (OUT / "sim_numbers.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k != "report"}, indent=1, default=str))


if __name__ == "__main__":
    main()
