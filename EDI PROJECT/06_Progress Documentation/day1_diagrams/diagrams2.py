"""Redrawn diagrams that override the first drafts in diagrams.py."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import diagrams as D
from diagrams import S, C, PCB_PURPLE, PCB_BLUE, esp32, battery, fuse, switch, cap_elec, cap_ceramic, resistor, servo, speed_sensor, motor


def d_power():
    s = S(1250, 660)
    s.title("Diagram 2 · Power wiring",
            "Battery → fuse → switch → + bar. Every black wire ends on the GND bar. The UBEC makes 5 V, the XL4015 makes 6 V.")
    p = battery(s, 25, 270)
    f1, f2 = fuse(s, 245, 150)
    w1, w2 = switch(s, 345, 150)
    s.wire([p["+"], (205, 292), (205, 150), f1], C["batt"], 5)
    s.wire([f2, w1], C["batt"], 5)
    s.wire([w2, (425, 150), (425, 110), (450, 110)], C["batt"], 5)
    s.r(450, 98, 780, 24, "#ffe3e3", C["batt"], rx=5, sw=2)
    s.t(840, 115, "+ BAR  (screw terminal block, all holes joined)  ·  7.4–8.4 V", 12, "middle", "bold", C["batt"])
    s.r(450, 588, 780, 24, "#e9ecef", C["gnd"], rx=5, sw=2)
    s.t(840, 605, "GND BAR  (second terminal block)  ·  every black wire ends here", 12, "middle", "bold")
    s.wire([p["-"], (215, 326), (215, 600), (450, 600)], C["gnd"], 5)
    s.callout(178, 258, 1)
    s.callout(245, 192, 2)
    s.callout(345, 196, 3)
    y = 250
    devs = [(470, "DRV8833 #1", PCB_PURPLE, "VCC / VM", "GND", "front motors"),
            (700, "DRV8833 #2", PCB_PURPLE, "VCC / VM", "GND", "rear motors"),
            (890, "UBEC", "#2b2b2b", "IN red", "IN black", None),
            (1060, "XL4015", PCB_BLUE, "IN+", "IN−", None)]
    for x, name, colr, vin, gnd, out in devs:
        s.r(x, y, 100, 150, colr, "#0b1218", rx=6, sw=1.6)
        s.t(x + 50, y + 64, name, 12.5, "middle", "bold", "#ffffff")
        s.t(x + 50, y + 22, vin, 10.5, "middle", "bold", "#ffffff")
        s.t(x + 50, y + 140, gnd, 10.5, "middle", "bold", "#ffffff")
        if out:
            s.t(x + 50, y + 90, "→ " + out, 10.5, "middle", "bold", "#e5dbff")
        s.wire([(x + 50, 122), (x + 50, y)], C["batt"], 4)
        s.wire([(x + 50, y + 150), (x + 50, 588)], C["gnd"], 4)
    s.r(1080, y + 84, 60, 26, "#111", rx=3)
    s.t(1110, y + 103, "6.00", 16, "middle", "bold", "#ff6b6b")
    s.t(940, y + 92, "5 V out", 12, "middle", "bold", "#ffd43b")
    # capacitors at driver #1: big 1000 µF + small 0.1 µF, both straight across + and GND
    for cx, kind in ((605, "e"), (648, "c"), (835, "c")):
        top, bot = (cx, 122), (cx, 588)
        if kind == "e":
            s.wire([top, (cx, 400)], C["batt"], 2.4)
            cap_elec(s, cx, 420, None)
            s.wire([(cx, 440), bot], C["gnd"], 2.4)
        else:
            s.wire([top, (cx, 469)], C["batt"], 2.2)
            cap_ceramic(s, cx, 480, None)
            s.wire([(cx, 491), bot], C["gnd"], 2.2)
    s.pill(605, 470, "1000 µF", "#1c3f94")
    s.t(605, 375, "+ leg up", 9.5, "middle", "bold", C["batt"])
    s.t(605, 462 + 0, "", 9)
    s.pill(648, 515, "0.1 µF", "#b07a1c")
    s.pill(835, 515, "0.1 µF", "#b07a1c")
    s.t(615, 545, "caps sit right at the DRV #1 VCC/GND screws", 10, "start", "italic" if False else "normal", "#495057")
    s.t(845, 545, "at DRV #2", 10, "start", "normal", "#495057")
    # UBEC output -> 5 V rail
    s.wire([(990, 300), (1020, 300), (1020, 455)], C["v5"], 4, dots=False)
    s.pill(1020, 468, "UBEC OUT → 5 V RAIL", C["v5"])
    # XL4015 output -> 6 V rail, with 1000 µF across output
    s.wire([(1160, 300), (1205, 300), (1205, 420)], C["v6"], 4, dots=False)
    s.pill(1180, 433, "OUT+ → 6 V RAIL", C["v6"])
    s.wire([(1205, 445), (1205, 482)], C["v6"], 2.4, dots=False)
    cap_elec(s, 1205, 502, None)
    s.wire([(1205, 522), (1205, 588)], C["gnd"], 2.4)
    s.t(1190, 560, "1000 µF", 10, "end", "bold")
    s.callout(1110, 232, 4)
    s.callout(940, 232, 5)
    s.legend(30, 440, [(C["batt"], "battery + (7.4–8.4 V)"), (C["gnd"], "GND (−)"), (C["v5"], "5 V rail (from UBEC)"),
                       (C["v6"], "6 V servo rail (from XL4015)")])
    s.note(30, 525, ["!ESP32 on Day 1: powered by USB.", "Join its GND pin to the GND bar."], col="#e7f5ff", border=C["blue"])
    return s.svg()


def d_ultrasonic():
    s = S(1150, 720)
    s.title("Diagram 3 · HC-SR04 ultrasonic sensor + voltage divider",
            "ECHO gives 5 V; three 1 kΩ resistors bring it down to about 3.3 V before it reaches GPIO 19.")
    P = esp32(s, 460, 70, {"D19": C["cyan"], "D18": C["green"], "GND": C["gnd"]})
    R = lambda n: P[("R", n)]
    hx, hy = 1000, 297
    s.r(hx, hy, 140, 230, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    for cy in (hy + 60, hy + 160):
        s.c(hx + 95, cy, 34, "#ced4da", "#868e96", 2)
        s.c(hx + 95, cy, 24, "#495057")
        s.c(hx + 95, cy, 17, "#343a40")
    s.t(hx + 70, hy + 222, "HC-SR04", 12, "middle", "bold", "#ffffff")
    pins = {}
    for i, n in enumerate(["VCC", "TRIG", "ECHO", "GND"]):
        py = hy + 60 + i * 34
        s.r(hx - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(hx + 10, py + 4.5, n, 11, "start", "bold", "#ffffff")
        pins[n] = (hx - 9, py)
    vx, vy = pins["VCC"]
    s.wire([pins["VCC"], (960, vy), (960, 300)], C["v5"], 3.4, dots=False)
    s.pill(960, 288, "to 5 V RAIL", C["v5"])
    # TRIG
    s.wire([pins["TRIG"], (800, pins["TRIG"][1]), (800, R("D18")[1]), R("D18")], C["green"],
           label="TRIG → D18", lpos=(880, pins["TRIG"][1]))
    # ECHO through 1k to node, node -> D19, node -> 2k -> GND
    ex, ey = pins["ECHO"]
    nx = 900
    s.wire([(ex, ey), (nx, ey)], C["cyan"], 3.2, dots=False)
    resistor(s, ex - 8, ey, nx + 14, ey, label="R1 1 kΩ")
    s.wire([(nx, ey), (830, ey), (830, R("D19")[1]), R("D19")], C["cyan"], label="≈3.3 V → D19", lpos=(830, 410))
    gy = R("GND")[1]
    resistor(s, nx, ey + 4, nx, ey + 50, label="R2 1 kΩ")
    resistor(s, nx, ey + 50, nx, gy - 4, label="R3 1 kΩ")
    s.c(nx, ey, 6, C["cyan"], "#ffffff", 1.5)
    s.t(nx - 10, ey - 10, "junction", 10, "end", "bold", "#0b7285")
    s.wire([pins["GND"], (970, pins["GND"][1]), (970, gy), R("GND")], C["gnd"], 3.2)
    s.c(nx, gy, 5.5, C["gnd"], "#ffffff", 1.2)
    s.note(30, 130, ["!Colour bands of 1 kΩ:", "brown · black · red · gold"], col="#fff9db", border=C["yellow"])
    s.note(30, 205, ["!Why the divider?", "ECHO sends out 5 V, but an ESP32 pin", "can only take 3.3 V.",
                     "R2 + R3 in a row = 2 kΩ.", "5 V × 2k ÷ (1k + 2k) = 3.33 V ✔"], col="#e7f5ff", border=C["blue"])
    s.note(30, 345, ["!Never connect ECHO straight", "to GPIO 19 - it can kill the pin."], col="#fff5f5", border=C["batt"])
    s.legend(30, 430, [(C["v5"], "5 V (sensor power)"), (C["green"], "TRIG signal"), (C["cyan"], "ECHO signal"), (C["gnd"], "GND")])
    s.note(30, 530, ["!On the breadboard:", "R1 from the ECHO wire's column to a free column", "(the junction). R2 + R3 in a row from the",
                     "junction down to the − rail. A jumper from the", "junction to D19."], col="#f8f9fa", border="#adb5bd")
    return s.svg()


def d_mpu():
    s = S(1150, 720)
    s.title("Diagram 4 · MPU-6050 gyro (GY-521 board)", "Power it from 3V3 (not 5 V). Only 4 of its 8 pins are used.")
    P = esp32(s, 460, 70, {"D21": C["teal"], "D22": C["yellow"], "3V3": C["v33"], "GND": C["gnd"]})
    R = lambda n: P[("R", n)]
    names = ["INT", "AD0", "XCL", "XDA", "SDA", "SCL", "GND", "VCC"]   # drawn upside-down so the wires don't cross
    mx, w = 960, 160
    top = R("3V3")[1] - 7 * 27
    s.r(mx, top - 24, w, 7 * 27 + 48, PCB_BLUE, "#0b1218", rx=6, sw=1.6)
    s.r(mx + 85, top + 60, 46, 46, "#212529", rx=3)
    s.t(mx + 108, top + 88, "MPU", 9, "middle", "bold", "#adb5bd")
    s.t(mx + 108, top + 140, "GY-521", 11, "middle", "bold", "#ffffff")
    pins = {}
    for i, n in enumerate(names):
        py = top + i * 27
        s.r(mx - 6, py - 6, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
        s.t(mx + 12, py + 4.5, n, 11.5, "start", "bold", "#ffffff")
        pins[n] = (mx - 9, py)
    s.wire([pins["VCC"], R("3V3")], C["v33"], label="VCC → 3V3", lpos=(870, R("3V3")[1]))
    s.wire([pins["GND"], R("GND")], C["gnd"], label="GND → GND", lpos=(870, R("GND")[1]))
    s.wire([pins["SCL"], (840, pins["SCL"][1]), (840, R("D22")[1]), R("D22")], C["yellow"], label="SCL → D22", lpos=(840, 300))
    s.wire([pins["SDA"], (815, pins["SDA"][1]), (815, R("D21")[1]), R("D21")], C["teal"], label="SDA → D21", lpos=(900, pins["SDA"][1]))
    for n in ("XDA", "XCL", "INT", "AD0"):
        x, y = pins[n]
        s.t(x - 8, y + 4, "leave empty", 10, "end", "normal", "#868e96", italic=True)
    s.note(30, 130, ["!Mounting", "Stick it FLAT with thick double-sided foam", "tape, near the middle of the rover.",
                     "Keep the rover still for 2 s after power-on", "(it measures its own drift then)."], col="#e7f5ff", border=C["blue"])
    s.note(30, 270, ["!The board is drawn upside-down here", "only so the wires don't cross.", "Match pins by NAME, not by position."],
           col="#fff9db", border=C["yellow"])
    s.legend(30, 380, [(C["v33"], "3.3 V"), (C["gnd"], "GND"), (C["yellow"], "SCL (clock)"), (C["teal"], "SDA (data)")])
    return s.svg()


def d_servos():
    s = S(1150, 740)
    s.title("Diagram 7 · The 4 steering servos",
            "Each servo plug has 3 wires: orange = signal → ESP32 · red = + 6 V rail · brown = GND rail.")
    hi = {"D5": C["orange"], "RX2 (16)": C["orange"], "TX2 (17)": C["orange"], "D15": C["orange"], "GND": C["gnd"]}
    P = esp32(s, 300, 70, hi)
    R = lambda n: P[("R", n)]
    # rails on the far right
    s.r(1060, 90, 24, 600, "#fff0f6", C["v6"], rx=6, sw=2)
    s.t(1072, 82, "6 V", 12, "middle", "bold", C["v6"])
    s.r(1100, 90, 24, 600, "#e9ecef", C["gnd"], rx=6, sw=2)
    s.t(1112, 82, "GND", 12, "middle", "bold")
    s.t(1092, 64, "from XL4015 OUT+ / OUT−", 10.5, "middle", "bold", C["v6"])
    items = (("FL", "D5", "GPIO 5", 120, 640), ("RL", "TX2 (17)", "GPIO 17 (TX2)", 260, 670),
             ("FR", "RX2 (16)", "GPIO 16 (RX2)", 400, 700), ("RR", "D15", "GPIO 15", 560, 730))
    for name, pin, gp, sy, lane in items:
        sx = 790
        servo(s, sx, sy, name + " servo")
        # plug on the right end of the servo cable
        px = sx + 150
        s.line(sx + 124, sy + 26, px, sy + 26, "#495057", 5)
        s.r(px, sy + 8, 22, 36, "#212529", rx=3)
        sig = (px + 22, sy + 14)
        red = (px + 22, sy + 26)
        brn = (px + 22, sy + 38)
        s.wire([red, (1072, red[1])], C["v6"], 3)
        s.wire([brn, (1112, brn[1])], C["brown"], 3)
        s.wire([sig, (px + 40, sig[1]), (px + 40, sy - 14), (lane, sy - 14), (lane, R(pin)[1]), R(pin)], C["orange"], 3)
        s.pill((lane + px) / 2 + 30, sy - 14, f"{name} signal → {gp}", C["orange"])
    s.wire([R("GND"), (660, R("GND")[1]), (660, 720), (1112, 720), (1112, 690)], C["gnd"], 2.6)
    s.pill(880, 720, "ESP32 GND → GND rail (shared ground)", C["gnd"])
    s.note(30, 120, ["!Servo wire colours", "brown  = GND (−)", "red    = + 6 V", "orange = signal"], col="#fff4e6", border=C["orange"])
    s.note(30, 250, ["!NEVER plug a servo's red wire", "into the ESP32's 3V3 or VIN pin."], col="#fff5f5", border=C["batt"])
    s.note(30, 340, ["!On the board, GPIO 16 is printed", "RX2 and GPIO 17 is TX2."], col="#e7f5ff", border=C["blue"])
    s.note(30, 430, ["!GPIO 5 and 15 are boot pins:", "a servo may twitch once at", "power-on. That is normal."], col="#f8f9fa", border="#adb5bd")
    return s.svg()


def d_encoders():
    s = S(1150, 760)
    s.title("Diagram 8 · The 4 wheel speed sensors (encoders)",
            "VCC → 3V3 (not 5 V) · GND → GND · D0 → the pin shown. A0 stays empty. Slotted discs come later.")
    P = esp32(s, 460, 70, {"D34": C["brown"], "D35": C["cyan"], "VN (39)": C["green"], "D23": C["violet"]})
    L = lambda n: P[("L", n)]
    R = lambda n: P[("R", n)]

    def sensor(x, y, name):
        s.r(x, y, 140, 70, PCB_BLUE, "#0b1218", rx=5, sw=1.4)
        s.r(x + 88, y - 30, 40, 52, "#212529", rx=3)
        s.r(x + 103, y - 30, 10, 40, "#ffffff", rx=1)
        s.t(x + 10, y + 20, name, 12.5, "start", "bold", "#ffe066")
        s.c(x + 120, y + 34, 4, "#ff6b6b")
        pins = {}
        for i, n in enumerate(["VCC", "GND", "D0", "A0"]):
            px = x + 18 + i * 34
            s.t(px, y + 52, n, 9.5, "middle", "bold", "#ffffff")
            s.r(px - 6, y + 64, 12, 12, "#f1c40f", "#7a5c00", rx=2, sw=1)
            pins[n] = (px, y + 76)
        return pins

    sets = [("FL", "D34", 40, 110, C["brown"], 418), ("FR", "D35", 40, 300, C["cyan"], 400),
            ("RL", "VN (39)", 200, 480, C["green"], 436), ("RR", "D23", 860, 150, C["violet"], None)]
    for name, pin, x, y, col, lane in sets:
        p = sensor(x, y, name + " sensor")
        target = L(pin) if lane else R(pin)
        d0 = p["D0"]
        low = d0[1] + 56
        if lane:
            s.wire([d0, (d0[0], low), (lane, low), (lane, target[1]), target], col, label=f"D0 → {pin}", lpos=((d0[0] + lane) / 2 + 10, low))
        else:
            s.wire([d0, (d0[0], low), (790, low), (790, target[1]), target], col, label=f"D0 → {pin}", lpos=(850, low))
        s.wire([p["VCC"], (p["VCC"][0], p["VCC"][1] + 22)], C["v33"], 2.6, dots=False)
        s.pill(p["VCC"][0], p["VCC"][1] + 30, "3V3", C["v33"], size=9.5)
        s.wire([p["GND"], (p["GND"][0], p["GND"][1] + 22)], C["gnd"], 2.6, dots=False)
        s.pill(p["GND"][0] + 4, p["GND"][1] + 30, "GND", C["gnd"], size=9.5)
        s.t(p["A0"][0], p["A0"][1] + 20, "empty", 9.5, "middle", "normal", "#868e96", italic=True)
    s.note(820, 380, ["!Check without discs:", "slide a card through the slot -", "the small LED must switch", "on and off every time."],
           col="#ebfbee", border=C["green"])
    s.note(820, 500, ["!On the board, GPIO 39 is printed VN.", "GPIO 34, 35, 39 are input-only:", "perfect for sensors."],
           col="#e7f5ff", border=C["blue"])
    s.note(40, 710, ["!3V3 / GND pills = run a jumper to the 3V3 pin / GND rail."], col="#f8f9fa", border="#adb5bd")
    return s.svg()


D.ALL.update({"D2": d_power, "D3": d_ultrasonic, "D4": d_mpu, "D7": d_servos, "D8": d_encoders})

if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for k, f in D.ALL.items():
        (out / f"{k}.svg").write_text(f(), encoding="utf-8")
    print("wrote", len(D.ALL))


