"""Draw 6 orthographic views (top, bottom, front, back, left, right) of the Vishwa Rover
body with every part fitted. Pure matplotlib; run:  python make_views.py

Axes: x = right (east), y = forward (north = front of rover), z = up. Units: mm. Ground z = 0.
Sizes follow the chassis design page (180 x 180 mm wheel square, 65 mm wheels) and the parts
in the Robu cart. Heights of the servo stack are estimates from MG90S / BO motor sizes.
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

OUT = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- parts list (legend)
PARTS = {}          # key -> (number, name, colour)
def part(key, name, colour):
    PARTS[key] = (len(PARTS) + 1, name, colour)

part("deckL",  "Lower deck (3 mm acrylic)",                 "#bfe0f2")
part("deckU",  "Upper deck (3 mm acrylic)",                 "#a9d3ec")
part("stand",  "M3 brass standoff 40 mm (x8)",              "#c9a227")
part("tyre",   "65 mm wheel (x4)",                          "#262626")
part("motor",  "100 RPM dual-shaft BO motor (x4)",          "#f2c230")
part("can",    "BO motor's metal can",                      "#9aa3ab")
part("disc",   "20-slot encoder disc (x4)",                 "#3a3a3a")
part("enc",    "LM393 slot speed sensor (x4)",              "#1f6f8b")
part("fork",   "Steering fork, 3D printed (x4)",            "#f28c28")
part("house",  "Servo housing, 3D printed (x4)",            "#f5a54a")
part("servo",  "MG90S steering servo (x4)",                 "#2b5fa8")
part("riser",  "Front housing riser (x2)",                  "#f5a54a")
part("beam",   "Rear rocking axle beam",                    "#e07b1f")
part("pivot",  "Rear pivot block + 2x 625ZZ bearings",      "#d0d4d9")
part("bolt",   "M5 pivot bolt",                             "#555555")
part("batt",   "2S 7.4 V 2500 mAh battery",                 "#d6423a")
part("xl",     "XL4015 6 V servo supply (with display)",    "#2d64b3")
part("ubec",   "UBEC 5 V 3 A",                              "#333333")
part("drv",    "DRV8833 motor driver (x2)",                 "#7b3fa0")
part("perf",   "Perfboard: power, caps, dividers",          "#4f9a4a")
part("fuse",   "Inline fuse holder (3 A)",                  "#c43c3c")
part("sw",     "Power switch (KCD1)",                       "#111111")
part("sonar",  "HC-SR04 ultrasonic sensor",                 "#2f78c4")
part("sonarE", "HC-SR04 transducers",                       "#c9ccd0")
part("esp",    "ESP32 (antenna at front edge)",             "#1c1c1c")
part("imu",    "MPU-6050 IMU",                              "#3d6fd6")
part("post",   "Camera post, 20x20 aluminium angle",        "#b8bcc2")
part("strut",  "Bracing strut (x2)",                        "#a2a7ad")
part("bar",    "Camera bar 240 mm",                         "#c3c7cc")
part("cam",    "Tapo C110 camera (x2), 150 mm apart",       "#f2f2f2")
part("lens",   "Camera lens",                               "#101010")

ALPHA = {"house": 0.55, "riser": 0.55, "deckL": 0.28, "deckU": 0.28}

# ---------------------------------------------------------------- 3D primitives
# box: ("box", key, x0,x1,y0,y1,z0,z1)
# cyl: ("cyl", key, axis, cx,cy,cz, r, a0,a1)   a0..a1 along the axis
# seg: ("seg", key, (x,y,z), (x,y,z), width)
S = []
def box(key, x0, x1, y0, y1, z0, z1):
    S.append(("box", key, min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)))
def cyl(key, axis, cx, cy, cz, r, a0, a1):
    S.append(("cyl", key, axis, cx, cy, cz, r, min(a0, a1), max(a0, a1)))
def seg(key, p, q, w):
    S.append(("seg", key, p, q, w))

H = 90.0            # half wheelbase / half track
R = 32.5            # wheel radius
DECK = 135.0        # lower deck underside
UP = DECK + 3 + 40  # upper deck underside

def wheel_module(cx, cy, front):
    i = 1 if cx < 0 else -1          # inboard direction along x
    t = -1 if cy > 0 else 1          # toward the rover's centre along y
    X = lambda a: cx + i * a
    Y = lambda b: cy + t * b
    cyl("tyre", "x", cx, cy, R, R, cx - 13, cx + 13)
    # motor: yellow gearbox beside the wheel, metal can toward the centre
    box("motor", X(15.5), X(38), Y(-11), Y(27), R - 9.35, R + 9.35)
    cyl("can", "y", X(26.75), 0, R, 9.5, Y(27), Y(59))
    cyl("disc", "x", cx, cy, R, 12, X(41.2), X(42.8))
    # LM393 straddles the disc's free edge (away from the motor body)
    box("enc", X(36), X(48), Y(-8), Y(-20), R - 6, R + 7)
    box("enc", X(30), X(50), Y(-20), Y(-21.6), R - 12, R + 14)
    # printed fork: top plate above the tyre + side plate outside the encoder
    box("fork", X(-22), X(52), Y(-32), Y(46), 69, 74)
    box("fork", X(48), X(52), Y(-32), Y(46), 18, 74)
    # servo housing hangs from the deck (front) or the rocking beam (rear)
    box("servo", cx - 6.1, cx + 6.1, Y(5.5) - 11.4, Y(5.5) + 11.4, 88, 115.6)
    box("servo", cx - 6.1, cx + 6.1, Y(5.5) - 16.25, Y(5.5) + 16.25, 94.7, 97.2)
    box("house", cx - 20, cx + 20, cy - 20, cy + 20, 74.3, 86)
    box("house", cx - 9.4, cx + 9.4, Y(5.5) - 19.3, Y(5.5) + 19.3, 86, 116)
    if front:
        box("riser", cx - 9.4, cx + 9.4, Y(5.5) - 19.3, Y(5.5) + 19.3, 116, DECK)

for cx in (-H, H):
    for cy in (-H, H):
        wheel_module(cx, cy, front=cy > 0)

# rear rocking beam on an M5 bolt (fore-aft axis), pivot block under the deck
box("beam", -110, 110, -H - 20, -H + 20, 116, 121)
box("beam", -12, 12, -H - 18, -H + 18, 121, 129)
box("pivot", -15, 15, -H - 25, -H - 20, 118, DECK)
box("pivot", -15, 15, -H + 20, -H + 25, 118, DECK)
cyl("bolt", "y", 0, 0, 125, 2.5, -H - 28, -H + 28)
cyl("pivot", "y", 0, 0, 125, 8, -H - 25, -H - 20)
cyl("pivot", "y", 0, 0, 125, 8, -H + 20, -H + 25)

# decks + standoffs
box("deckL", -125, 125, -130, 130, DECK, DECK + 3)
for sx in (-110, 110):
    for sy in (-115, 115):
        cyl("stand", "z", sx, sy, 0, 3, DECK + 3, UP)
box("deckU", -120, 120, -125, 125, UP, UP + 3)

# lower-deck electronics (between the decks)
L = DECK + 3
box("batt", -38, 38, -20, 20, L, L + 20)
box("xl", 52, 106, -13, 13, L, L + 18)
box("ubec", -102, -57, -12, 12, L, L + 10)
box("drv", -12, 12, 92, 112, L, L + 5)
box("drv", -12, 12, -112, -92, L, L + 5)
box("perf", -50, 50, 35, 75, L, L + 6)
box("fuse", 20, 50, -126, -114, L, L + 9)
box("sw", 62, 82, -130, -117, L, L + 14)
box("sonar", -22.5, 22.5, 127, 129, L + 2, L + 22)
cyl("sonarE", "y", -13, 0, L + 12, 8, 129, 141)
cyl("sonarE", "y", 13, 0, L + 12, 8, 129, 141)

# upper deck: ESP32, IMU, camera mast
U = UP + 3
box("esp", -26, 26, 92, 120, U, U + 13)
box("imu", 25, 46, -40, -24, U, U + 3)
box("post", -10, 10, -10, 10, U, U + 60)
seg("strut", (-62, 0, U), (-10, 0, U + 48), 7)
seg("strut", (62, 0, U), (10, 0, U + 48), 7)
box("bar", -120, 120, -10, 10, U + 60, U + 80)
for cx in (-75, 75):
    B = U + 80
    box("cam", cx - 27, cx + 27, -27, 27, B, B + 12)
    box("cam", cx - 8, cx + 8, -8, 8, B + 12, B + 22)
    box("cam", cx - 29, cx + 29, -22, 28, B + 22, B + 82)
    cyl("lens", "y", cx, 0, B + 56, 9, 28, 31)

# ---------------------------------------------------------------- projection
# each view: screen-x, screen-y, depth (bigger = nearer the viewer), axis looked along
VIEWS = {
    "top":    ("TOP view - looking down",                 lambda x, y, z: (x, y, z),   "z"),
    "bottom": ("BOTTOM view - looking up (front at top)", lambda x, y, z: (-x, y, -z), "z"),
    "front":  ("FRONT view (north side)",                 lambda x, y, z: (-x, z, y),  "y"),
    "back":   ("BACK view (south side)",                  lambda x, y, z: (x, z, -y),  "y"),
    "right":  ("RIGHT side view (east)",                  lambda x, y, z: (y, z, x),   "x"),
    "left":   ("LEFT side view (west)",                   lambda x, y, z: (-y, z, -x), "x"),
}

def corners(p):
    if p[0] == "box":
        _, _, x0, x1, y0, y1, z0, z1 = p
        return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    if p[0] == "cyl":
        _, _, ax, cx, cy, cz, r, a0, a1 = p
        pts = []
        for a in (a0, a1):
            for u in (-r, r):
                for v in (-r, r):
                    if ax == "x": pts.append((a, cy + u, cz + v))
                    if ax == "y": pts.append((cx + u, a, cz + v))
                    if ax == "z": pts.append((cx + u, cy + v, a))
        return pts
    _, _, pa, pb, w = p
    return [pa, pb]

def shape2d(p, f, look):
    """Return ('rect', x0,y0,x1,y1) | ('circ', x,y,r) | ('poly', pts) and centre depth."""
    if p[0] == "cyl" and p[2] == look:
        _, _, ax, cx, cy, cz, r, a0, a1 = p
        c = {"x": (a1, cy, cz), "y": (cx, a1, cz), "z": (cx, cy, a1)}[ax]
        c0 = {"x": (a0, cy, cz), "y": (cx, a0, cz), "z": (cx, cy, a0)}[ax]
        sx, sy, d1 = f(*c); _, _, d0 = f(*c0)
        return ("circ", sx, sy, r), (d0 + d1) / 2, max(d0, d1)
    if p[0] == "seg":
        _, _, pa, pb, w = p
        ax_, ay_, da = f(*pa); bx_, by_, db = f(*pb)
        dx, dy = bx_ - ax_, by_ - ay_
        n = max((dx * dx + dy * dy) ** 0.5, 1e-6)
        ox, oy = -dy / n * w / 2, dx / n * w / 2
        return ("poly", [(ax_ + ox, ay_ + oy), (bx_ + ox, by_ + oy), (bx_ - ox, by_ - oy), (ax_ - ox, ay_ - oy)]), (da + db) / 2, max(da, db)
    pts = [f(*c) for c in corners(p)]
    xs = [q[0] for q in pts]; ys = [q[1] for q in pts]; ds = [q[2] for q in pts]
    return ("rect", min(xs), min(ys), max(xs), max(ys)), sum(ds) / len(ds), max(ds)

def inside(sh, x, y):
    if sh[0] == "rect":
        return sh[1] <= x <= sh[3] and sh[2] <= y <= sh[4]
    if sh[0] == "circ":
        return (x - sh[1]) ** 2 + (y - sh[2]) ** 2 <= sh[3] ** 2
    pts = sh[1]; c = False; j = len(pts) - 1
    for k in range(len(pts)):
        xi, yi = pts[k]; xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = k
    return c

def candidates(sh):
    if sh[0] == "rect":
        x0, y0, x1, y1 = sh[1:]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return [(cx, cy)] + [(x0 + (x1 - x0) * a, y0 + (y1 - y0) * b)
                             for a in (0.25, 0.75, 0.5) for b in (0.25, 0.75, 0.5)]
    if sh[0] == "circ":
        x, y, r = sh[1:]
        return [(x, y), (x + r * .5, y), (x - r * .5, y), (x, y + r * .5), (x, y - r * .5)]
    xs = [q[0] for q in sh[1]]; ys = [q[1] for q in sh[1]]
    return [(sum(xs) / 4, sum(ys) / 4)]

def draw(view, pdf=None):
    title, f, look = VIEWS[view]
    # from below, the decks hide everything above them; from above they are drawn see-through
    A = dict(ALPHA)
    if view == "bottom":
        A.update(deckL=1.0, deckU=1.0)
    items = []
    for p in S:
        sh, d, dmax = shape2d(p, f, look)
        items.append((d, dmax, p[1], sh))
    items.sort(key=lambda t: (t[0], t[1]))

    fig = plt.figure(figsize=(16, 10.5), dpi=130)
    ax = fig.add_axes([0.03, 0.06, 0.64, 0.86])
    lg = fig.add_axes([0.69, 0.06, 0.29, 0.86]); lg.axis("off")

    for d, dm, key, sh in items:
        col = PARTS[key][2]; a = A.get(key, 1.0)
        kw = dict(facecolor=col, edgecolor="#1b1b1b", linewidth=0.7, alpha=a)
        if sh[0] == "rect":
            ax.add_patch(Rectangle((sh[1], sh[2]), sh[3] - sh[1], sh[4] - sh[2], **kw))
        elif sh[0] == "circ":
            ax.add_patch(Circle((sh[1], sh[2]), sh[3], **kw))
            if key == "tyre":
                ax.add_patch(Circle((sh[1], sh[2]), sh[3] * 0.45, facecolor="#f2c230", edgecolor="#1b1b1b", lw=0.6))
        else:
            ax.add_patch(Polygon(sh[1], closed=True, **kw))

    # bounds
    xs, ys = [], []
    for _, _, _, sh in items:
        if sh[0] == "rect": xs += [sh[1], sh[3]]; ys += [sh[2], sh[4]]
        elif sh[0] == "circ": xs += [sh[1] - sh[3], sh[1] + sh[3]]; ys += [sh[2] - sh[3], sh[2] + sh[3]]
        else: xs += [q[0] for q in sh[1]]; ys += [q[1] for q in sh[1]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    # ground line in side views
    if look != "z":
        ax.plot([x0 - 30, x1 + 30], [0, 0], color="#6b5b3e", lw=2.5)
        ax.text(x1 + 28, 3, "ground", ha="right", va="bottom", fontsize=9, color="#6b5b3e")

    # numbered labels on visible parts (one per part type)
    placed, used = [], []
    for idx in range(len(items) - 1, -1, -1):
        d, dm, key, sh = items[idx]
        if key in used or key in ("can", "lens", "sonarE"):
            continue
        for (px, py) in candidates(sh):
            if not inside(sh, px, py):
                continue
            covered = any(inside(items[k][3], px, py) and A.get(items[k][2], 1) > 0.9
                          for k in range(idx + 1, len(items)))
            if covered or any(abs(px - qx) < 13 and abs(py - qy) < 13 for qx, qy in placed):
                continue
            placed.append((px, py)); used.append(key)
            n = PARTS[key][0]
            ax.add_patch(Circle((px, py), 6.2, facecolor="white", edgecolor="#d1191f", lw=1.4, zorder=50))
            ax.text(px, py, str(n), ha="center", va="center", fontsize=7.5, fontweight="bold",
                    color="#d1191f", zorder=51)
            break

    # overall dimensions
    dim_c = "#0b5394"
    yb = y0 - 22
    ax.annotate("", (x0, yb), (x1, yb), arrowprops=dict(arrowstyle="<->", color=dim_c, lw=1.1))
    ax.text((x0 + x1) / 2, yb - 4, f"{x1 - x0:.0f} mm", ha="center", va="top", color=dim_c, fontsize=10)
    xr = x1 + 22
    ax.annotate("", (xr, y0), (xr, y1), arrowprops=dict(arrowstyle="<->", color=dim_c, lw=1.1))
    ax.text(xr + 4, (y0 + y1) / 2, f"{y1 - y0:.0f} mm", rotation=90, va="center", ha="left", color=dim_c, fontsize=10)

    # orientation hints
    hint = {
        "top": "FRONT (north) is at the top of the picture",
        "bottom": "Seen from underneath; FRONT (north) at the top, so left and right are swapped",
        "front": "Looking at the rover's face; its left wheels are on the right of the picture",
        "back": "Looking at the rover's rear; its left wheels are on the left of the picture",
        "right": "FRONT (north) is on the right of the picture",
        "left": "FRONT (north) is on the left of the picture",
    }[view]

    pad = 45
    ax.set_xlim(x0 - pad, x1 + pad + 25)
    ax.set_ylim(y0 - pad - 10, y1 + pad)
    ax.set_aspect("equal"); ax.axis("off")
    fig.suptitle(f"Vishwa Rover - {title}", fontsize=17, fontweight="bold", x=0.03, ha="left", y=0.975)
    fig.text(0.03, 0.935, hint + ".   Units: mm.   Red numbers match the parts list.", fontsize=10.5, color="#444")

    # legend: only parts labelled in this view, in number order
    shown = sorted(set(used), key=lambda k: PARTS[k][0])
    lg.text(0, 1.0, "Parts visible in this view", fontsize=12.5, fontweight="bold", va="top")
    yy = 0.955
    for k in shown:
        n, name, col = PARTS[k]
        lg.add_patch(Rectangle((0, yy - 0.022), 0.05, 0.026, facecolor=col, edgecolor="#222", lw=0.6,
                               transform=lg.transAxes))
        lg.text(0.07, yy - 0.009, f"{n}.  {name}", fontsize=10, va="center", transform=lg.transAxes)
        yy -= 0.036
    note = ("Orange = 3D-printed parts. Decks drawn see-through\nso the parts under them show.\n"
            if view == "top" else "Orange = 3D-printed parts.  Blue = acrylic decks.\n")
    lg.text(0, 0.02, note +
                     "Heights of the servo stack are estimates: measure\nyour MG90S and motors before cutting.",
            fontsize=9, color="#555", va="bottom")
    path = os.path.join(OUT, f"rover_{view}.png")
    fig.savefig(path, facecolor="white", dpi=200)
    if pdf is not None:
        pdf.savefig(fig, facecolor="white")      # vector page: sharp at any zoom
    plt.close(fig)
    return path

if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages
    pdf_path = os.path.join(OUT, "Vishwa_Rover_6_Views.pdf")
    with PdfPages(pdf_path) as pdf:
        for v in ("top", "bottom", "front", "back", "left", "right"):
            print(draw(v, pdf))
        d = pdf.infodict()
        d["Title"] = "Vishwa Rover - 6 views of the body with all parts fitted"
        d["Subject"] = "Top, bottom, front, back, left and right views, labelled"
    print(pdf_path)
