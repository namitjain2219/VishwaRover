"""Detailed connection diagrams. GPIO numbers are read from firmware config.h, so drawing = code.
Run:  python make_connections.py"""
import re
from make_pdfs import *   # page helpers, colours, save()

CFG = os.path.join(OUT, "..", "..", "05_Software & Code", "vishwa-rover-mapping", "firmware", "rover_esp32", "config.h")
P = {k: int(v) for k, v in re.findall(r"#define\s+PIN_(\w+)\s+(\d+)", open(CFG, encoding="utf-8").read())}
assert len(set(P.values())) == len(P), "two signals share a pin"
T, DOC = 8, "Connection diagrams"
CORNERS = ["FL", "FR", "RL", "RR"]
NAMES = {"FL": "front left", "FR": "front right", "RL": "rear left", "RR": "rear right"}


def g(k):
    return f"GPIO {P[k]}"


def rect(ax, x, y, w, h, ec=INK, fc="white", lw=1.2, z=2):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, zorder=z))


def res(ax, x, y, t, vert=False, fs=6):
    w, h = (3, 7) if vert else (8, 3)
    rect(ax, x - w / 2, y - h / 2, w, h, z=4)
    if vert:
        lab(ax, x + 2.6, y, t, INK, fs, va="center")
    else:
        lab(ax, x, y + 2.2, t, INK, fs, ha="center")


def cap(ax, x, y1, y0, t, c=RED, fs=6):
    m = (y1 + y0) / 2
    wire(ax, [(x, y1), (x, m + 1)], c, 1.1)
    wire(ax, [(x, m - 1), (x, y0)], GND, 1.1)
    for yy in (m + 1, m - 1):
        ax.plot([x - 3, x + 3], [yy, yy], color=INK, lw=1.8, zorder=4)
    lab(ax, x - 2, m + 2, "+", RED, 7, ha="center")
    lab(ax, x + 4, m, t, INK, fs, va="center")


def gnd(ax, x, y):
    for i, w in enumerate((2.6, 1.7, 0.8)):
        ax.plot([x - w, x + w], [y - i, y - i], color=GND, lw=1.4, zorder=4)


def led(ax, x, y, c):
    ax.add_patch(plt.Polygon([(x - 2, y + 2), (x - 2, y - 2), (x + 2, y)], fc=c, ec=INK, lw=0.8, zorder=4))
    ax.plot([x + 2, x + 2], [y - 2, y + 2], color=INK, lw=1.4, zorder=4)


def tag(ax, x, y, t, c, w=23, fs=6.6):
    rect(ax, x, y - 2.4, w, 4.8, ec=c, fc=c, z=3)
    lab(ax, x + w / 2, y, t, "white", fs, ha="center", va="center", weight="bold")


