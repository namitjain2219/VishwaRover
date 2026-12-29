"""Pictures for the 23 Dec 2026 review deck -> ../Assets

model_*  drawn from our own 3D model of the design (NOT photos)
sim_*    real output of the mapping code on the simulated room
draw_*   explanatory drawings

    python pictures.py model|sim|draw [run folder] [result folder]
"""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "Assets"
OUT.mkdir(exist_ok=True)
OLD = HERE.parents[1] / "Progress_Review_Dec2026"
sys.path.insert(0, str(OLD / "_build"))
sys.path.insert(0, str(HERE.parents[2] / "05_Software & Code" / "vishwa-rover-mapping"))
INK, ORANGE, GREY, BLUE = (22, 24, 29), (217, 72, 15), (120, 127, 137), (24, 100, 171)


def cut(img):
    """White background -> transparent, using the renderer's exact background colour."""
    a = np.where((img == 255).all(2), 0, 255).astype(np.uint8)
    im = Image.fromarray(np.dstack([img, a]))
    return im


def model():
    import rover_model as m
    m.build()
    # wheel sensor: a small orange block beside each wheel, so the new part can be seen in the picture
    extra = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box(sx * 90 + sx * 24, sx * 90 + sx * 29, sy * 90 - 6, sy * 90 + 6, 46, 66, (0.90, 0.32, 0.08))
    m.box(52, 60, 96, 104, m.DECK_U + 6, m.DECK_U + 14, (0.90, 0.32, 0.08))      # status LED
    P = {"phones": (-85, -20, m.POST_TOP + 72), "bar": (165, -30, m.POST_TOP - 14), "post": (8, -30, 285),
         "esp32": (0, 100, m.DECK_U + 12), "imu": (0, 0, m.DECK_U + 10), "led": (56, 100, m.DECK_U + 14),
         "battery": (0, -40, m.DECK_L + 30), "drv": (-71, 39, m.DECK_L + 11), "sonar": (13, 140, 89),
         "hall": (-119, 90, 58), "wheel": (102, 90, 20), "servo": (90, 100, 105), "motor": (50, 100, 32),
         "deckl": (-125, -110, m.DECK_L + 3)}
    anc = {}
    for name, view, size, persp in (("model_hero", (-38, 20), (1700, 1560), 1300), ("model_side", "side", (900, 990), None)):
        img, proj, _ = m.render(view, size, persp=persp, bg=(1, 1, 1))
        im = cut(img); bb = im.getbbox(); im.crop(bb).save(OUT / f"{name}.png")
        anc[name] = {k: [(proj(v)[0] - bb[0]) / (bb[2] - bb[0]), (proj(v)[1] - bb[1]) / (bb[3] - bb[1])] for k, v in P.items()}
        anc[name]["ratio"] = (bb[2] - bb[0]) / (bb[3] - bb[1])
    (OUT / "anchors.json").write_text(json.dumps(anc, indent=1))


