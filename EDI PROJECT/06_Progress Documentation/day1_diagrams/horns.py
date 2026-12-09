import sys, pathlib, math
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from diagrams import S, C

WHITE, EDGE = "#f8f9fa", "#868e96"


def arm(s, cx, cy, ang, length, w0=24, w1=13, holes=4):
    """One tapered horn arm from the hub centre, with fixing holes."""
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    tip = (cx + ux * length, cy + uy * length)
    pts = [(cx + px * w0 / 2, cy + py * w0 / 2), (tip[0] + px * w1 / 2, tip[1] + py * w1 / 2),
           (tip[0] - px * w1 / 2, tip[1] - py * w1 / 2), (cx - px * w0 / 2, cy - py * w0 / 2)]
    s.add('<polygon points="' + " ".join(f"{x},{y}" for x, y in pts) + f'" fill="{WHITE}" stroke="{EDGE}" stroke-width="1.6" stroke-linejoin="round"/>')
    s.c(tip[0], tip[1], w1 / 2, WHITE, EDGE, 1.6)
    for i in range(holes):
        d = 24 + i * (length - 28) / max(holes - 1, 1)
        s.c(cx + ux * d, cy + uy * d, 2.3, "#495057")


def hub(s, cx, cy, r=18):
    s.c(cx, cy, r, WHITE, EDGE, 1.8)
    s.c(cx, cy, 6.5, "#dee2e6", "#495057", 1.2)
    s.c(cx, cy, 2.6, "#495057")


def horn(s, cx, cy, kind, L=62):
    angs = {"single": [0], "double": [0, 180], "cross": [0, 90, 180, 270]}[kind]
    for a in angs:
        arm(s, cx, cy, a, L if kind != "cross" or a in (0, 180) else L * 0.72)
    hub(s, cx, cy)


def servo_top(s, x, y):
    """MG90S seen from above: body, tabs, shaft with splines."""
    s.r(x - 24, y + 18, 24, 20, "#2f6db5", "#173a63", rx=3)
    s.r(x + 120, y + 18, 24, 20, "#2f6db5", "#173a63", rx=3)
    s.c(x - 12, y + 28, 3.5, "#ffffff")
    s.c(x + 132, y + 28, 3.5, "#ffffff")
    s.r(x, y, 120, 56, "#2f6db5", "#173a63", rx=5, sw=2)
    s.c(x + 30, y + 28, 15, "#ced4da", "#495057", 1.6)
    s.t(x + 80, y + 33, "MG90S", 12, "middle", "bold", "#ffffff")
    return x + 30, y + 28