# ------------------------------------------------------------------ 1. master (A3)
def master():
    fig = plt.figure(figsize=(16.54, 11.69))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.axis("off")
    ax.text(12, 290, "Complete wiring diagram: every component, every wire", fontsize=20, weight="bold", color=INK, va="top")
    ax.text(12, 280, "A dot means the wires are joined. Lines that cross without a dot are NOT joined. Print this page on A3; "
                     "pages 2-6 zoom into each part.", fontsize=10, color=MUT, va="top")
    ax.text(12, 6, FOOT, fontsize=7.5, color=MUT)
    ax.text(12, 2.5, CAUTION, fontsize=7.5, color=RED)
    ax.text(408, 6, f"{DOC}  ·  page 1 of {T}", fontsize=7.5, color=MUT, ha="right")
    E0, E1, EB, ET = 190, 240, 74, 270
    rect(ax, E0, EB, E1 - E0, ET - EB, lw=2)
    ax.text(215, 172, "ESP32 DevKit", fontsize=15, weight="bold", rotation=90, ha="center", va="center", color=INK, zorder=5)
    rail = dict(v3=360, v5=370, v6=380, gr=390)
    yG, yB, y6, y5, y3 = 14, 46, 52, 58, 64
    used = {"v3": [], "v5": [], "v6": [], "gr": []}

    # right side: modules
    def mod(y, h, name, sub, left, right):
        rect(ax, 282, y - h, 50, h)
        lab(ax, 307, y - h / 2 + 1.8, name, INK, 7.6, ha="center", va="center", weight="bold")
        lab(ax, 307, y - h / 2 - 2.4, sub, MUT, 6.2, ha="center", va="center")
        for yy, t in left:
            lab(ax, 283.2, yy, t, INK, 6.4, va="center")
        for yy, t, r, c in right:
            lab(ax, 330.8, yy, t, INK, 6.4, ha="right", va="center")
            wire(ax, [(332, yy), (rail[r], yy)], c, 1.2)
            dot(ax, rail[r], yy, c)
            used[r].append(yy)

    def sig(yy, key, x1=282):
        wire(ax, [(E1, yy), (x1, yy)], BLUE, 1.3)
        dot(ax, E1, yy, BLUE)
        lab(ax, E1 - 1.5, yy, g(key), INK, 7.4, ha="right", va="center", weight="bold")

    y = 266
    for k in CORNERS:
        mod(y, 12, f"Servo {k}", "MG90S", [(y - 6, "signal")], [(y - 3, "V+", "v6", AMB), (y - 9, "GND", "gr", GND)])
        sig(y - 6, "SERVO_" + k)
        y -= 14
    for k in CORNERS:
        mod(y, 12, f"Encoder {k}", "LM393", [(y - 6, "DO")], [(y - 3, "VCC", "v3", GRN), (y - 9, "GND", "gr", GND)])
        sig(y - 6, "ENC_" + k)
        y -= 14
    mod(y, 22, "HC-SR04", "ultrasonic", [(y - 4, "TRIG"), (y - 11, "ECHO")],
        [(y - 4, "VCC", "v5", VIO), (y - 18, "GND", "gr", GND)])
    sig(y - 4, "US_TRIG"); sig(y - 11, "US_ECHO")
    ye = y - 11
    dot(ax, 254, ye, BLUE)
    wire(ax, [(254, ye), (254, ye - 11)], BLUE, 1.1)
    res(ax, 268, ye, "1 k"); res(ax, 254, ye - 6, "2 k", True); gnd(ax, 254, ye - 11)
    y -= 26
    mod(y, 14, "MPU6050", "gyro", [(y - 4, "SDA"), (y - 10, "SCL")], [(y - 4, "VCC", "v3", GRN), (y - 10, "GND", "gr", GND)])
    sig(y - 4, "SDA"); sig(y - 10, "SCL")
    y -= 18
    for t, k, c in (("STATUS LED (new)", "STATUS_LED", "#22A565"), ("Sync LED", "SYNC_LED", "#FFFFFF")):
        yy = y - 3
        sig(yy, k, 306)
        wire(ax, [(310, yy), (rail["gr"], yy)], GND, 1.3)
        res(ax, 268, yy, "220 Ω"); led(ax, 308, yy, c)
        lab(ax, 313, yy + 1.2, t, INK, 7, weight="bold")
        dot(ax, rail["gr"], yy, GND); used["gr"].append(yy)
        y -= 9

    # left side: drivers + motors
    LB, LG, L3 = 152, 162, 172
    topy = {LB: 0, LG: 0, L3: 0}
    for n, (yt, pair) in enumerate(((262, ("FL", "FR")), (200, ("RL", "RR"))), 1):
        rect(ax, 92, yt - 48, 48, 50)
        lab(ax, 116, yt - 33, f"DRV8833 #{n}", INK, 8.5, ha="center", weight="bold")
        lab(ax, 116, yt - 37, "front motors" if n == 1 else "rear motors", MUT, 6.8, ha="center")
        for i in range(4):
            yy = yt - 2 - i * 7
            wire(ax, [(140, yy), (E0, yy)], BLUE, 1.3); dot(ax, E0, yy, BLUE)
            lab(ax, 138.8, yy, f"IN{i+1}", INK, 6.8, ha="right", va="center")
            lab(ax, E0 + 1.5, yy, g(f"{pair[i // 2]}_IN{i % 2 + 1}"), INK, 7.4, va="center", weight="bold")
            wire(ax, [(62, yy), (92, yy)], RED, 1.6)
            lab(ax, 93.2, yy, f"OUT{i+1}", INK, 6.8, va="center")
            lab(ax, 60.5, yy, "M+" if i % 2 == 0 else "M−", INK, 6.6, ha="right", va="center")
        for j, c in enumerate(pair):
            ym = yt - 2 - j * 14
            rect(ax, 18, ym - 9.5, 44, 12)
            lab(ax, 20, ym - 1.5, f"Motor {c}", INK, 7.8, va="center", weight="bold")
            lab(ax, 20, ym - 6, "BO 100 RPM, 0.1 µF", MUT, 6, va="center")
        for t, yy, x, c in (("VM", yt - 31, LB, RED), ("GND", yt - 38, LG, GND), ("SLP", yt - 45, L3, GRN)):
            wire(ax, [(140, yy), (x, yy)], c, 1.5); dot(ax, x, yy, c)
            lab(ax, 138.8, yy, t, INK, 6.8, ha="right", va="center")
            topy[x] = max(topy[x], yy)
    wire(ax, [(LB, topy[LB]), (LB, yB)], RED, 2.2)
    wire(ax, [(LG, topy[LG]), (LG, yG)], GND, 2)
    wire(ax, [(L3, topy[L3]), (L3, y3)], GRN, 1.6)
    for x, t, c in ((LB, "BAT+", RED), (LG, "GND", GND), (L3, "3.3 V", GRN)):
        lab(ax, x, 120, t, c, 7, ha="center", va="center", weight="bold", rotation=90,
            bbox=dict(fc="white", ec="none", pad=1.2))

    # buses to the right-hand rails
    wire(ax, [(L3, y3), (rail["v3"], y3), (rail["v3"], max(used["v3"]))], GRN, 1.6)
    wire(ax, [(210, y5), (rail["v5"], y5), (rail["v5"], max(used["v5"]))], VIO, 1.8)
    wire(ax, [(312, y6), (rail["v6"], y6), (rail["v6"], max(used["v6"]))], AMB, 2)
    wire(ax, [(30, yG), (rail["gr"], yG), (rail["gr"], max(used["gr"]))], GND, 2.2)
    for r, t, c in (("v3", "3.3 V", GRN), ("v5", "5 V", VIO), ("v6", "6 V", AMB), ("gr", "GND", GND)):
        lab(ax, rail[r], max(used[r]) + 2, t, c, 7.5, ha="center", weight="bold")

    # ESP32 bottom pins
    for x, t in ((198, f"GPIO\n{P['BATTERY']}"), (210, "VIN"), (221, "GND"), (232, "3V3")):
        lab(ax, x, EB + 1.5, t, INK, 6.8, ha="center", weight="bold")
    wire(ax, [(232, EB), (232, y3)], GRN, 1.6); dot(ax, 232, y3, GRN)
    wire(ax, [(221, EB), (221, yG)], GND, 1.8); dot(ax, 221, yG, GND)
    wire(ax, [(210, EB), (210, y5)], VIO, 1.8)

    # power row
    rect(ax, 14, 28, 32, 24)
    lab(ax, 17, 47, "BATTERY", INK, 8, weight="bold")
    lab(ax, 17, 45.5, "2S Li-ion + BMS\n7.4 V\n(8.4 V full)", MUT, 6.2, va="top")
    lab(ax, 43.5, yB, "+", RED, 10, ha="center", va="center", weight="bold")
    lab(ax, 30, 28.5, "−", GND, 10, ha="center", weight="bold")
    wire(ax, [(30, 28), (30, yG)], GND, 2.2)
    wire(ax, [(46, yB), (54, yB)], RED, 2.6)
    rect(ax, 54, 41, 20, 10); lab(ax, 64, yB, "3 A FUSE", INK, 7, ha="center", va="center", weight="bold")
    wire(ax, [(74, yB), (82, yB)], RED, 2.6)
    rect(ax, 82, 41, 20, 10); lab(ax, 92, yB, "SWITCH", INK, 7, ha="center", va="center", weight="bold")
    wire(ax, [(102, yB), (286, yB), (286, 38)], RED, 2.4)
    lab(ax, 104, yB + 1.5, "BAT+  18 AWG", RED, 7, weight="bold")
    dot(ax, LB, yB, RED); dot(ax, LG, yG, GND)
    cap(ax, 116, yB, yG, "1000 µF\n(at drivers)"); dot(ax, 116, yB, RED); dot(ax, 116, yG, GND)
    wire(ax, [(178, yB), (178, yG)], INK, 1.1); dot(ax, 178, yB, RED); dot(ax, 178, yG, GND)
    res(ax, 178, 38, "20 k", True); res(ax, 178, 22, "10 k", True); dot(ax, 178, 30, BLUE)
    wire(ax, [(178, 30), (198, 30), (198, EB)], BLUE, 1.2)
    lab(ax, 180, 31, "optional", BLUE, 6)
    for x0, n, b, c in ((228, "5 V UBEC", "check 5.0 V first", VIO), (278, "XL4015", "set to 6.0 V first", AMB)):
        rect(ax, x0, 20, 42, 18)
        lab(ax, x0 + 21, 29.5, n, INK, 8, ha="center", va="center", weight="bold")
        lab(ax, x0 + 21, 26, b, RED, 6.2, ha="center", va="center")
        lab(ax, x0 + 8, 36.8, "IN+", INK, 6, ha="center", va="top")
        lab(ax, x0 + 34, 36.8, "OUT+", INK, 6, ha="center", va="top")
        for dx, t in ((8, "IN−"), (34, "OUT−")):
            lab(ax, x0 + dx, 20.8, t, INK, 6, ha="center")
            wire(ax, [(x0 + dx, 20), (x0 + dx, yG)], GND, 1.6); dot(ax, x0 + dx, yG, GND)
    wire(ax, [(236, yB), (236, 38)], RED, 2); dot(ax, 236, yB, RED)
    wire(ax, [(262, 38), (262, y5)], VIO, 2); dot(ax, 262, y5, VIO)
    wire(ax, [(312, 38), (312, y6)], AMB, 2.2)
    cap(ax, 335, y6, yG, "1000 µF", AMB); dot(ax, 335, y6, AMB); dot(ax, 335, yG, GND)
    lab(ax, 40, yG + 1.5, "COMMON GROUND", GND, 7, weight="bold")
    for yy, t, c in ((y3, "3.3 V", GRN), (y5, "5 V", VIO), (y6, "6 V", AMB)):
        lab(ax, 346, yy + 0.8, t, c, 6.5, weight="bold")

    # key
    lab(ax, 18, 138, "Wire colour key", INK, 9, weight="bold")
    for i, (c, t) in enumerate(((RED, "Battery 7.4-8.4 V (18 AWG) and motor wires"), (AMB, "6 V: servos only"),
                                (VIO, "5 V: ESP32 and HC-SR04"), (GRN, "3.3 V: from the ESP32's 3V3 pin"),
                                (GND, "Ground: all joined"), (BLUE, "Signal: 22 AWG or jumper"))):
        wire(ax, [(18, 132 - i * 5.5), (30, 132 - i * 5.5)], c, 2.4)
        lab(ax, 33, 132 - i * 5.5, t, INK, 7.2, va="center")
    lab(ax, 18, 94, "0.1 µF capacitor across each motor's two terminals,\nand one from VM to GND on each DRV8833.\n"
                    "The 2 phones have their own batteries:\nno wires go to them.", INK, 7.2, va="top", linespacing=1.4)
    return fig


