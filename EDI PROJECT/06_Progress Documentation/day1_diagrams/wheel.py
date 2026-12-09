import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from diagrams import S, C


def wheel_side(s, cx, cy, r=78, w=34):
    """Wheel seen edge-on (tyre as a rounded block) centred on the shaft line."""
    s.r(cx - w / 2, cy - r, w, 2 * r, "#2b2b2b", "#000", rx=10, sw=2)
    for i in range(9):
        yy = cy - r + 12 + i * 17
        s.line(cx - w / 2 + 3, yy, cx + w / 2 - 3, yy, "#495057", 2)
    s.r(cx - w / 2 + 6, cy - 22, w - 12, 44, "#ffd43b", "#a07d00", rx=4)


def shaft(s, x1, x2, y):
    s.r(min(x1, x2), y - 5, abs(x2 - x1), 10, "#ced4da", "#868e96", rx=2, sw=1.2)
    s.line(min(x1, x2) + 2, y - 2, max(x1, x2) - 2, y - 2, "#f8f9fa", 1.5)


def gearbox(s, x, y, w=150, h=70):
    s.r(x, y, w, h, "#f2c230", "#a07d00", rx=6, sw=2)
    s.t(x + w / 2, y + 30, "BO motor", 14, "middle", "bold", "#5c4300")
    s.t(x + w / 2, y + 48, "gearbox", 11, "middle", "normal", "#5c4300")
    s.r(x + 25, y - 26, 75, 26, "#ced4da", "#868e96", rx=6)
    s.t(x + 62, y - 9, "motor can", 9.5, "middle", "bold", "#495057")
    s.r(x + 100, y - 18, 8, 8, "#c9a227", "#7a5c00", rx=1)
    s.r(x + 100, y - 10, 8, 8, "#c9a227", "#7a5c00", rx=1)


def encoder_disc(s, cx, cy, r=34):
    s.r(cx - 3, cy - r, 6, 2 * r, "#212529", rx=2)
    for i in range(7):
        s.r(cx - 3, cy - r + 6 + i * 9, 6, 4, "#f8f9fa", rx=0)


def screw(s, x, y):
    s.r(x, y - 9, 12, 18, "#adb5bd", "#495057", rx=3, sw=1.2)
    s.r(x + 12, y - 3, 30, 6, "#ced4da", "#495057", rx=1, sw=1)
    for i in range(5):
        s.line(x + 15 + i * 6, y - 3, x + 18 + i * 6, y + 3, "#495057", 1)
    s.line(x + 6, y - 6, x + 6, y + 6, "#212529", 1.5)


def arrow(s, x1, y1, x2, y2, col="#e03131"):
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    bx, by = x2 - 12 * math.cos(ang), y2 - 12 * math.sin(ang)
    s.add(f'<line x1="{x1}" y1="{y1}" x2="{bx}" y2="{by}" stroke="{col}" stroke-width="3" stroke-dasharray="7 5"/>')
    p1 = (bx + 7 * math.sin(ang), by - 7 * math.cos(ang))
    p2 = (bx - 7 * math.sin(ang), by + 7 * math.cos(ang))
    s.add(f'<polygon points="{x2},{y2} {p1[0]},{p1[1]} {p2[0]},{p2[1]}" fill="{col}"/>')