def sim(run, res):
    import cv2
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import open3d as o3d
    from assets import splat
    pc = o3d.io.read_point_cloud(str(res / "map_cloud.ply"))
    pc, _ = pc.remove_statistical_outlier(20, 2.0)
    p, c = np.asarray(pc.points), np.asarray(pc.colors)
    k = p[:, 2] < 1.6                                    # ceiling removed so we can look in
    img = splat(p[k], np.clip(c[k] * 0.86, 0, 1), (2200, 1500), -30, 48, persp=9, px=4, bg=(255, 255, 255), zoom=0.98)
    im = Image.fromarray(img); a = np.asarray(im); bb = Image.fromarray(((a != 255).any(2) * 255).astype(np.uint8)).getbbox()
    im.crop(bb).save(OUT / "sim_map.png")
    # depth picture on white
    d = np.array(Image.open(OLD / "Assets" / "sim_depth.png").convert("RGB")); d[(d == (21, 23, 26)).all(2)] = 255
    Image.fromarray(d).crop((125, 0, 590, 360)).save(OUT / "sim_depth.png")
    for s in ("left", "right"):
        Image.open(OLD / "Assets" / f"sim_{s}.png").convert("RGB").resize((1280, 720), Image.BICUBIC).save(OUT / f"sim_{s}.png")
    # floor plan with route home
    from mapping.floorplan import BLOCKED, FREE
    from mapping.navigator import _pose_at, load_grid, plan_home
    g = load_grid(res); x, y, h = _pose_at(res, 12); home = plan_home(g, (x, y), h)
    gg = g.grid.T[::-1]; cell = 12
    a = np.full((g.ny, g.nx, 3), 255, np.uint8); a[gg == FREE] = (228, 231, 235); a[gg == BLOCKED] = INK
    im = Image.fromarray(np.kron(a, np.ones((cell, cell, 1), np.uint8))); dr = ImageDraw.Draw(im)
    H = g.ny * cell
    px = lambda q: ((q[0] - g.origin[0]) / g.s.cell_m * cell, H - (q[1] - g.origin[1]) / g.s.cell_m * cell)
    dr.line([px(q) for q in home.waypoints], fill=ORANGE, width=14)
    hx, hy = px((0, 0)); dr.ellipse([hx - 24, hy - 24, hx + 24, hy + 24], fill=ORANGE)
    sx, sy = px((x, y)); dr.rectangle([sx - 22, sy - 22, sx + 22, sy + 22], fill=INK)
    aa = np.asarray(im); bb = Image.fromarray(((aa != 255).any(2) * 255).astype(np.uint8)).getbbox(); im.crop(bb).save(OUT / "sim_plan.png")
    # path chart
    t = np.array([[float(r["x_m"]), float(r["y_m"])] for r in csv.DictReader(open(run / "truth.csv"))]) * 100
    rows = list(csv.DictReader(open(res / "frames.csv")))
    w = np.array([[float(r["x_wheels"]), float(r["y_wheels"])] for r in rows]) * 100
    mp = np.array([[float(r["x_map"]), float(r["y_map"])] for r in rows]) * 100
    plt.rcParams["font.family"] = "Segoe UI"; plt.rcParams["font.size"] = 15
    f, ax = plt.subplots(figsize=(8.2, 4.7), dpi=220); n = lambda q: np.array(q) / 255
    ax.plot(*t.T, color=n(INK), lw=5, solid_capstyle="round"); ax.plot(*w.T, color=n(GREY), lw=2.5, ls="--", marker="o", ms=5)
    ax.plot(*mp.T, color=n(ORANGE), lw=2.5, marker="o", ms=5)
    ax.text(105, -5.5, "true path", color=n(INK), weight="bold"); ax.text(100, -27, "wheels only", color=n(GREY), weight="bold")
    ax.text(100, 14, "our method", color=n(ORANGE), weight="bold")
    ax.set_ylim(-36, 20); ax.set_xlabel("forward (cm)"); ax.set_ylabel("sideways (cm)")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    f.tight_layout(); f.savefig(OUT / "sim_path.png"); plt.close(f)