# ------------------------------------------------------------------ 2. power
def power_page():
    fig, ax = page("Power wiring", "Build this first with nothing else connected. Measure each supply, then connect the rest.", 2, T, DOC)
    yb, yg = 160, 42
    rect(ax, 14, 146, 38, 26)
    lab(ax, 17, 169, "Battery", INK, 9, va="top", weight="bold")
    lab(ax, 17, 164, "2S Li-ion + BMS\n7.4 V (8.4 V full)", MUT, 6.6, va="top")
    lab(ax, 49.5, yb - 3, "+", RED, 10, ha="center", va="center", weight="bold")
    lab(ax, 33, 146.5, "−", GND, 10, ha="center", weight="bold")
    wire(ax, [(52, yb), (60, yb)], RED, 2.6)
    rect(ax, 60, 155, 22, 10); lab(ax, 71, yb, "3 A fuse", INK, 7.5, ha="center", va="center", weight="bold")
    wire(ax, [(82, yb), (90, yb)], RED, 2.6)
    rect(ax, 90, 155, 22, 10); lab(ax, 101, yb, "Switch", INK, 7.5, ha="center", va="center", weight="bold")
    wire(ax, [(112, yb), (270, yb)], RED, 2.6)
    lab(ax, 116, 162, "BAT+ terminal (18 AWG)", RED, 7.5, weight="bold")
    wire(ax, [(33, 146), (33, yg), (284, yg)], GND, 2.6)
    lab(ax, 37, yg - 2, "GND terminal: every ground in the rover joins here", GND, 7.5, va="top", weight="bold")
    cap(ax, 122, yb, yg, "1000 µF\n(near drivers)"); dot(ax, 122, yb, RED); dot(ax, 122, yg, GND)
    for x, n, b in ((160, "DRV8833\n#1 and #2", "motor drivers"), (200, "XL4015", "set to 6.0 V"), (240, "5 V UBEC", "3 A")):
        d = "DRV" in n
        wire(ax, [(x - 8, yb), (x - 8, 138)], RED, 2, "end"); dot(ax, x - 8, yb, RED)
        rect(ax, x - 15, 110, 30, 28)
        lab(ax, x, 126, n, INK, 8, ha="center", va="center", weight="bold")
        lab(ax, x, 119, b, RED if n == "XL4015" else MUT, 6.6, ha="center", va="center")
        lab(ax, x - 8, 136.8, "VM" if d else "IN+", INK, 6, ha="center", va="top")
        lab(ax, x - 8, 111, "GND" if d else "IN−", INK, 6, ha="center")
        wire(ax, [(x - 8, 110), (x - 8, yg)], GND, 1.5); dot(ax, x - 8, yg, GND)
    for x, c, t, d in ((200, AMB, "6 V terminal", "4 servos (V+)"), (240, VIO, "5 V terminal", "ESP32 VIN\nHC-SR04 VCC")):
        lab(ax, x + 8, 111, "OUT+", INK, 6, ha="center")
        wire(ax, [(x + 8, 110), (x + 8, 98)], c, 2, "end")
        rect(ax, x - 4, 76, 25, 22, ec=c)
        lab(ax, x + 8.5, 93, t, c, 7, ha="center", va="center", weight="bold")
        lab(ax, x + 8.5, 88.5, d, INK, 6.6, ha="center", va="top")
    cap(ax, 208, 76, yg, "1000 µF", AMB); dot(ax, 208, yg, GND)
    lab(ax, 152, yg - 2, "OUT− of the XL4015 and of the UBEC also go to GND", MUT, 6.8, va="top")
    wire(ax, [(270, yb), (270, yg)], INK, 1.1); dot(ax, 270, yb, RED); dot(ax, 270, yg, GND)
    res(ax, 270, 146, "20 k", True); res(ax, 270, 62, "10 k", True); dot(ax, 270, 106, BLUE)
    lab(ax, 272, 106, g("BATTERY"), BLUE, 7, va="center", weight="bold")
    lab(ax, 272, 102.5, "optional\nbattery\nmeter", MUT, 6, va="top")
    rules = ["Set the XL4015 to 6.0 V with a multimeter BEFORE any servo is plugged in.",
             "Check the UBEC gives 5.0 V before the ESP32 goes in.",
             "The stripe on a 1000 µF capacitor is minus (GND). Reversed, it can burst.",
             "Keep the battery switch OFF while the USB cable is in, unless your DevKit has a protection diode.",
             "Use only the 8.4 V 2S charger, and never leave it alone.",
             "DRV8833 VM limit is 10.8 V; a full battery is 8.4 V."]
    lab(ax, 40, 136, "Rules", INK, 8.5, va="top", weight="bold")
    lab(ax, 40, 129, "\n".join(f"{i}. " + W(r, 42).replace("\n", "\n    ") for i, r in enumerate(rules, 1)), INK, 6.8,
        va="top", linespacing=1.4)
    legend(ax, 14, 21, [(RED, "Battery", "-"), (AMB, "6 V", "-"), (VIO, "5 V", "-"), (GND, "Ground", "-"), (BLUE, "Signal", "-")])
    return fig