def d_wheel():
    s = S(1150, 1000)
    s.title("Wheel attachment · BO motor + 65 mm wheel",
            "Exploded view: push the wheel along the red arrow, then fit the screw. The other shaft end is for the encoder disc.")

    # ---------- Panel 1: exploded side view
    s.t(30, 90, "1 · Side view (exploded)", 15, "start", "bold", "#1b2733")
    y = 250
    gx = 470
    gearbox(s, gx, y - 35)
    shaft(s, gx - 45, gx, y)            # wheel-side shaft (left)
    shaft(s, gx + 150, gx + 195, y)      # encoder-side shaft (right)
    # wheel pulled away on the left
    wheel_side(s, 250, y)
    screw(s, 60, y)
    arrow(s, 110, y + 110, 410, y + 110)
    s.t(260, y + 132, "push the wheel on until ~1 mm from the gearbox", 11.5, "middle", "bold", C["batt"])
    arrow(s, 112, y - 2, 225, y - 2, "#1971c2")
    s.t(40, y - 52, "screw goes into the shaft-end hole", 11, "start", "bold", "#1971c2")
    # encoder disc floating on the right
    encoder_disc(s, gx + 260, y)
    arrow(s, gx + 245, y + 60, gx + 200, y + 60, "#2f9e44")
    s.t(gx + 262, y + 55, "encoder disc (later)", 11, "start", "bold", "#2f9e44")
    s.t(gx + 262, y + 72, "goes on the other end", 11, "start", "normal", "#2f9e44")
    # labels
    s.t(gx - 22, y - 16, "shaft", 10.5, "middle", "bold", "#495057")
    s.t(gx + 172, y - 16, "shaft", 10.5, "middle", "bold", "#495057")
    s.t(250, y - 92, "65 mm wheel", 13, "middle", "bold")
    s.t(250, y + 98, "hub (yellow)", 10.5, "middle", "normal", "#5c4300")
    s.t(55, y + 28, "self-tapping", 10, "start", "normal", "#495057")
    s.t(55, y + 41, "screw", 10, "start", "normal", "#495057")
    s.callout(250, y - 120, 1)
    s.callout(85, y - 85, 2)
    s.callout(gx + 260, y - 60, 3)

    # ---------- Panel 2: shaft end + hub hole (D shape)
    s.t(30, 450, "2 · Match the shapes: shaft end vs hub hole", 15, "start", "bold", "#1b2733")
    cy = 570
    # shaft end view: D-D shape (circle with two flats)
    s.add(f'<clipPath id="dd"><rect x="{180 - 30}" y="{cy - 40}" width="60" height="80"/></clipPath>')
    s.add(f'<circle cx="180" cy="{cy}" r="40" fill="#ced4da" stroke="#495057" stroke-width="2" clip-path="url(#dd)"/>')
    s.line(150, cy - 26, 150, cy + 26, "#495057", 2)
    s.line(210, cy - 26, 210, cy + 26, "#495057", 2)
    s.c(180, cy, 5, "#495057")
    s.t(180, cy + 70, "motor shaft end", 12, "middle", "bold")
    s.t(180, cy + 86, "round with 2 flat sides", 11, "middle", "normal", "#495057")
    s.t(195, cy + 4, "", 10)
    s.t(240, cy - 34, "small hole = screw goes here", 10.5, "start", "bold", "#1971c2")
    s.line(236, cy - 38, 186, cy - 4, "#1971c2", 1.5)
    # hub view
    hx = 520
    s.c(hx, cy, 78, "#2b2b2b", "#000", 2)
    s.c(hx, cy, 52, "#ffd43b", "#a07d00", 2)
    for a in range(6):
        import math
        ang = a * math.pi / 3
        s.line(hx + 14 * math.cos(ang), cy + 14 * math.sin(ang), hx + 48 * math.cos(ang), cy + 48 * math.sin(ang), "#e0b000", 4)
    s.add(f'<clipPath id="dd2"><rect x="{hx - 11}" y="{cy - 15}" width="22" height="30"/></clipPath>')
    s.add(f'<circle cx="{hx}" cy="{cy}" r="15" fill="#ffffff" stroke="#212529" stroke-width="2" clip-path="url(#dd2)"/>')
    s.line(hx - 11, cy - 10, hx - 11, cy + 10, "#212529", 2)
    s.line(hx + 11, cy - 10, hx + 11, cy + 10, "#212529", 2)
    s.t(hx, cy + 104, "wheel hub, seen from the motor side", 12, "middle", "bold")
    s.t(hx, cy + 120, "same D-D hole: turn the wheel until the flats line up", 11, "middle", "normal", "#495057")
    arrow(s, 260, cy + 10, 420, cy + 10, "#2f9e44")
    s.t(340, cy + 2, "match", 11, "middle", "bold", "#2f9e44")
    s.note(720, 480, ["!Do", "Hold the GEARBOX, not the motor can.", "Push straight, rock gently if tight.",
                      "Screw: snug, not forced.", "", "!Don't", "Hammer the wheel (cracks the gearbox).",
                      "Push it fully against the gearbox (rubs).", "Remove/refit many times (hole gets loose)."],
           col="#f8f9fa", border="#adb5bd", w=380)

    # ---------- Panel 3: top view of the bench / rover
    s.t(30, 760, "3 · Top view: which side gets the wheel", 15, "start", "bold", "#1b2733")
    bx, by, bw, bh = 400, 790, 340, 190
    s.r(bx, by, bw, bh, "#f1f3f5", "#868e96", rx=8, sw=2)
    s.t(bx + bw / 2, by + bh / 2 + 5, "base / chassis", 13, "middle", "bold", "#868e96")
    s.t(bx + bw / 2, by - 8, "FRONT ↑", 12, "middle", "bold", C["batt"])
    for (mx, my, name, left) in ((bx + 20, by + 18, "FL", True), (bx + bw - 120, by + 18, "FR", False),
                                 (bx + 20, by + bh - 52, "RL", True), (bx + bw - 120, by + bh - 52, "RR", False)):
        s.r(mx, my, 100, 34, "#f2c230", "#a07d00", rx=4)
        s.t(mx + 50, my + 22, name + " motor", 11, "middle", "bold", "#5c4300")
        if left:
            s.r(mx - 52, my - 10, 26, 54, "#2b2b2b", rx=6)      # wheel outside (left)
            s.r(mx - 26, my + 14, 26, 6, "#ced4da", "#868e96", rx=1)
            s.r(mx + 100, my + 14, 18, 6, "#ced4da", "#868e96", rx=1)
            s.r(mx + 116, my + 2, 5, 30, "#212529", rx=1)        # encoder disc inside
        else:
            s.r(mx + 126, my - 10, 26, 54, "#2b2b2b", rx=6)
            s.r(mx + 100, my + 14, 26, 6, "#ced4da", "#868e96", rx=1)
            s.r(mx - 18, my + 14, 18, 6, "#ced4da", "#868e96", rx=1)
            s.r(mx - 21, my + 2, 5, 30, "#212529", rx=1)
    s.t(bx - 60, by + bh / 2 + 5, "wheels OUTSIDE ←", 11.5, "end", "bold")
    s.t(bx + bw / 2, by + bh + 18, "encoder discs INSIDE (towards the middle)", 11, "middle", "bold", "#2f9e44")
    s.note(790, 800, ["!Same on all 4 motors:", "wheel on the outer shaft end,", "encoder disc on the inner end.",
                      "Later each motor sits in its", "steering fork: check the fork", "before fixing wheels for good."],
           col="#e7f5ff", border=C["blue"], w=330)
    s.note(30, 800, ["!Check after fitting:", "Spin by hand: no wobble.", "Hold motor, twist tyre:", "wheel must not slip."],
           col="#ebfbee", border=C["green"], w=230)
    return s.svg()


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    out.write_text(d_wheel(), encoding="utf-8")
