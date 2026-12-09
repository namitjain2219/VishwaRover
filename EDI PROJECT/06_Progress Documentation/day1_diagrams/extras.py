import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from diagrams import S, C, esp32, resistor, ubec


def led(s, x, y, col="#ff6b6b"):
    """LED drawn vertically: anode (long leg, +) on top, cathode (flat side, -) at the bottom."""
    s.add(f'<path d="M{x-11},{y-6} a11,11 0 0 1 22,0 v16 h-22 z" fill="{col}" stroke="#a61e4d" stroke-width="1.5"/>')
    s.line(x - 13, y + 10, x + 13, y + 10, "#a61e4d", 2.5)
    s.t(x + 18, y - 2, "+ long leg", 10, "start", "bold", C["batt"])
    s.t(x + 18, y + 22, "− flat side", 10, "start", "bold")
    return (x, y - 17), (x, y + 10)


def d_extras():
    s = S(1150, 720)
    s.title("Diagram 12 · Final rover extras: ESP32 power, battery monitor, sync LED",
            "Not needed on Day 1. Fit these when the electronics move from the bench onto the rover.")
    P = esp32(s, 460, 70, {"VIN": C["v5"], "GND": C["gnd"], "VP (36)": C["violet"], "D2": C["batt"]})
    L = lambda n: P[("L", n)]
    R = lambda n: P[("R", n)]

    # --- ESP32 power from UBEC (left)
    ubec(s, 60, 570)
    s.t(120, 560, "UBEC 5 V output", 11, "middle", "bold")
    s.wire([(180, 628), (330, 628), (330, L("VIN")[1]), L("VIN")], C["v5"], label="5 V → VIN", lpos=(250, 628))
    s.wire([(180, 598), (310, 598), (310, L("GND")[1]), L("GND")], C["gnd"], label="GND", lpos=(240, 598))

    # --- battery monitor divider (left top)
    s.r(40, 130, 150, 26, "#ffe3e3", C["batt"], rx=5, sw=2)
    s.t(115, 148, "+ BAR (7.4–8.4 V)", 11, "middle", "bold", C["batt"])
    x = 115
    s.wire([(x, 156), (x, 175)], C["batt"], 3, dots=False)
    resistor(s, x, 175, x, 235, bands=("#8d5524", "#212529", "#fd7e14", "#c9a227"), label="10 kΩ")
    resistor(s, x, 235, x, 295, bands=("#8d5524", "#212529", "#fd7e14", "#c9a227"), label="10 kΩ")
    s.c(x, 310, 6, C["violet"], "#ffffff", 1.5)
    s.wire([(x, 295), (x, 310)], C["violet"], 3, dots=False)
    s.wire([(x, 310), (360, 310), (360, L("VP (36)")[1]), L("VP (36)")], C["violet"], label="≈ 2.8 V max → GPIO 36 (VP)", lpos=(250, 310))
    resistor(s, x, 315, x, 385, bands=("#8d5524", "#212529", "#fd7e14", "#c9a227"), label="10 kΩ")
    s.wire([(x, 385), (x, 410)], C["gnd"], 3, dots=False)
    s.pill(x, 420, "GND", C["gnd"])
    s.t(30, 450, "20 k (two 10 k) on top, 10 k below:", 10.5, "start", "bold", "#495057")
    s.t(30, 465, "8.4 V ÷ 3 = 2.8 V (safe for the ESP32)", 10.5, "start", "normal", "#495057")
    s.t(30, 480, "then set BATTERY_ENABLED 1 in config.h", 10.5, "start", "normal", "#495057")

    # --- sync LED (right)
    gy = R("GND")[1]
    ax = 900
    s.wire([R("D2"), (ax - 120, R("D2")[1])], C["batt"], 3, dots=False)
    resistor(s, ax - 120, R("D2")[1], ax - 20, R("D2")[1], label="220 Ω")
    a, k = led(s, ax, R("D2")[1] + 45)
    s.wire([(ax - 20, R("D2")[1]), (ax, R("D2")[1]), a], C["batt"], 3)
    s.wire([k, (ax, R("D2")[1] + 100)], C["gnd"], 3, dots=False)
    s.pill(ax, R("D2")[1] + 110, "GND", C["gnd"])
    s.t(ax - 70, R("D2")[1] - 42, "GPIO 2 → 220 Ω → LED → GND", 11, "middle", "bold")
    s.note(820, 160, ["!Sync LED", "A bright LED facing BOTH cameras.", "The laptop flashes it to measure", "the time gap between the 2 feeds.",
                      "220 Ω bands: red-red-brown-gold."], col="#fff5f5", border=C["batt"])
    s.note(820, 640, ["!ESP32 on the rover: from the UBEC (VIN), not USB."], col="#fff4e6", border=C["v5"], w=320)
    s.legend(820, 320, [(C["v5"], "5 V (UBEC)"), (C["violet"], "battery-monitor signal"), (C["batt"], "+ / LED signal"), (C["gnd"], "GND")])
    return s.svg()


if __name__ == "__main__":
    pathlib.Path(sys.argv[1]).write_text(d_extras(), encoding="utf-8")