def module(ax, x, y, w, h, name, sub, pins, L=14):
    """pins on the right side: (label, distance from top, tag text, colour)"""
    rect(ax, x, y - h, w, h)
    lab(ax, x + w * 0.42, y - h / 2 + 1.8, name, INK, 8.5, ha="center", va="center", weight="bold")
    lab(ax, x + w * 0.42, y - h / 2 - 3, sub, MUT, 6.4, ha="center", va="center")
    for t, dy, tg, c in pins:
        yy = y - dy
        lab(ax, x + w - 1.5, yy, t, INK, 6.6, ha="right", va="center", weight="bold")
        wire(ax, [(x + w, yy), (x + w + L, yy)], c, 1.5); dot(ax, x + w, yy, c)
        tag(ax, x + w + L, yy, tg, c)


# ------------------------------------------------------------------ 3. drivers
def motors_page():
    fig, ax = page("Motor drivers and motors", "Two DRV8833 boards, two motors each. Leave a loose loop in the motor wires "
                   "so each wheel can steer ±90°.", 3, T, DOC)
    for n, (yt, pair) in enumerate(((180, ("FL", "FR")), (98, ("RL", "RR"))), 1):
        pins = [(f"IN{i+1}", 8 + i * 8, g(f"{pair[i//2]}_IN{i%2+1}"), BLUE) for i in range(4)]
        pins += [("VM", 42, "BAT+", RED), ("GND", 52, "GND", GND), ("SLP / EEP", 62, "3.3 V", GRN)]
        module(ax, 124, yt, 60, 70, "", "", pins, 24)
        lab(ax, 127, yt - 57, f"DRV8833 #{n}", INK, 9, va="center", weight="bold")
        lab(ax, 127, yt - 62, "front motors" if n == 1 else "rear motors", MUT, 6.6, va="center")
        for j, c in enumerate(pair):
            y1, y2 = yt - 8 - j * 24, yt - 20 - j * 24
            rect(ax, 14, y2 - 3, 44, 18)
            m = (y1 + y2) / 2
            lab(ax, 17, m + 2, f"Motor {c}", INK, 8.5, va="center", weight="bold")
            lab(ax, 17, m - 3, NAMES[c], MUT, 6.4, va="center")
            for yy, o, mm in ((y1, 1 + 2 * j, "M+"), (y2, 2 + 2 * j, "M−")):
                wire(ax, [(58, yy), (124, yy)], RED, 1.8)
                lab(ax, 125.5, yy, f"OUT{o}", INK, 6.6, va="center", weight="bold")
                lab(ax, 56.5, yy, mm, INK, 6.4, ha="right", va="center")
                dot(ax, 124, yy, RED); dot(ax, 58, yy, RED)
            wire(ax, [(70, y1), (70, m + 1)], RED, 1); wire(ax, [(70, m - 1), (70, y2)], RED, 1)
            dot(ax, 70, y1, RED); dot(ax, 70, y2, RED)
            for yy in (m + 1, m - 1):
                ax.plot([67, 73], [yy, yy], color=INK, lw=1.8, zorder=4)
            lab(ax, 75, m, "0.1 µF, on the motor itself", MUT, 6.2, va="center")
    lab(ax, 238, 178, "Notes", INK, 8.5, va="top", weight="bold")
    lab(ax, 238, 171, "\n\n".join(W(t, 33) for t in (
        "SLP / EEP must go to 3.3 V, or the driver stays asleep and no motor turns.",
        "Fit 0.1 µF from VM to GND at each driver board.",
        "VM comes straight from BAT+ (after the fuse and switch), not from the 5 V or 6 V supply.",
        "Never power a motor from the ESP32.",
        "BO motor terminals have no + or − mark. If a wheel spins backwards, report it. Member 4 flips it in software.",
        "Pin order differs between DRV8833 boards. Follow the names printed on yours.")), INK, 6.8, va="top", linespacing=1.35)
    return fig


