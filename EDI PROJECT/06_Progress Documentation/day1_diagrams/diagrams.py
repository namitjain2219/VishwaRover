"""SVG wiring diagrams for the Vishwa Rover Day 1 guide. Each function returns an <svg> string."""
from __future__ import annotations

FONT = "Segoe UI, Arial, sans-serif"
C = dict(batt="#e03131", v5="#f08c00", v6="#c2255c", v33="#ae3ec9", gnd="#212529",
         blue="#1971c2", green="#2f9e44", yellow="#e8b100", cyan="#1098ad", violet="#7048e8",
         teal="#0c8599", brown="#8d5524", grey="#868e96", orange="#fd7e14", white="#f8f9fa")
PCB_BLUE, PCB_PURPLE, PCB_DARK = "#1c5aa6", "#5f3dc4", "#1b2733"


class S:
    def __init__(self, w, h):
        self.w, self.h, self.items = w, h, []

    def add(self, s):
        self.items.append(s)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="100%" style="font-family:{FONT}">'
                f'<rect width="{self.w}" height="{self.h}" fill="#ffffff"/>' + "".join(self.items) + "</svg>")

    # --- primitives
    def t(self, x, y, s, size=12, anchor="start", weight="normal", fill="#212529", italic=False):
        st = ' font-style="italic"' if italic else ""
        s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{st}>{s}</text>')

    def r(self, x, y, w, h, fill, stroke="none", rx=4, sw=1.5, extra=""):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')

    def c(self, x, y, rad, fill, stroke="none", sw=1.5):
        self.add(f'<circle cx="{x}" cy="{y}" r="{rad}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def line(self, x1, y1, x2, y2, col="#212529", sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round"{d}/>')

    def wire(self, pts, col, sw=3.2, dots=True, label=None, lpos=None):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        self.add(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{sw + 2.4}" stroke-linejoin="round" stroke-linecap="round"/>')
        self.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>')
        if dots:
            for (x, y) in (pts[0], pts[-1]):
                self.c(x, y, 3.6, col, "#ffffff", 1.2)
        if label:
            x, y = lpos if lpos else pts[len(pts) // 2]
            self.pill(x, y, label, col)

    def pill(self, x, y, s, col, size=10.5, fg="#ffffff"):
        w = 7 + len(str(s)) * size * 0.56
        self.r(x - w / 2, y - 9, w, 17, col, "#ffffff", rx=8, sw=1)
        self.t(x, y + 3.8, s, size, "middle", "bold", fg)

    def tag(self, x, y, s, col, anchor="start", size=11):
        """Rail tag (flag shape) - 'connect this to the rail'."""
        w = 12 + len(s) * size * 0.58
        if anchor == "start":
            pts = f"{x},{y} {x + 9},{y - 10} {x + w},{y - 10} {x + w},{y + 10} {x + 9},{y + 10}"
            tx = x + 9 + (w - 9) / 2
        else:
            pts = f"{x},{y} {x - 9},{y - 10} {x - w},{y - 10} {x - w},{y + 10} {x - 9},{y + 10}"
            tx = x - 9 - (w - 9) / 2
        self.add(f'<polygon points="{pts}" fill="{col}" stroke="#ffffff" stroke-width="1"/>')
        self.t(tx, y + 4, s, size, "middle", "bold", "#ffffff")

    def callout(self, x, y, n):
        self.c(x, y, 11, "#fa5252", "#ffffff", 2)
        self.t(x, y + 4.5, n, 12, "middle", "bold", "#ffffff")

    def note(self, x, y, lines, w=None, col="#fff4e6", border="#f08c00", size=11.5):
        w = w or max(len(l) for l in lines) * size * 0.55 + 20
        h = len(lines) * (size + 5) + 12
        self.r(x, y, w, h, col, border, rx=6, sw=1.4)
        for i, l in enumerate(lines):
            bold = l.startswith("!")
            self.t(x + 10, y + 18 + i * (size + 5), l.lstrip("!"), size, "start", "bold" if bold else "normal")

    def title(self, s, sub=None):
        self.t(20, 28, s, 17, "start", "bold", "#1b2733")
        if sub:
            self.t(20, 48, sub, 12, "start", "normal", "#5c677d")

    def legend(self, x, y, entries):
        for i, (col, name) in enumerate(entries):
            yy = y + i * 19
            self.line(x, yy, x + 26, yy, col, 4)
            self.t(x + 34, yy + 4, name, 11.5)


def route(a, b, lane_x):
    return [a, (lane_x, a[1]), (lane_x, b[1]), b]


# ---------------------------------------------------------------- components
LEFT = ["EN", "VP (36)", "VN (39)", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
RIGHT = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2 (17)", "RX2 (16)", "D4", "D2", "D15", "GND", "3V3"]


def esp32(s, x, y, hi=None, pitch=27):
    """30-pin ESP32 DevKit (DOIT style). Returns {label: (x, y)} at the pin tips."""
    hi = hi or {}
    w = 230
    h = 132 + 14 * pitch + 92
    s.r(x, y, w, h, PCB_DARK, "#0b1218", rx=10, sw=2)
    # WROOM metal can + antenna
    s.r(x + 45, y + 10, w - 90, 18, "#0b1218", rx=3)
    for i in range(6):
        s.line(x + 55 + i * 22, y + 14, x + 55 + i * 22, y + 24, "#c9a227", 3)
    s.r(x + 42, y + 32, w - 84, 82, "#c9ced6", "#868e96", rx=4)
    s.t(x + w / 2, y + 66, "ESP32", 15, "middle", "bold", "#343a40")
    s.t(x + w / 2, y + 84, "WROOM-32", 11, "middle", "normal", "#495057")
    # USB + buttons
    s.r(x + w / 2 - 26, y + h - 22, 52, 30, "#adb5bd", "#495057", rx=3)
    s.t(x + w / 2, y + h - 4, "USB", 10, "middle", "bold", "#212529")
    for bx, name in ((x + 28, "EN"), (x + w - 52, "BOOT")):
        s.r(bx, y + h - 46, 24, 18, "#dee2e6", "#495057", rx=3)
        s.c(bx + 12, y + h - 37, 5, "#343a40")
        s.t(bx + 12, y + h - 52, name, 9.5, "middle", "bold", "#f8f9fa")
    s.c(x + 75, y + h - 72, 4, "#4dabf7")  # on-board LED (GPIO 2)
    s.t(x + 83, y + h - 69, "blue LED (GPIO 2)", 9, "start", "normal", "#a5d8ff")
    pins = {}
    top = y + 132
    for side, names in (("L", LEFT), ("R", RIGHT)):
        for i, n in enumerate(names):
            py = top + i * pitch
            px = x if side == "L" else x + w
            col = hi.get(n)
            s.r(px - 7, py - 7, 14, 14, "#f1c40f" if not col else col, "#7a5c00", rx=2, sw=1)
            lx = x + 14 if side == "L" else x + w - 14
            s.t(lx, py + 4.5, n, 12, "start" if side == "L" else "end", "bold" if col else "normal",
                "#ffffff" if col else "#ced4da")
            pins[(side, n)] = (px - 10 if side == "L" else px + 10, py)
    return pins


def module(s, x, y, w, h, title, pins, side="L", color=PCB_BLUE, sub=None, pitch=26, first=None, label_col="#ffffff"):
    """Generic breakout board with pins on one side. Returns {pin: (x, y)} at pin tips."""
    s.r(x, y, w, h, color, "#0b1218", rx=6, sw=1.6)
    for hx, hy in ((x + 8, y + 8), (x + w - 8, y + 8), (x + 8, y + h - 8), (x + w - 8, y + h - 8)):
        s.c(hx, hy, 3.4, "#dee2e6", "#495057", 1)
    out = {}
    n = len(pins)
    start = first if first is not None else y + (h - (n - 1) * pitch) / 2
    for i, p in enumerate(pins):
        if side in ("L", "R"):
            py = start + i * pitch
            px = x if side == "L" else x + w
            s.r(px - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
            s.t(px + 12 if side == "L" else px - 12, py + 4.5, p, 11.5, "start" if side == "L" else "end", "bold", label_col)
            out[p] = (px - 9 if side == "L" else px + 9, py)
        else:  # B or T
            px = start + i * pitch
            py = y + h if side == "B" else y
            s.r(px - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
            s.add(f'<text x="{px + 4}" y="{py - 12 if side == "B" else py + 14}" font-size="11" fill="{label_col}" font-weight="bold" '
                  f'transform="rotate(-90 {px + 4} {py - 12 if side == "B" else py + 14})" text-anchor="{"start" if side == "B" else "end"}">{p}</text>')
            out[p] = (px, py + 9 if side == "B" else py - 9)
    return out


def resistor(s, x1, y1, x2, y2, bands=("#8d5524", "#212529", "#e03131", "#c9a227"), label=None):
    """Resistor between two points (horizontal or vertical) with colour bands."""
    s.line(x1, y1, x2, y2, "#868e96", 2.4)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    horiz = abs(x2 - x1) > abs(y2 - y1)
    bw, bh = (44, 16) if horiz else (16, 44)
    s.r(mx - bw / 2, my - bh / 2, bw, bh, "#e9d8a6", "#8a7a4a", rx=7, sw=1.2)
    for i, b in enumerate(bands):
        off = -14 + i * 8 + (4 if i == 3 else 0)
        if horiz:
            s.r(mx + off - 2, my - 8, 4.5, 16, b, rx=0)
        else:
            s.r(mx - 8, my + off - 2, 16, 4.5, b, rx=0)
    if label:
        if horiz:
            s.t(mx, my - 14, label, 11.5, "middle", "bold")
        else:
            s.t(mx + 14, my + 4, label, 11.5, "start", "bold")


def cap_ceramic(s, x, y, label="0.1 µF (104)"):
    s.add(f'<ellipse cx="{x}" cy="{y}" rx="13" ry="11" fill="#e8a33d" stroke="#9c6b1a" stroke-width="1.4"/>')
    s.t(x, y + 4, "104", 8.5, "middle", "bold", "#5c3d0a")
    if label:
        s.t(x + 18, y + 4, label, 11, "start", "bold")


def cap_elec(s, x, y, label="1000 µF 16 V", horizontal=False):
    """Electrolytic cap body centred at x,y (vertical): + on top, stripe (−) at bottom side."""
    s.r(x - 13, y - 20, 26, 40, "#1c3f94", "#0b1f4d", rx=5, sw=1.4)
    s.r(x + 4, y - 20, 7, 40, "#adb5bd", rx=2)
    s.t(x + 7.5, y + 15, "−", 12, "middle", "bold", "#212529")
    s.t(x - 4, y - 6, "+", 12, "middle", "bold", "#ffffff")
    if label:
        s.t(x + 20, y + 4, label, 11, "start", "bold")


def battery(s, x, y):
    s.r(x, y, 150, 76, "#2b8a3e", "#1b4d24", rx=10, sw=2)
    s.r(x + 8, y + 8, 134, 28, "#37b24d", rx=6)
    s.r(x + 8, y + 40, 134, 28, "#37b24d", rx=6)
    s.t(x + 75, y + 27, "2S Li-ion 2500 mAh", 11.5, "middle", "bold", "#ffffff")
    s.t(x + 75, y + 59, "7.4 V nominal · 8.4 V full", 10.5, "middle", "bold", "#ffffff")
    return {"+": (x + 150, y + 22), "-": (x + 150, y + 56)}


def fuse(s, x, y):
    s.r(x - 30, y - 11, 60, 22, "#e9ecef", "#495057", rx=11, sw=1.5)
    s.line(x - 22, y, x + 22, y, "#c92a2a", 2)
    s.t(x, y - 16, "3 A FUSE", 11, "middle", "bold")
    return (x - 30, y), (x + 30, y)


def switch(s, x, y):
    s.r(x - 26, y - 16, 52, 32, "#343a40", "#212529", rx=5)
    s.r(x - 18, y - 9, 36, 18, "#e03131", rx=3)
    s.t(x, y + 4, "I / O", 10, "middle", "bold", "#ffffff")
    s.t(x, y - 22, "ON/OFF", 11, "middle", "bold")
    return (x - 26, y), (x + 26, y)


def motor(s, x, y, name=None, scale=1.0):
    """BO motor seen from the side: yellow gearbox + silver can, tabs at the can end. Returns tab tips."""
    k = scale
    s.r(x, y, 90 * k, 46 * k, "#f2c230", "#a07d00", rx=5 * k)
    s.c(x + 14 * k, y + 23 * k, 8 * k, "#ffffff", "#a07d00")
    s.r(x + 10.5 * k, y + 19.5 * k, 7 * k, 7 * k, "#ced4da", rx=1)
    s.r(x + 90 * k, y + 6 * k, 46 * k, 34 * k, "#ced4da", "#868e96", rx=8 * k)
    a = (x + 140 * k, y + 13 * k)
    b = (x + 140 * k, y + 33 * k)
    for tx, ty in (a, b):
        s.r(tx - 6 * k, ty - 4 * k, 10 * k, 8 * k, "#c9a227", "#7a5c00", rx=1)
    if name:
        s.t(x + 56 * k, y + 27 * k, name, 10 * k, "middle", "bold", "#5c4300")
    return (a[0] + 4 * k, a[1]), (b[0] + 4 * k, b[1])


def servo(s, x, y, name):
    s.r(x, y, 110, 52, "#2f6db5", "#173a63", rx=5)
    s.r(x - 14, y + 18, 14, 16, "#2f6db5", "#173a63", rx=2)
    s.r(x + 110, y + 18, 14, 16, "#2f6db5", "#173a63", rx=2)
    s.c(x + 30, y + 26, 13, "#e9ecef", "#495057")
    s.c(x + 30, y + 26, 4, "#495057")
    s.t(x + 72, y + 22, "MG90S", 11, "middle", "bold", "#ffffff")
    s.t(x + 72, y + 40, name, 13, "middle", "bold", "#ffe066")
    return x + 110 + 14, y + 26


def hcsr04(s, x, y):
    s.r(x, y, 180, 120, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    for cx in (x + 48, x + 132):
        s.c(cx, y + 48, 34, "#ced4da", "#868e96", 2)
        s.c(cx, y + 48, 24, "#495057")
        s.c(cx, y + 48, 18, "#343a40")
    s.t(x + 90, y + 104, "HC-SR04", 12, "middle", "bold", "#ffffff")
    return x, y


def xl4015(s, x, y, w=150, h=110):
    s.r(x, y, w, h, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    s.r(x + 30, y + 14, 70, 32, "#111", "#495057", rx=3)
    s.t(x + 65, y + 38, "6.00", 20, "middle", "bold", "#ff6b6b")
    s.r(x + 108, y + 18, 26, 26, "#dee2e6", "#495057", rx=3)
    s.t(x + 121, y + 58, "button", 9, "middle", "normal", "#ffffff")
    s.r(x + 32, y + 58, 22, 12, "#c9a227", "#7a5c00", rx=2)
    s.t(x + 43, y + 82, "adjust screw", 9, "middle", "normal", "#ffffff")
    s.t(x + w / 2, y + h - 8, "XL4015 + voltmeter", 11, "middle", "bold", "#ffffff")


def ubec(s, x, y, w=120, h=70):
    s.r(x, y, w, h, "#2b2b2b", "#000", rx=10, sw=1.6)
    s.t(x + w / 2, y + 30, "UBEC", 15, "middle", "bold", "#ffffff")
    s.t(x + w / 2, y + 50, "5 V · 3 A", 12, "middle", "bold", "#ffd43b")


def speed_sensor(s, x, y, name):
    s.r(x, y, 110, 64, PCB_BLUE, "#0b1218", rx=5, sw=1.4)
    s.r(x + 62, y - 30, 40, 52, "#212529", rx=3)
    s.r(x + 77, y - 30, 10, 40, "#ffffff", rx=1)
    s.t(x + 30, y + 40, name, 13, "middle", "bold", "#ffe066")
    s.c(x + 20, y + 14, 4, "#ff6b6b")
    s.t(x + 30, y + 17, "LED", 8.5, "start", "normal", "#ffffff")


# ---------------------------------------------------------------- diagrams
def d_breadboard():
    s = S(1000, 420)
    s.title("Diagram 0 · How a breadboard works", "Holes in the same short column (5 holes) are joined. The long rows at the edges are the power rails.")
    x0, y0, W, H = 60, 70, 880, 300
    s.r(x0, y0, W, H, "#f8f9fa", "#adb5bd", rx=8, sw=2)
    for ry, col, lab in ((y0 + 18, C["batt"], "+"), (y0 + 40, C["blue"], "−"), (y0 + H - 40, C["batt"], "+"), (y0 + H - 18, C["blue"], "−")):
        s.line(x0 + 30, ry - 9, x0 + W - 30, ry - 9, col, 2)
        for i in range(40):
            s.r(x0 + 40 + i * 20.5, ry - 4, 6, 6, "#495057", rx=1)
        s.t(x0 + 16, ry + 3, lab, 15, "middle", "bold", col)
    s.r(x0 + 10, y0 + H / 2 - 7, W - 20, 14, "#dee2e6", rx=2)
    s.t(x0 + W / 2, y0 + H / 2 + 4, "centre gap: the two halves are NOT joined across it", 11, "middle", "bold", "#495057")
    for half, yy in ((0, y0 + 64), (1, y0 + H / 2 + 14)):
        for col in range(40):
            for row in range(5):
                s.r(x0 + 40 + col * 20.5, yy + row * 13, 6, 6, "#868e96", rx=1)
    s.r(x0 + 38 + 5 * 20.5, y0 + 60, 10, 66, "none", C["green"], rx=3, sw=2.5)
    s.note(x0 + 5 * 20.5 + 60, y0 + 64, ["!These 5 holes are joined", "(one column, one half)"], col="#ebfbee", border=C["green"])
    s.r(x0 + 30, y0 + 8, 420, 22, "none", C["batt"], rx=4, sw=2.5)
    s.note(x0 + 470, y0 + 4, ["!A whole rail row is joined along its length"], col="#fff5f5", border=C["batt"])
    s.note(x0 + 560, y0 + 178, ["!The ESP32 sits ACROSS the centre gap,", "so each of its pins gets its own column."], col="#e7f5ff", border=C["blue"])
    return s.svg()


def d_overview():
    s = S(1000, 560)
    s.title("Diagram 1 · The whole system at a glance", "Thick lines carry power, thin coloured lines carry signals from the ESP32.")
    # laptop
    s.r(40, 80, 150, 95, "#343a40", "#212529", rx=8)
    s.r(52, 90, 126, 70, "#74c0fc", rx=3)
    s.t(115, 132, "LAPTOP", 14, "middle", "bold", "#1b2733")
    s.r(25, 175, 180, 12, "#495057", rx=4)
    # esp32 block
    s.r(390, 70, 200, 120, PCB_DARK, "#0b1218", rx=10, sw=2)
    s.r(430, 80, 120, 50, "#c9ced6", rx=4)
    s.t(490, 110, "ESP32", 16, "middle", "bold", "#343a40")
    s.t(490, 160, "the brain", 12, "middle", "normal", "#ced4da")
    s.wire([(190, 128), (390, 128)], C["grey"], 5, label="USB cable (power + data)", lpos=(290, 112))
    # battery chain
    p = battery(s, 30, 300)
    f1, f2 = fuse(s, 250, 322)
    w1, w2 = switch(s, 350, 322)
    s.wire([p["+"], f1], C["batt"], 5, dots=False)
    s.wire([f2, w1], C["batt"], 5, dots=False)
    s.r(410, 300, 30, 230, "#ffe3e3", C["batt"], rx=6, sw=2)
    s.t(425, 292, "BATT+", 11, "middle", "bold", C["batt"])
    s.wire([w2, (410, 322)], C["batt"], 5, dots=False)
    s.r(940, 300, 30, 230, "#e9ecef", C["gnd"], rx=6, sw=2)
    s.t(955, 292, "GND", 11, "middle", "bold")
    s.wire([p["-"], (200, 356), (200, 545), (955, 545), (955, 530)], C["gnd"], 5, dots=False)
    rows = [("DRV8833 #1", "front motors FL + FR", PCB_PURPLE, 320, None),
            ("DRV8833 #2", "rear motors RL + RR", PCB_PURPLE, 375, None),
            ("UBEC 5 V", "→ 5 V rail: HC-SR04", "#2b2b2b", 430, C["v5"]),
            ("XL4015 6 V", "→ 6 V rail: 4 servos", PCB_BLUE, 485, C["v6"])]
    for name, what, colr, yy, outc in rows:
        s.wire([(440, yy), (500, yy)], C["batt"], 4, dots=False)
        s.r(500, yy - 20, 130, 40, colr, "#0b1218", rx=5)
        s.t(565, yy + 5, name, 12, "middle", "bold", "#ffffff")
        s.wire([(630, yy), (700, yy)], outc or C["grey"], 4, dots=False)
        s.t(708, yy + 5, what, 12.5, "start", "bold")
        s.wire([(565, yy + 20), (565, yy + 26), (940, yy + 26)], C["gnd"], 1.8, dots=False)
    # signals
    for i, (txt, col) in enumerate((("GPIO 25 26 27 14 → DRV #1", C["blue"]), ("GPIO 32 33 4 13 → DRV #2", C["green"]),
                                    ("GPIO 18 / 19 ↔ HC-SR04", C["cyan"]), ("GPIO 5 16 17 15 → servos", C["violet"]),
                                    ("GPIO 21 / 22 ↔ MPU-6050 gyro", C["teal"]), ("GPIO 34 35 39 23 ← speed sensors", C["brown"]))):
        yy = 214 + i * 13
        pass
    s.note(615, 70, ["!ESP32 pins (signals):", "25 26 27 14 → DRV8833 #1", "32 33 4 13 → DRV8833 #2", "18 / 19 → HC-SR04 (19 via divider)",
                     "5 16 17 15 → servos FL FR RL RR", "21 / 22 → MPU-6050 gyro", "34 35 39 23 ← speed sensors",
                     "3V3 pin → gyro, speed sensors, DRV EEP"], col="#f1f3f5", border="#adb5bd", size=11.5)
    s.wire([(490, 190), (490, 230), (205, 230), (205, 270)], C["gnd"], 2.4, dots=False)
    s.t(212, 262, "ESP32 GND joins the GND rail", 11, "start", "bold")
    s.legend(40, 230, [(C["batt"], "battery + (7.4–8.4 V)"), (C["gnd"], "ground (−)")])
    return s.svg()


def d_power():
    s = S(1150, 640)
    s.title("Diagram 2 · Power wiring", "Battery → fuse → switch → + bar. Every black wire goes to the GND bar. Outputs go to the 5 V and 6 V rails.")
    p = battery(s, 25, 270)
    f1, f2 = fuse(s, 245, 150)
    w1, w2 = switch(s, 345, 150)
    s.wire([p["+"], (205, 292), (205, 150), f1], C["batt"], 5)
    s.wire([f2, w1], C["batt"], 5)
    s.wire([w2, (430, 150), (430, 110), (450, 110)], C["batt"], 5)
    s.r(450, 98, 670, 24, "#ffe3e3", C["batt"], rx=5, sw=2)
    s.t(785, 115, "+ BAR (terminal block)  ·  7.4–8.4 V", 12, "middle", "bold", C["batt"])
    s.r(450, 568, 670, 24, "#e9ecef", C["gnd"], rx=5, sw=2)
    s.t(785, 585, "GND BAR (terminal block)  ·  every black wire ends here", 12, "middle", "bold")
    s.wire([p["-"], (215, 326), (215, 580), (450, 580)], C["gnd"], 5)
    s.callout(160, 250, 1)
    s.callout(245, 120, 2)
    s.callout(345, 118, 3)
    devs = [(480, "DRV8833 #1", PCB_PURPLE, "VCC (VM)", "GND", "→ front motors"),
            (650, "DRV8833 #2", PCB_PURPLE, "VCC (VM)", "GND", "→ rear motors"),
            (820, "UBEC", "#2b2b2b", "IN red", "IN black", None),
            (990, "XL4015", PCB_BLUE, "IN+", "IN−", None)]
    for i, (x, name, colr, vin, gnd, out) in enumerate(devs):
        y = 250
        s.r(x, y, 110, 150, colr, "#0b1218", rx=6, sw=1.6)
        s.t(x + 55, y + 70, name, 13, "middle", "bold", "#ffffff")
        if name == "XL4015":
            s.r(x + 20, y + 84, 70, 26, "#111", rx=3)
            s.t(x + 55, y + 103, "6.00", 17, "middle", "bold", "#ff6b6b")
        if name == "UBEC":
            s.t(x + 55, y + 92, "5 V out", 12, "middle", "bold", "#ffd43b")
        s.t(x + 55, y + 22, vin, 10.5, "middle", "bold", "#ffffff")
        s.t(x + 55, y + 140, gnd, 10.5, "middle", "bold", "#ffffff")
        s.wire([(x + 55, 122), (x + 55, y)], C["batt"], 4)
        s.wire([(x + 55, y + 150), (x + 55, 568)], C["gnd"], 4)
        if out:
            s.t(x + 55, y + 168 if False else y - 12, "", 10)
            s.t(x + 55, y + 118, out, 10.5, "middle", "bold", "#e5dbff")
    # caps on DRV #1 and #2
    cap_elec(s, 615, 330, None)
    s.wire([(615, 122), (615, 310)], C["batt"], 2.4, dots=True)
    s.wire([(615, 350), (615, 568)], C["gnd"], 2.4, dots=True)
    s.t(598, 384, "1000 µF", 10.5, "end", "bold")
    s.t(598, 398, "stripe → GND", 10, "end", "normal", "#c92a2a")
    for cx in (600, 770):
        pass
    cap_ceramic(s, 770, 480, None)
    s.wire([(770, 122), (770, 469)], C["batt"], 2, dots=True)
    s.wire([(770, 491), (770, 568)], C["gnd"], 2, dots=True)
    s.t(752, 512, "0.1 µF", 10.5, "end", "bold")
    cap_ceramic(s, 600, 480, None)
    s.wire([(600, 491), (600, 520)], C["gnd"], 1.6, dots=False)
    s.t(560, 470, "0.1 µF", 10.5, "end", "bold")
    # outputs
    s.wire([(930, 300), (950, 300), (950, 440), (965, 440)], C["v5"], 4)
    s.tag(965, 440, "5 V RAIL", C["v5"])
    s.t(948, 460, "UBEC OUT red", 10, "end", "bold", C["v5"])
    s.wire([(1100, 300), (1130, 300), (1130, 500)], C["v6"], 4, dots=False)
    s.tag(1130, 512, "6 V RAIL", C["v6"], "end")
    s.t(1060, 470, "XL4015 OUT+", 10, "end", "bold", C["v6"])
    cap_elec(s, 1060, 520, None)
    s.t(1040, 545, "1000 µF on OUT", 10, "end", "bold")
    s.callout(1010, 232, 4)
    s.callout(840, 232, 5)
    s.legend(30, 440, [(C["batt"], "battery + (7.4–8.4 V)"), (C["gnd"], "GND (−)"), (C["v5"], "5 V rail (from UBEC)"), (C["v6"], "6 V servo rail (from XL4015)")])
    s.note(30, 525, ["!ESP32: powered by USB on Day 1.", "Join its GND pin to the GND bar."], col="#e7f5ff", border=C["blue"])
    return s.svg()


def esp_scene(title, sub, hi, h=720):
    s = S(1150, h)
    s.title(title, sub)
    pins = esp32(s, 460, 70, hi)
    return s, pins


def d_ultrasonic():
    s, P = esp_scene("Diagram 3 · HC-SR04 ultrasonic sensor + voltage divider",
                     "ECHO gives 5 V; the two resistors bring it down to about 3.3 V before it reaches GPIO 19.",
                     {"D19": C["cyan"], "D18": C["green"], "GND": C["gnd"]})
    hx, hy = 930, 140
    s.r(hx, hy, 180, 230, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    for cy in (hy + 60, hy + 150):
        s.c(hx + 105, cy, 36, "#ced4da", "#868e96", 2)
        s.c(hx + 105, cy, 26, "#495057")
        s.c(hx + 105, cy, 19, "#343a40")
    s.t(hx + 105, hy + 222, "HC-SR04", 12, "middle", "bold", "#ffffff")
    pins = {}
    for i, n in enumerate(["VCC", "TRIG", "ECHO", "GND"]):
        py = hy + 60 + i * 34
        s.r(hx - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(hx + 12, py + 4.5, n, 11.5, "start", "bold", "#ffffff")
        pins[n] = (hx - 9, py)
    s.wire([pins["VCC"], (880, pins["VCC"][1]), (880, 110)], C["v5"], 3.4, dots=False)
    s.tag(880, 100, "5 V RAIL", C["v5"], "end")
    s.wire([pins["TRIG"], (850, pins["TRIG"][1]), (850, P[("R", "D18")][1]), P[("R", "D18")]], C["green"], label="TRIG → D18", lpos=(780, P[("R", "D18")][1]))
    ex, ey = pins["ECHO"]
    node = (790, ey)
    resistor(s, ex, ey, 830, ey, label=None)
    s.wire([(ex, ey), (900, ey)], C["cyan"], 3.2, dots=False)
    resistor(s, 900, ey, 820, ey, label="1 kΩ")
    s.wire([(820, ey), node], C["cyan"], 3.2, dots=False)
    s.c(node[0], node[1], 6, C["cyan"], "#ffffff", 1.5)
    s.wire([node, (760, ey), (760, P[("R", "D19")][1]), P[("R", "D19")]], C["cyan"], label="→ D19 (≈3.3 V)", lpos=(700, P[("R", "D19")][1] - 2))
    resistor(s, node[0], ey, node[0], ey + 70, label="1 kΩ")
    resistor(s, node[0], ey + 70, node[0], ey + 140, label="1 kΩ")
    s.t(node[0] + 14, ey + 160, "two 1 kΩ = 2 kΩ", 11, "start", "bold", "#495057")
    gy = P[("R", "GND")][1]
    s.wire([(node[0], ey + 140), (node[0], gy)], C["gnd"], 3.2, dots=False)
    s.wire([pins["GND"], (870, pins["GND"][1]), (870, gy + 0), P[("R", "GND")]], C["gnd"], 3.2)
    s.c(node[0], gy, 5, C["gnd"])
    s.note(30, 140, ["!Colour bands of 1 kΩ:", "brown · black · red · gold"], col="#fff9db", border=C["yellow"])
    s.note(30, 220, ["!Why the divider?", "ECHO outputs 5 V, but ESP32 pins", "take 3.3 V max.", "5 V × 2k ÷ (1k + 2k) = 3.33 V ✔"], col="#e7f5ff", border=C["blue"])
    s.note(30, 340, ["!Never connect ECHO straight", "to GPIO 19."], col="#fff5f5", border=C["batt"])
    s.legend(30, 430, [(C["v5"], "5 V (sensor power)"), (C["green"], "TRIG signal"), (C["cyan"], "ECHO signal"), (C["gnd"], "GND")])
    return s.svg()


def d_mpu():
    s, P = esp_scene("Diagram 4 · MPU-6050 gyro", "Power it from 3V3 (not 5 V). Only 4 wires are needed.",
                     {"D21": C["teal"], "D22": C["yellow"], "3V3": C["v33"], "GND": C["gnd"]})
    mx, my = 900, 170
    s.r(mx, my, 160, 250, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    s.r(mx + 70, my + 100, 46, 46, "#212529", rx=3)
    s.t(mx + 93, my + 128, "MPU", 9, "middle", "bold", "#adb5bd")
    s.add(f'<path d="M{mx + 93},{my + 190} l0,-26 m-8,10 l8,-10 l8,10" stroke="#ffffff" stroke-width="2.5" fill="none"/>')
    s.t(mx + 93, my + 210, "front ↑", 10, "middle", "bold", "#ffffff")
    s.t(mx + 93, my + 240, "GY-521", 11, "middle", "bold", "#ffffff")
    names = ["VCC", "GND", "SCL", "SDA", "XDA", "XCL", "AD0", "INT"]
    pins = {}
    for i, n in enumerate(names):
        py = my + 18 + i * 29
        s.r(mx - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(mx + 12, py + 4.5, n, 11.5, "start", "bold", "#ffffff")
        pins[n] = (mx - 9, py)
    s.wire([pins["VCC"], (820, pins["VCC"][1]), (820, P[("R", "3V3")][1]), P[("R", "3V3")]], C["v33"], label="VCC → 3V3", lpos=(760, P[("R", "3V3")][1]))
    s.wire([pins["GND"], (800, pins["GND"][1]), (800, P[("R", "GND")][1]), P[("R", "GND")]], C["gnd"], label="GND → GND", lpos=(745, P[("R", "GND")][1] - 2))
    s.wire([pins["SCL"], (780, pins["SCL"][1]), (780, P[("R", "D22")][1]), P[("R", "D22")]], C["yellow"], label="SCL → D22", lpos=(740, P[("R", "D22")][1]))
    s.wire([pins["SDA"], (760, pins["SDA"][1]), (760, P[("R", "D21")][1]), P[("R", "D21")]], C["teal"], label="SDA → D21", lpos=(735, P[("R", "D21")][1] + 1))
    for n in ("XDA", "XCL", "INT"):
        x, y = pins[n]
        s.t(x - 8, y + 4, "not used", 10, "end", "normal", "#868e96", italic=True)
    x, y = pins["AD0"]
    s.t(x - 8, y + 4, "leave (already low = 0x68)", 10, "end", "normal", "#868e96", italic=True)
    s.note(30, 140, ["!Mounting", "Stick it FLAT with thick foam tape,", "near the middle, arrow to the front.", "Keep still for 2 s after power-on."], col="#e7f5ff", border=C["blue"])
    s.legend(30, 280, [(C["v33"], "3.3 V"), (C["gnd"], "GND"), (C["yellow"], "SCL (clock)"), (C["teal"], "SDA (data)")])
    return s.svg()


def d_motor():
    s = S(1000, 380)
    s.title("Diagram 5 · Preparing each motor", "Solder a 0.1 µF capacitor across the two tabs, then a wire to each tab. Same colours on all 4 motors.")
    a, b = motor(s, 60, 120, "BO motor", 2.0)
    s.t(60, 230, "gearbox (yellow)", 12, "start", "bold", "#5c4300")
    s.t(250, 230, "motor can (silver)", 12, "start", "bold", "#495057")
    cx = a[0] + 40
    s.line(a[0], a[1], cx, a[1], "#868e96", 2.4)
    s.line(b[0], b[1], cx, b[1], "#868e96", 2.4)
    s.line(cx, a[1], cx, b[1] - 0, "#868e96", 2.4)
    cap_ceramic(s, cx, (a[1] + b[1]) / 2, None)
    s.t(cx - 4, b[1] + 34, "0.1 µF across the tabs", 11.5, "middle", "bold")
    s.wire([a, (cx + 60, a[1]), (cx + 60, 110), (760, 110)], C["blue"], label="wire colour 1", lpos=(640, 110))
    s.wire([b, (cx + 90, b[1]), (cx + 90, 190), (760, 190)], C["yellow"], label="wire colour 2", lpos=(640, 190))
    s.r(760, 90, 170, 120, PCB_PURPLE, "#0b1218", rx=6)
    s.t(845, 135, "DRV8833", 13, "middle", "bold", "#ffffff")
    s.t(845, 160, "OUT1 / OUT2", 12, "middle", "bold", "#e5dbff")
    s.t(845, 180, "(or OUT3 / OUT4)", 11, "middle", "normal", "#e5dbff")
    s.note(40, 270, ["!Steps", "1. Cut 2 wires 25 cm, strip 5 mm, twist the strands.", "2. Tin the tabs and the wire ends with a little solder.",
                     "3. Bend the capacitor legs over both tabs and solder.", "4. Solder one wire to each tab, slide heat-shrink over."],
           col="#f8f9fa", border="#adb5bd")
    s.note(560, 270, ["!Tip", "Use the SAME wire colour on the SAME tab of", "every motor: fixing directions later is easier.",
                      "A wrong direction is fixed in software (INVERT)."], col="#ebfbee", border=C["green"])
    return s.svg()


def drv_block(s, x, y, name):
    w, h = 170, 260
    s.r(x, y, w, h, PCB_PURPLE, "#0b1218", rx=6, sw=1.6)
    s.r(x + 60, y + 105, 50, 50, "#212529", rx=3)
    s.t(x + 85, y + 136, "8833", 9, "middle", "bold", "#adb5bd")
    s.t(x + w / 2, y + h - 12, name, 12, "middle", "bold", "#ffffff")
    left = ["OUT1", "OUT2", "OUT3", "OUT4"]
    right = ["IN1", "IN2", "IN3", "IN4", "EEP", "VCC", "GND"]
    P = {}
    for i, n in enumerate(left):
        py = y + 40 + i * 30 + (20 if i >= 2 else 0)
        s.r(x - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(x + 12, py + 4.5, n, 11, "start", "bold", "#ffffff")
        P[n] = (x - 9, py)
    for i, n in enumerate(right):
        py = y + 30 + i * 30
        s.r(x + w - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(x + w - 12, py + 4.5, n, 11, "end", "bold", "#ffffff")
        P[n] = (x + w + 9, py)
    return P


def d_drivers():
    s = S(1230, 790)
    s.title("Diagram 6 · Both DRV8833 motor drivers", "Each driver runs 2 motors. Signal wires go to the ESP32; VCC goes to the + bar, GND to the GND bar.")
    pins = esp32(s, 900, 70, {"D25": C["blue"], "D26": C["blue"], "D27": C["green"], "D14": C["green"],
                              "D32": C["orange"], "D33": C["orange"], "D13": C["violet"], "D4": C["violet"], "3V3": C["v33"]})
    d2 = drv_block(s, 400, 70, "DRV8833 #2 (REAR)")
    d1 = drv_block(s, 400, 420, "DRV8833 #1 (FRONT)")
    L = lambda n: pins[("L", n)]
    R = lambda n: pins[("R", n)]
    # driver 1
    for n, pin, lane, col in (("IN1", "D25", 780, C["blue"]), ("IN2", "D26", 800, C["blue"]),
                              ("IN3", "D27", 820, C["green"]), ("IN4", "D14", 840, C["green"])):
        s.wire(route(d1[n], L(pin), lane), col)
    # driver 2
    s.wire(route(d2["IN1"], L("D32"), 740), C["orange"])
    s.wire(route(d2["IN2"], L("D33"), 760), C["orange"])
    s.wire([d2["IN4"], (720, d2["IN4"][1]), (720, L("D13")[1]), L("D13")], C["violet"], label="IN4 → D13", lpos=(720, 360))
    s.wire([R("D4"), (1170, R("D4")[1]), (1170, 755), (700, 755), (700, d2["IN3"][1]), d2["IN3"]], C["violet"], label="IN3 → D4 (right side)", lpos=(940, 755))
    # EEP to 3V3 (both)
    s.wire([R("3V3"), (1190, R("3V3")[1]), (1190, 772), (680, 772), (680, d1["EEP"][1]), d1["EEP"]], C["v33"], 2.6)
    s.wire([(680, d1["EEP"][1]), (680, d2["EEP"][1]), d2["EEP"]], C["v33"], 2.6, dots=False)
    s.pill(1060, 772, "both EEP → 3V3", C["v33"])
    for d in (d1, d2):
        s.wire([d["VCC"], (590, d["VCC"][1])], C["batt"], 3.4, dots=False)
        s.tag(590, d["VCC"][1], "+ BAR", C["batt"])
        s.wire([d["GND"], (590, d["GND"][1])], C["gnd"], 3.4, dots=False)
        s.tag(590, d["GND"][1], "GND BAR", C["gnd"])
    # motors
    for d, names, y0 in ((d2, ("RL", "RR"), 70), (d1, ("FL", "FR"), 420)):
        for k, (o1, o2) in enumerate((("OUT1", "OUT2"), ("OUT3", "OUT4"))):
            my = d[o1][1] - 4
            a, b = motor(s, 60, my - 12, names[k] + " motor", 1.25)
            s.wire([a, (300, a[1]), (300, d[o1][1]), d[o1]], C["grey"], 2.8)
            s.wire([b, (330, b[1]), (330, d[o2][1]), d[o2]], C["brown"], 2.8)
    s.note(40, 330, ["!FL = front-left, FR = front-right,", "RL = rear-left, RR = rear-right", "(seen from BEHIND the rover)"], col="#f8f9fa", border="#adb5bd")
    s.note(40, 680, ["!Board labels vary a little:", "VCC may say VM · EEP may say SLP or nSLEEP", "ULT / FAULT pin: leave unconnected"], col="#fff9db", border=C["yellow"])
    return s.svg()


def d_servos():
    s = S(1150, 720)
    s.title("Diagram 7 · The 4 steering servos", "Orange = signal to the ESP32 · red = 6 V rail · brown = GND. On the board, 16 is printed RX2 and 17 is TX2.")
    pins = esp32(s, 300, 70, {"D5": C["orange"], "RX2 (16)": C["orange"], "TX2 (17)": C["orange"], "D15": C["orange"], "GND": C["gnd"]})
    R = lambda n: pins[("R", n)]
    items = (("FL", "D5", 140), ("FR", "RX2 (16)", 270), ("RL", "TX2 (17)", 400), ("RR", "D15", 530))
    s.r(1050, 90, 26, 560, "#fff0f6", C["v6"], rx=6, sw=2)
    s.t(1063, 82, "6 V", 12, "middle", "bold", C["v6"])
    s.r(1090, 90, 26, 560, "#e9ecef", C["gnd"], rx=6, sw=2)
    s.t(1103, 82, "GND", 12, "middle", "bold")
    s.add(f'<text x="1068" y="670" font-size="11" font-weight="bold" fill="{C["v6"]}">from XL4015 OUT+ / OUT−</text>'.replace('x="1068"', 'x="930"'))
    for i, (name, pin, sy) in enumerate(items):
        x = 760
        servo(s, x, sy, name + " servo")
        plug_x = x - 40
        s.r(plug_x - 8, sy + 10, 26, 34, "#212529", rx=3)
        cy = sy + 27
        s.wire([(plug_x - 8, cy), (650 - i * 25, cy), (650 - i * 25, R(pin)[1]), R(pin)], C["orange"], label=f"{name} signal → {pin.split()[0]}",
               lpos=(600 - i * 0, R(pin)[1] - 0) if False else None)
        s.wire([(x + 124, sy + 20), (1063, sy + 20)], C["v6"], 3, dots=True)
        s.wire([(x + 124, sy + 36), (1103, sy + 36)], C["brown"], 3, dots=True)
        s.line(x + 124, sy + 28, x + 124, sy + 28)
        s.t(x + 160, sy + 14, "red", 10, "start", "bold", C["v6"])
        s.t(x + 160, sy + 52, "brown", 10, "start", "bold", C["brown"])
        s.t(plug_x - 14, cy - 10, "orange", 10, "end", "bold", C["orange"])
    for i, (name, pin, sy) in enumerate(items):
        s.pill(600, R(pin)[1] - 12 if i % 2 else R(pin)[1] + 12, f"{name} → GPIO {pin.split()[0].replace('D', '') if 'D' in pin else pin.split()[1].strip('()')}", C["orange"])
    s.wire([R("GND"), (1103, R("GND")[1])], C["gnd"], 2.6)
    s.t(800, R("GND")[1] - 8, "ESP32 GND joins the same GND", 11, "start", "bold")
    s.note(30, 120, ["!Servo wire colours", "brown  = GND (−)", "red    = + 6 V", "orange = signal"], col="#fff4e6", border=C["orange"])
    s.note(30, 250, ["!NEVER plug a servo's red", "wire into the ESP32's", "3V3 or 5V pin."], col="#fff5f5", border=C["batt"])
    s.note(30, 370, ["!GPIO 5 and 15 are boot pins:", "a wheel may twitch once", "at power-on. Normal."], col="#e7f5ff", border=C["blue"])
    return s.svg()


def d_encoders():
    s, P = esp_scene("Diagram 8 · The 4 wheel speed sensors (encoders)",
                     "VCC on 3V3 (not 5 V) · GND · D0 to the pin below. A0 is not used. Discs come later from Rajiv.",
                     {"D34": C["brown"], "D35": C["cyan"], "VN (39)": C["green"], "D23": C["violet"]}, h=640)
    L = lambda n: P[("L", n)]
    R = lambda n: P[("R", n)]
    def sensor(x, y, name):
        speed_sensor(s, x, y, name)
        pins = {}
        for i, n in enumerate(["VCC", "GND", "D0"]):
            px = x + 18 + i * 34
            s.r(px - 6, y + 58, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
            s.t(px, y + 84, n, 10.5, "middle", "bold")
            pins[n] = (px, y + 70)
        return pins
    sets = [("FL", "D34", 60, 110, "L", C["brown"]), ("FR", "D35", 60, 300, "L", C["cyan"]),
            ("RL", "VN (39)", 230, 470, "L", C["green"]), ("RR", "D23", 860, 150, "R", C["violet"])]
    for name, pin, x, y, side, col in sets:
        p = sensor(x, y, name + " sensor")
        target = L(pin) if side == "L" else R(pin)
        lane_y = p["D0"][1] + 22
        if side == "L":
            s.wire([p["D0"], (p["D0"][0], lane_y), (410 - (0 if name == "FL" else 15 if name == "FR" else 30), lane_y),
                    (410 - (0 if name == "FL" else 15 if name == "FR" else 30), target[1]), target], col,
                   label=f"D0 → {pin}", lpos=(p["D0"][0] + 70, lane_y))
        else:
            s.wire([p["D0"], (p["D0"][0], lane_y), (780, lane_y), (780, target[1]), target], col, label=f"D0 → {pin}", lpos=(830, lane_y))
        s.wire([p["VCC"], (p["VCC"][0], p["VCC"][1] + 40)], C["v33"], 2.6, dots=False)
        s.tag(p["VCC"][0], p["VCC"][1] + 52, "3V3", C["v33"], size=10)
        s.wire([p["GND"], (p["GND"][0], p["GND"][1] + 14)], C["gnd"], 2.6, dots=False)
        s.tag(p["GND"][0] + 4, p["GND"][1] + 24, "GND", C["gnd"], size=10)
    s.note(820, 360, ["!Check without discs:", "slide a card through the slot -", "the small LED must switch", "on and off every time."], col="#ebfbee", border=C["green"])
    s.note(820, 480, ["!On the board, 39 is printed VN.", "GPIO 34, 35, 39 are input-only:", "perfect for sensors."], col="#e7f5ff", border=C["blue"])
    return s.svg()


def d_pinmap():
    hi = {"D25": C["blue"], "D26": C["blue"], "D27": C["green"], "D14": C["green"], "D32": C["orange"], "D33": C["orange"],
          "D13": C["violet"], "D4": C["violet"], "D18": C["green"], "D19": C["cyan"], "D21": C["teal"], "D22": C["yellow"],
          "D5": C["orange"], "RX2 (16)": C["orange"], "TX2 (17)": C["orange"], "D15": C["orange"], "D34": C["brown"], "D35": C["brown"],
          "VN (39)": C["brown"], "D23": C["brown"], "3V3": C["v33"], "GND": C["gnd"], "D2": C["grey"], "VP (36)": "#adb5bd"}
    s = S(1150, 720)
    s.title("Diagram 9 · Every ESP32 pin used on Day 1", "Common 30-pin board, USB at the bottom. Check the labels printed on YOUR board.")
    P = esp32(s, 460, 70, hi)
    left = {"D34": "FL speed sensor D0", "D35": "FR speed sensor D0", "VN (39)": "RL speed sensor D0", "VP (36)": "(later) battery monitor",
            "D32": "DRV #2 IN1 (RL motor)", "D33": "DRV #2 IN2 (RL motor)", "D25": "DRV #1 IN1 (FL motor)", "D26": "DRV #1 IN2 (FL motor)",
            "D27": "DRV #1 IN3 (FR motor)", "D14": "DRV #1 IN4 (FR motor)", "D13": "DRV #2 IN4 (RR motor)", "GND": "GND bar",
            "EN": "(reset button)", "D12": "leave free (boot pin)", "VIN": "not used on Day 1"}
    right = {"D23": "RR speed sensor D0", "D22": "MPU-6050 SCL", "D21": "MPU-6050 SDA", "D19": "HC-SR04 ECHO (via divider!)",
             "D18": "HC-SR04 TRIG", "D5": "FL servo signal", "TX2 (17)": "RL servo signal", "RX2 (16)": "FR servo signal",
             "D4": "DRV #2 IN3 (RR motor)", "D2": "on-board LED (sync)", "D15": "RR servo signal", "GND": "GND bar",
             "3V3": "MPU VCC · 4 sensors VCC · both DRV EEP", "TX0": "leave free (USB)", "RX0": "leave free (USB)"}
    for (side, n), (x, y) in P.items():
        txt = (left if side == "L" else right).get(n)
        if not txt:
            continue
        col = hi.get(n, "#adb5bd")
        if side == "L":
            s.line(x, y, x - 40, y, col, 3)
            s.t(x - 46, y + 4.5, txt, 12, "end", "bold" if n in hi else "normal", "#212529" if n in hi else "#868e96")
        else:
            s.line(x, y, x + 40, y, col, 3)
            s.t(x + 46, y + 4.5, txt, 12, "start", "bold" if n in hi else "normal", "#212529" if n in hi else "#868e96")
    return s.svg()


ALL = {"D0": d_breadboard, "D1": d_overview, "D2": d_power, "D3": d_ultrasonic, "D4": d_mpu, "D5": d_motor,
       "D6": d_drivers, "D7": d_servos, "D8": d_encoders, "D9": d_pinmap}

if __name__ == "__main__":
    import sys, pathlib
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for k, f in ALL.items():
        (out / f"{k}.svg").write_text(f(), encoding="utf-8")
    print("wrote", len(ALL))