def d_horns():
    s = S(1150, 760)
    s.title("What a servo horn looks like (MG90S)",
            "A small white/cream plastic arm that pushes onto the toothed shaft on top of the servo. 3 horns + 2–3 tiny screws come with each servo.")

    # ---- Row 1: the three horns, real-ish size
    s.t(30, 92, "1 · The horns in the servo's bag (seen from above)", 15, "start", "bold")
    items = [(170, "single", "Single arm", "1 arm on one side"),
             (500, "double", "Double arm", "straight bar, 2 arms"),
             (850, "cross", "Cross (4 arms)", "“+” shape, strongest grip")]
    for cx, kind, name, sub in items:
        horn(s, cx, 200, kind)
        s.t(cx, 300, name, 14, "middle", "bold")
        s.t(cx, 318, sub, 11.5, "middle", "normal", "#495057")
    # callouts on the cross horn
    s.line(850, 200, 960, 135, "#1971c2", 1.4)
    s.t(965, 132, "centre hole with teeth inside", 11, "start", "bold", "#1971c2")
    s.t(965, 147, "(pushes onto the servo shaft)", 10.5, "start", "normal", "#1971c2")
    s.line(898, 200, 975, 245, "#2f9e44", 1.4)
    s.t(980, 249, "small holes = where the", 11, "start", "bold", "#2f9e44")
    s.t(980, 264, "fork gets screwed on later", 11, "start", "bold", "#2f9e44")
    s.t(30, 345, "Real size: about 20–35 mm long, 2–3 mm thick. Usually white or cream plastic.", 11.5, "start", "normal", "#495057")

    # ---- Row 2: screws + servo top view
    s.t(30, 395, "2 · The tiny screws in the same bag", 15, "start", "bold")
    def screw(x, y, L, head, label, sub):
        s.r(x, y - head / 2, 8, head, "#adb5bd", "#495057", rx=2, sw=1.2)
        s.r(x + 8, y - 2.5, L, 5, "#ced4da", "#495057", rx=1, sw=1)
        for i in range(int(L / 5)):
            s.line(x + 10 + i * 5, y - 2.5, x + 12 + i * 5, y + 2.5, "#495057", 0.9)
        s.t(x, y + 28, label, 11.5, "start", "bold")
        s.t(x, y + 43, sub, 10.5, "start", "normal", "#495057")
    screw(40, 450, 22, 14, "Horn screw (1)", "through the horn's centre")
    screw(40, 535, 16, 10, "Small self-tapping (1–2)", "arm → fork, used later")

    s.t(430, 395, "3 · Where it goes: top of the servo", 15, "start", "bold")
    cx, cy = servo_top(s, 470, 440)
    # spline teeth
    for i in range(20):
        a = 2 * math.pi * i / 20
        s.line(cx + 8 * math.cos(a), cy + 8 * math.sin(a), cx + 12 * math.cos(a), cy + 12 * math.sin(a), "#495057", 1.2)
    s.c(cx, cy, 2.5, "#212529")
    s.line(cx, cy - 15, cx - 20, cy - 50, "#1971c2", 1.4)
    s.t(cx - 22, cy - 55, "toothed shaft (spline)", 11, "end", "bold", "#1971c2")
    # arrow to mounted version
    s.add(f'<polygon points="660,468 690,468 690,458 710,476 690,494 690,484 660,484" fill="#2f9e44"/>')
    s.t(685, 515, "push on", 11, "middle", "bold", "#2f9e44")
    cx2, cy2 = servo_top(s, 760, 440)
    s.c(cx2, cy2, 15, WHITE, EDGE, 1.2)
    for a in (0, 90, 180, 270):
        arm(s, cx2, cy2, a - 90, 54 if a in (0, 180) else 38)
    hub(s, cx2, cy2)
    s.t(cx2 + 30, 580, "cross horn fitted, pointing forward", 11.5, "middle", "bold")
    s.t(cx2 + 30, 596, "(only AFTER pressing T to centre the servo)", 10.5, "middle", "normal", C["batt"])

    # ---- Row 3: side view stack
    s.t(30, 640, "4 · Side view: how they stack", 15, "start", "bold")
    bx, by = 330, 690
    s.r(bx, by, 120, 50, "#2f6db5", "#173a63", rx=4)
    s.t(bx + 60, by + 31, "servo body", 11, "middle", "bold", "#ffffff")
    s.r(bx + 22, by - 10, 16, 10, "#ced4da", "#495057", rx=1)
    s.r(bx - 20, by - 17, 100, 7, WHITE, EDGE, rx=2)
    s.r(bx + 25, by - 33, 10, 16, "#adb5bd", "#495057", rx=1)
    s.t(bx + 90, by - 10, "← horn", 11, "start", "bold")
    s.t(bx + 40, by - 37, "← horn screw", 11, "start", "bold")
    s.t(bx + 140, by + 8, "← shaft", 11, "start", "bold", "#495057")
    s.note(640, 640, ["!Remember", "Try each horn on by hand only (no screw).", "Pick one type for all 4 servos (usually cross).",
                      "Keep each servo's horns + screws in its own bag."], col="#fff9db", border=C["yellow"], w=420)
    return s.svg()


if __name__ == "__main__":
    pathlib.Path(sys.argv[1]).write_text(d_horns(), encoding="utf-8")