# ------------------------------------------------------------------ 4. servos + encoders
def servo_page():
    fig, ax = page("Steering servos and wheel encoders", "One servo and one encoder per wheel. Servos use the 6 V supply; "
                   "encoders use 3.3 V.", 4, T, DOC)
    lab(ax, 12, 182, "4 × MG90S steering servo", INK, 9.5, va="top", weight="bold")
    lab(ax, 156, 182, "4 × LM393 wheel encoder", INK, 9.5, va="top", weight="bold")
    for i, k in enumerate(CORNERS):
        y = 174 - i * 33
        module(ax, 12, y, 52, 27, f"Servo {k}", NAMES[k],
               [("orange", 5, g("SERVO_" + k), BLUE), ("red", 13.5, "6 V", AMB), ("brown", 22, "GND", GND)], 22)
        module(ax, 156, y, 52, 27, f"Encoder {k}", NAMES[k],
               [("DO", 4, g("ENC_" + k), BLUE), ("VCC", 10.5, "3.3 V", GRN), ("GND", 17, "GND", GND)], 22)
        lab(ax, 206.5, y - 23.5, "AO", MUT, 6.6, ha="right", va="center")
        lab(ax, 210, y - 23.5, "leave empty", MUT, 6.4, va="center")
    lab(ax, 12, 41, W("On most MG90S servos orange = signal, red = power, brown = ground; check yours. Never take servo power "
                      "from the ESP32. Centre each servo (90°) before fitting its horn. One small twitch at power-on is normal.", 84),
        INK, 6.8, va="top", linespacing=1.35)
    lab(ax, 156, 41, W("Use 3.3 V, NOT 5 V: DO follows the supply voltage, and 5 V would damage the ESP32 pin. The slotted disc "
                       "must turn inside the sensor gap without touching it.", 80), INK, 6.8, va="top", linespacing=1.35)
    return fig