def draw():
    """Cutaway of a collapsed building: people outside, rover inside."""
    S = 2; W, H = 2400 * S, 1010 * S
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
    P = lambda pts: [(x * S, y * S) for x, y in pts]
    ground = 850
    # the room: pale interior
    d.polygon(P([(890, ground), (1040, 500), (1240, 420), (1720, 340), (2090, 500), (2160, ground)]), fill=(255, 241, 232))
    d.polygon(P([(1364, 612), (2040, 505), (2078, 846), (1545, 846)]), fill=(255, 222, 200))
    slabs = [([(860, 850), (905, 850), (1075, 470), (1025, 445)], 118), ([(985, 500), (1290, 330), (1310, 378), (1010, 560)], 150),
             ([(1210, 395), (1790, 300), (1800, 362), (1222, 455)], 128), ([(1700, 300), (2150, 480), (2125, 540), (1680, 362)], 156),
             ([(2070, 500), (2135, 490), (2230, 850), (2140, 850)], 120), ([(1310, 345), (1590, 200), (1618, 248), (1345, 385)], 168),
             ([(1480, 270), (1900, 250), (1905, 300), (1490, 318)], 140), ([(780, 850), (850, 740), (930, 770), (900, 850)], 162),
             ([(2170, 850), (2205, 720), (2300, 760), (2330, 850)], 164), ([(1880, 850), (1905, 770), (2010, 790), (2030, 850)], 150),
             ([(1000, 850), (1020, 800), (1100, 815), (1110, 850)], 146), ([(690, 850), (720, 805), (790, 815), (800, 850)], 140)]
    for pts, g in slabs:
        d.polygon(P(pts), fill=(g, g + 3, g + 8)); d.line(P(pts + pts[:1]), fill=INK, width=4 * S, joint="curve")
    for (x, y, a) in ((1300, 345, -40), (1312, 366, -20), (2140, 500, 20), (2150, 520, 35), (1610, 215, -30), (1905, 270, 10)):  # steel bars
        r = 62; d.line(P([(x, y), (x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)))]), fill=INK, width=4 * S)
    d.line(P([(40, ground), (2370, ground)]), fill=INK, width=7 * S)

    def person(x, h, arm):
        y = ground; k = h / 100
        q = lambda a, b: ((x + a * k) * S, (y - b * k) * S)
        d.ellipse([*q(-8, 100), *q(8, 84)], fill=INK); d.pieslice([*q(-11, 106), *q(11, 84)], 180, 360, fill=ORANGE)
        d.line([q(0, 78), q(0, 46)], fill=INK, width=int(20 * k * S)); d.ellipse([*q(-10, 84), *q(10, 70)], fill=INK)
        for s in (-1, 1): d.line([q(s * 4, 46), q(s * 7, 1)], fill=INK, width=int(8 * k * S))
        d.line([q(5, 76), q(16, 60), q(*arm)], fill=INK, width=int(6 * k * S), joint="curve")
    person(250, 300, (34, 62)); person(120, 285, (22, 52))
    d.line(P([(335, 672), (440, 672)]), fill=INK, width=10 * S); d.line(P([(440, 672), (470, 590)]), fill=ORANGE, width=9 * S)   # laptop
    d.line(P([(380, 850), (380, 680)]), fill=INK, width=7 * S)
    # rover (our model) + what its cameras cover
    rv = Image.open(OUT / "model_side.png"); hh = 260 * S; rv = rv.resize((int(hh * rv.width / rv.height), hh), Image.LANCZOS)
    im.paste(rv, (1290 * S, (ground - 3) * S - hh), rv)
    for r in (45, 80, 115):                                                                     # radio link
        d.arc([(1345 - r) * S, (560 - r) * S, (1345 + r) * S, (560 + r) * S], 200, 250, fill=ORANGE, width=6 * S)
        d.arc([(470 - r) * S, (560 - r) * S, (470 + r) * S, (560 + r) * S], 290, 340, fill=ORANGE, width=6 * S)
    im.resize((W // S, H // S), Image.LANCZOS).save(OUT / "draw_scene.png")
    # LED on / off
    for name, on in (("draw_led_on", True), ("draw_led_off", False)):
        s = 3; im = Image.new("RGBA", (500 * s, 560 * s), (255, 255, 255, 0))
        if on:
            gl = Image.new("RGBA", im.size, (255, 120, 40, 0)); g = ImageDraw.Draw(gl)
            g.ellipse([105 * s, 80 * s, 395 * s, 330 * s], fill=(255, 140, 60, 150)); im = gl.filter(ImageFilter.GaussianBlur(24 * s))
        d = ImageDraw.Draw(im); col = (240, 90, 25, 255) if on else (226, 229, 233, 255)
        for x, y1 in ((222, 550), (278, 520)): d.line([x * s, 330 * s, x * s, y1 * s], fill=(120, 127, 137, 255), width=9 * s)
        d.ellipse([165 * s, 90 * s, 335 * s, 260 * s], fill=col); d.rectangle([165 * s, 175 * s, 335 * s, 320 * s], fill=col)
        d.rectangle([148 * s, 312 * s, 352 * s, 345 * s], fill=(190, 62, 14, 255) if on else (190, 195, 202, 255))
        d.line([198 * s, 160 * s, 198 * s, 280 * s], fill=(255, 255, 255, 170), width=12 * s)
        im.resize((500, 560), Image.LANCZOS).save(OUT / f"{name}.png")


if __name__ == "__main__":
    if sys.argv[1] == "sim":
        sim(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        {"model": model, "draw": draw}[sys.argv[1]]()