# ------------------------------------------------------------------ 5. sensors + LEDs
def sensor_page():
    fig, ax = page("Distance sensor, gyro and the two LEDs", "The status LED is the new part. Do not wire ECHO straight to "
                   "the ESP32: it needs the two resistors.", 5, T, DOC)

    def head(x, y, t):
        lab(ax, x, y, t, INK, 9, va="top", weight="bold")

    head(12, 182, "HC-SR04 ultrasonic (front centre, facing forward)")
    rect(ax, 12, 130, 42, 44)
    lab(ax, 28, 152, "HC-SR04", INK, 8.5, ha="center", va="center", weight="bold")
    for y, n, t, c in ((169, "VCC", "5 V", VIO), (159, "TRIG", g("US_TRIG"), BLUE), (149, "ECHO", g("US_ECHO"), BLUE),
                       (135, "GND", "GND", GND)):
        lab(ax, 52.5, y, n, INK, 6.6, ha="right", va="center", weight="bold")
        wire(ax, [(54, y), (106, y)], c, 1.5); dot(ax, 54, y, c); tag(ax, 106, y, t, c)
    res(ax, 68, 149, "1 k"); dot(ax, 86, 149, BLUE); wire(ax, [(86, 149), (86, 135)], INK, 1.2)
    res(ax, 86, 142, "2 k", True); dot(ax, 86, 135, GND)
    lab(ax, 12, 125, W("ECHO is a 5 V signal. The 1 k and 2 k resistors cut it to about 3.3 V. 2 k = two 1 k in series.", 80),
        INK, 6.8, va="top", linespacing=1.35)
    head(156, 182, "MPU6050 gyro (flat, near the centre)")
    module(ax, 156, 174, 50, 38, "MPU6050", "I²C address 0x68",
           [("VCC", 5, "3.3 V", GRN), ("GND", 14, "GND", GND), ("SCL", 23, g("SCL"), BLUE), ("SDA", 32, g("SDA"), BLUE)], 24)
    lab(ax, 156, 131, W("Leave XDA, XCL, AD0 and INT empty. Screw it firmly to the deck, no foam tape.", 80), INK, 6.8,
        va="top", linespacing=1.35)
    for x, t, k, c in ((12, "STATUS LED (new): is the laptop connected?", "STATUS_LED", "#22A565"),
                       (156, "Sync LED: faces the two phones", "SYNC_LED", "#FFFFFF")):
        head(x, 108, t)
        y = 92
        tag(ax, x, y, g(k), BLUE)
        wire(ax, [(x + 23, y), (x + 62, y)], BLUE, 1.5); res(ax, x + 38, y, "220 Ω"); led(ax, x + 64, y, c)
        wire(ax, [(x + 66, y), (x + 88, y)], GND, 1.5); tag(ax, x + 88, y, "GND", GND)
        lab(ax, x + 59, y - 2.5, "+", RED, 8, ha="center", va="top", weight="bold")
        lab(ax, x + 69, y - 2.5, "−", GND, 8, ha="center", va="top", weight="bold")
        lab(ax, x + 64, y + 4, "long leg = +, short leg = −", MUT, 6.2, ha="center")
    table(ax, 12, 81, ["Light", "Meaning"], [
        ("Steady ON", "A laptop program is talking to the rover (Wi-Fi or USB)"),
        ("Blinking", "Not connected: no message for 1.5 s"),
        ("OFF", "No power, still starting (1-2 s), or LED wired backwards")], [24, 106], fs=7, rh=6.2, wraps=[16, 78])
    lab(ax, 12, 51, W(f"Wire it to GND, never to 3.3 V: GPIO {P['STATUS_LED']} must be low at power-on or the ESP32 may not start. "
                      "Mount it on top where people can see it, but out of the phones' view.", 88), RED, 6.8, va="top", linespacing=1.35)
    lab(ax, 156, 79, W("Use a bright white LED. It blinks only during the camera timing check, so the laptop can measure the time "
                       "gap between the two phones.", 80), INK, 6.8, va="top", linespacing=1.35)
    return fig


# ------------------------------------------------------------------ 6. ESP32 pins + corners
def esp_page():
    fig, ax = page("ESP32 pin list and wheel corners", "Use the GPIO numbers printed on the board, not the position of the pin.", 6, T, DOC)
    use = [(f"{c}_IN{i}", f"DRV8833 #{1 if c[0] == 'F' else 2}  IN{i + (2 if c[1] == 'R' else 0)}", f"Motor {c}")
           for c in CORNERS for i in (1, 2)]
    use += [("SERVO_" + c, f"Servo {c} orange wire", "Steering") for c in CORNERS]
    use += [("ENC_" + c, f"Encoder {c} DO", "Input") for c in CORNERS]
    use += [("US_TRIG", "HC-SR04 TRIG", "Output"), ("US_ECHO", "HC-SR04 ECHO", "Input, via 1 k / 2 k"),
            ("SDA", "MPU6050 SDA", "I²C"), ("SCL", "MPU6050 SCL", "I²C"), ("SYNC_LED", "Sync LED via 220 Ω", "Output"),
            ("STATUS_LED", "Status LED via 220 Ω", "Output (new)"), ("BATTERY", "Battery divider mid-point", "Input, optional")]
    assert {u[0] for u in use} == set(P), set(P) ^ {u[0] for u in use}
    rows = [(str(P[k]), a, b) for k, a, b in sorted(use, key=lambda u: P[u[0]])]
    rows += [("VIN / 5V", "5 V terminal (UBEC)", "Power in"), ("GND", "GND terminal", "Ground"), ("3V3", "3.3 V terminal", "Power out")]
    table(ax, 12, 183, ["GPIO", "Goes to", "Use"], rows, [20, 56, 48], fs=6.6, rh=5.5)
    lab(ax, 12, 18.5, "GPIO 0 stays empty (boot pin). No usable pin is left.", MUT, 6.8, va="top")
    x0, y0, s = 156, 50, 122
    ax.add_patch(Rectangle((x0, y0), s, s, fc="#F6F7F9", ec=INK, lw=1.4))
    cx = x0 + s / 2
    lab(ax, cx, y0 + s + 2, "FRONT (seen from above)", INK, 8.5, ha="center", weight="bold")
    lab(ax, cx, y0 - 2, "REAR: switch, fuse, battery", INK, 7.5, ha="center", va="top")
    for k, (l, t) in {"FL": (1, 1), "FR": (0, 1), "RL": (1, 0), "RR": (0, 0)}.items():
        wx = x0 + 6 if l else x0 + s - 16
        wy = y0 + s - 32 if t else y0 + 8
        rect(ax, wx, wy, 10, 22, fc=INK)
        tx, ha = (wx + 13, "left") if l else (wx - 3, "right")
        lab(ax, tx, wy + 22, k, INK, 11, ha=ha, va="top", weight="bold")
        lab(ax, tx, wy + 15, f"Motor {P[k + '_IN1']} + {P[k + '_IN2']}\nServo {P['SERVO_' + k]}\nEncoder {P['ENC_' + k]}", INK, 7,
            ha=ha, va="top", linespacing=1.35)
    rect(ax, cx - 10, y0 + s - 8, 20, 6, fc=BLUE, ec=BLUE)
    lab(ax, cx, y0 + s - 10, "HC-SR04", BLUE, 7, ha="center", va="top", weight="bold")
    ax.plot([cx - 36, cx + 36], [y0 + 76, y0 + 76], color=MUT, lw=3, zorder=2)
    for px in (cx - 17, cx + 17):
        rect(ax, px - 15, y0 + 73, 30, 6)
        lab(ax, px, y0 + 76, "phone", MUT, 6, ha="center", va="center")
    lab(ax, cx, y0 + 70.5, "camera bar ≈ 330-350 mm, lenses 150-170 mm apart\n(not to scale)", MUT, 6.2, ha="center", va="top")
    rect(ax, cx - 7, y0 + 46, 14, 8, fc=GRN, ec=GRN)
    lab(ax, cx, y0 + 44, "MPU6050", GRN, 7, ha="center", va="top", weight="bold")
    lab(ax, x0, 38, W("Wheel centres form a 180 × 180 mm square. Keep all wires out of the 70 mm radius steering circle around "
                      "each wheel. Label both ends of every wire with its corner name.", 80), INK, 6.8, va="top", linespacing=1.35)
    return fig


# ------------------------------------------------------------------ 7-8. wire list
def wires():
    bat, gn, v6, v5, v3 = "BAT+ terminal", "GND terminal", "6 V terminal", "5 V terminal", "3.3 V terminal"
    w = [("Battery +", "Fuse", "red 18"), ("Fuse", "Switch", "red 18"), ("Switch", bat, "red 18"), ("Battery −", gn, "black 18"),
         (bat, "XL4015 IN+", "red 18"), (gn, "XL4015 IN−", "black 18"), ("XL4015 OUT+", v6, "orange 18"), ("XL4015 OUT−", gn, "black 18"),
         (bat, "UBEC IN+", "red 18"), (gn, "UBEC IN−", "black 18"), ("UBEC OUT+", v5, "violet 18"), ("UBEC OUT−", gn, "black 18"),
         (v5, "ESP32 VIN", "violet 22"), (gn, "ESP32 GND", "black 22"), ("ESP32 3V3", v3, "green 22"),
         ("BAT+ at the drivers", gn, "1000 µF capacitor"), (v6, gn, "1000 µF capacitor")]
    for n, pair in ((1, ("FL", "FR")), (2, ("RL", "RR"))):
        d = f"DRV #{n} "
        w += [(bat, d + "VM", "red 18"), (gn, d + "GND", "black 18"), (v3, d + "SLP / EEP", "green 22"), (d + "VM", d + "GND", "0.1 µF capacitor")]
        for j, c in enumerate(pair):
            w += [(f"ESP32 {P[f'{c}_IN{i}']}", d + f"IN{i + 2 * j}", "blue 22") for i in (1, 2)]
            w += [(d + f"OUT{1 + 2 * j}", f"Motor {c} M+", "red 22"), (d + f"OUT{2 + 2 * j}", f"Motor {c} M−", "red 22"),
                  (f"Motor {c} M+", f"Motor {c} M−", "0.1 µF capacitor")]
    for c in CORNERS:
        w += [(f"ESP32 {P['SERVO_' + c]}", f"Servo {c} orange", "blue 22"), (v6, f"Servo {c} red", "orange 22"), (gn, f"Servo {c} brown", "black 22")]
    for c in CORNERS:
        w += [(f"ESP32 {P['ENC_' + c]}", f"Encoder {c} DO", "blue 22"), (v3, f"Encoder {c} VCC", "green 22"), (gn, f"Encoder {c} GND", "black 22")]
    e = f"ESP32 {P['US_ECHO']}"
    w += [(v5, "HC-SR04 VCC", "violet 22"), (gn, "HC-SR04 GND", "black 22"), (f"ESP32 {P['US_TRIG']}", "HC-SR04 TRIG", "blue 22"),
          ("HC-SR04 ECHO", e, "1 k resistor"), (e, gn, "2 k resistor"),
          (v3, "MPU6050 VCC", "green 22"), (gn, "MPU6050 GND", "black 22"), (f"ESP32 {P['SDA']}", "MPU6050 SDA", "blue 22"),
          (f"ESP32 {P['SCL']}", "MPU6050 SCL", "blue 22")]
    for k, n in (("STATUS_LED", "Status LED"), ("SYNC_LED", "Sync LED")):
        w += [(f"ESP32 {P[k]}", n + " + (long leg)", "220 Ω resistor"), (n + " − (short leg)", gn, "black 22")]
    b = f"ESP32 {P['BATTERY']} (optional)"
    w += [(bat, b, "20 k resistor"), (b, gn, "10 k resistor")]
    return w


def list_pages():
    w = wires(); figs = []; per = 25
    chunks = [w[i:i + per] for i in range(0, len(w), per)]
    assert len(chunks) <= 4, len(w)
    for p in range(2):
        fig, ax = page(f"Wire-by-wire checklist ({p + 1} of 2)", f"{len(w)} connections in total. Tick a row once it is soldered, "
                       "labelled at both ends and checked with the multimeter beeper.", 7 + p, T, DOC)
        for c in range(2):
            i = p * 2 + c
            if i < len(chunks):
                rows = [(str(i * per + n + 1), a, b, t, "□") for n, (a, b, t) in enumerate(chunks[i])]
                table(ax, 12 + c * 140, 183, ["No.", "From", "To", "Wire or part", "Done"], rows, [10, 38, 44, 29, 12], fs=6.6, rh=6.1)
        lab(ax, 12, 21.5, "The number after a colour is the wire gauge (AWG). Other colours are fine if both ends are labelled. "
                          "“ESP32 25” means the pin marked 25 or D25.", MUT, 6.6, va="top")
        figs.append(fig)
    return figs


if __name__ == "__main__":
    figs = [master(), power_page(), motors_page(), servo_page(), sensor_page(), esp_page()] + list_pages()
    assert len(figs) == T
    save(figs, "Vishwa_Rover_Connection_Diagrams.pdf")
    print(len(wires()), "connections;", P)
