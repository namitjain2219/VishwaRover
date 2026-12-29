"""Contractor pack: block diagrams PDF (connection diagrams: make_connections.py) (A4 landscape, vector).
Every pin / value comes from firmware/rover_esp32/config.h and
03_Component Selection/Body_Hardware_and_Procurement_Guide.md + Vishwa_Rover_Camera_Requirements.md.
Run:  python make_pdfs.py          (writes the PDF one folder up, PNG previews in _preview/)
"""
import os, textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
PREV = os.path.join(HERE, "_preview"); os.makedirs(PREV, exist_ok=True)

INK, MUT, RULE = "#15181C", "#555D68", "#C9CED5"
BLUE, RED, AMB, VIO, GRN, GND = "#1F66D1", "#C4362B", "#B56A00", "#6E45C9", "#0F7F52", "#3A3F45"
plt.rcParams["font.family"] = "DejaVu Sans"

DATE = "19 Dec 2026"
FOOT = "Vishwa Rover  ·  Group 04, CS-F  ·  DESH VIT Pune  ·  Contractor pack v2  ·  " + DATE
CAUTION = ("Pin numbers come from the rover firmware (config.h) and are a PROPOSAL until wired. "
           "Do not change a pin without telling Member 4 (software).")


def W(t, n):
    return "\n".join(textwrap.wrap(t, n))


def page(title, sub, n, total, doc):
    fig = plt.figure(figsize=(11.69, 8.27))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 297); ax.set_ylim(0, 210); ax.axis("off")
    ax.text(12, 199, title, fontsize=17, weight="bold", color=INK, va="top")
    ax.text(12, 189.5, sub, fontsize=8.6, color=MUT, va="top")
    ax.plot([12, 285], [13, 13], color=RULE, lw=0.6)
    ax.text(12, 9.5, FOOT, fontsize=6.6, color=MUT, va="top")
    ax.text(285, 9.5, f"{doc}  ·  page {n} of {total}", fontsize=6.6, color=MUT, va="top", ha="right")
    ax.text(12, 5.2, CAUTION, fontsize=6.6, color=RED, va="top")
    return fig, ax


def box(ax, x, y, w, h, title, body="", ec=INK, fc="white", fs=8, tfs=None, lw=1.1, ls="-", tc=INK, center=False):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, zorder=2))
    tfs = tfs or fs + 1
    if center:
        ax.text(x + w / 2, y + h / 2 + (2 if body else 0), title, fontsize=tfs, weight="bold", color=tc,
                ha="center", va="center", zorder=3)
        if body:
            ax.text(x + w / 2, y + h / 2 - 2.2, body, fontsize=fs, color=MUT, ha="center", va="top", zorder=3,
                    linespacing=1.25)
    else:
        ax.text(x + 2.2, y + h - 2, title, fontsize=tfs, weight="bold", color=tc, va="top", zorder=3)
        if body:
            ax.text(x + 2.2, y + h - 2 - tfs * 0.55, body, fontsize=fs, color=MUT, va="top", zorder=3,
                    linespacing=1.3)


def wire(ax, pts, color=BLUE, lw=1.2, arrow=None, ls="-", z=2.5):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")
    if arrow in ("end", "both"):
        _head(ax, pts[-2], pts[-1], color)
    if arrow in ("start", "both"):
        _head(ax, pts[1], pts[0], color)


def _head(ax, a, b, color):
    ax.annotate("", xy=b, xytext=a, zorder=4,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0, mutation_scale=9, shrinkA=0, shrinkB=0))


def lab(ax, x, y, t, color=MUT, fs=6.8, ha="left", va="bottom", **k):
    ax.text(x, y, t, fontsize=fs, color=color, ha=ha, va=va, zorder=5, **k)


def dot(ax, x, y, color):
    ax.plot([x], [y], "o", ms=3.2, color=color, zorder=5)


def legend(ax, x, y, items):
    for i, (c, t, ls) in enumerate(items):
        xx = x + i * 46
        ax.plot([xx, xx + 9], [y, y], color=c, lw=2, ls=ls)
        lab(ax, xx + 11, y, t, INK, 7, va="center")


def table(ax, x, y, cols, rows, widths, fs=7, rh=6.2, head_fc="#E7EAEE", wraps=None):
    """cols: header list. rows: list of lists. widths in mm. Returns bottom y."""
    wraps = wraps or [200] * len(cols)
    cx = [x]
    for w in widths: cx.append(cx[-1] + w)
    ax.add_patch(Rectangle((x, y - rh), sum(widths), rh, fc=head_fc, ec="none"))
    for i, c in enumerate(cols):
        ax.text(cx[i] + 1.5, y - rh / 2, c, fontsize=fs, weight="bold", color=INK, va="center")
    yy = y - rh
    for r in rows:
        cells = [W(str(v), wraps[i]) for i, v in enumerate(r)]
        nl = max(c.count("\n") + 1 for c in cells)
        h = rh + (nl - 1) * fs * 0.42
        for i, c in enumerate(cells):
            ax.text(cx[i] + 1.5, yy - 1.6, c, fontsize=fs, color=INK if i == 0 else "#2B3036", va="top",
                    linespacing=1.2, weight="bold" if i == 0 else "normal")
        yy -= h
        ax.plot([x, x + sum(widths)], [yy, yy], color=RULE, lw=0.5)
    return yy


# =====================================================================  BLOCK DIAGRAMS
def block_pages():
    pages = []
    T = 4

    # ---- B1: whole system, who builds what
    fig, ax = page("Vishwa Rover: whole-system block diagram",
                   "Who builds what. The software (laptop programs and ESP32 firmware) is already written. "
                   "The contractor builds and wires the rover hardware in the amber area.", 1, T, "Block diagrams")
    box(ax, 10, 34, 96, 148, "", ec=BLUE, ls="--", lw=1)
    lab(ax, 14, 177, "SOFTWARE: Member 4 (already written)", BLUE, 8.5, va="top", weight="bold")
    box(ax, 18, 122, 80, 46, "Laptop (Python)", "\n".join([
        "• Takes photos from the 2 phones (stop-and-shoot)",
        "• Stereo depth from the two photos",
        "• Visual odometry + trust filter",
        "• 3-D map (TSDF) + 2-D floor plan",
        "• A* route planner, explore / return home",
        "• Driving controls and live status"]), fs=7.8, ec=BLUE)
    box(ax, 18, 52, 80, 46, "ESP32 firmware (C++)", "\n".join([
        "• Drive, 4-wheel steer, straight + turn moves",
        "• Safety stop from ultrasonic distance",
        "• Tilt stop, link watchdog, return home",
        "• Status (telemetry) to laptop, 10 per second",
        "Flashed onto the rover's ESP32 over USB",
        "by Member 4 after the wiring is checked."]), fs=7.8, ec=BLUE)

    box(ax, 116, 118, 46, 26, "Wi-Fi router / hotspot", "2.4 GHz, same network\nfor laptop, ESP32, phones", fs=6.8,
        center=True)

    box(ax, 170, 34, 117, 148, "", ec=AMB, ls="--", lw=1)
    lab(ax, 174, 177, "HARDWARE: contractor builds and wires", AMB, 8.5, va="top", weight="bold")
    box(ax, 176, 40, 105, 130, "", ec=INK, lw=1.4)
    lab(ax, 179, 167.5, "Rover (target ≤ 2 kg with phones), 4-wheel drive + 4-wheel steering", INK, 7.2, va="top",
        weight="bold")
    box(ax, 181, 138, 95, 22, "2 × Android phones = stereo camera pair",
        "IP Webcam app, own batteries (not wired to rover)\nbolted 150-170 mm apart lens-to-lens, lens 235-250 mm high, ~10° down",
        fs=6.6, tfs=7.6)
    box(ax, 181, 104, 48, 26, "ESP32 DevKit", "main controller\nWi-Fi + all pins", fs=6.8, tfs=8, center=True)
    box(ax, 233, 104, 43, 26, "Power system", "2S Li-ion, 3 A fuse,\nswitch, 6 V + 5 V rails", fs=6.6, tfs=8,
        center=True)
    box(ax, 181, 74, 48, 22, "Drive", "4 × BO motor 100 RPM\n2 × DRV8833 driver", fs=6.6, tfs=8, center=True)
    box(ax, 233, 74, 43, 22, "Steering", "4 × MG90S servo\n(one per wheel)", fs=6.6, tfs=8, center=True)
    box(ax, 181, 46, 95, 20, "Sensors", "HC-SR04 ultrasonic (front)  ·  MPU6050 gyro\n4 × LM393 wheel encoders  ·  status LED  ·  sync LED",
        fs=6.6, tfs=8, center=True)
    wire(ax, [(205, 104), (205, 96)], BLUE, arrow="end")
    wire(ax, [(224, 104), (224, 99), (241, 99), (241, 96)], BLUE, arrow="end")
    wire(ax, [(181, 56), (178.5, 56), (178.5, 106.5), (181, 106.5)], BLUE, arrow="end")
    wire(ax, [(233, 117), (229, 117)], RED, arrow="end")
    wire(ax, [(260, 104), (260, 96)], RED, arrow="end")
    wire(ax, [(248, 104), (248, 101.5), (213, 101.5), (213, 96)], RED, arrow="end")

    wire(ax, [(98, 136), (116, 136)], INK, arrow="both")
    lab(ax, 107.5, 138, "Wi-Fi", INK, 7)
    wire(ax, [(162, 124), (172, 124), (172, 117), (181, 117)], INK, arrow="both")
    lab(ax, 118, 113, "UDP port 4210: drive commands in,\ntelemetry (33 values) out at 10 Hz", INK, 6.6, va="top")
    wire(ax, [(181, 149), (172, 149), (172, 140), (162, 140)], INK, arrow="end")
    lab(ax, 118, 150, "Video: HTTP MJPEG from each phone", INK, 6.6)
    wire(ax, [(98, 70), (166, 70), (166, 110), (181, 110)], BLUE, ls="--", arrow="end")
    lab(ax, 109, 68, "USB cable: flash firmware\n+ bench test (115200 baud)", BLUE, 6.6, va="top")

    lab(ax, 12, 28, "What the contractor hands over", INK, 8.5, va="top", weight="bold")
    lab(ax, 12, 23, W("A rover wired exactly to the pin map (connection diagrams PDF), power rails measured "
                      "(6.0 V servo, 5.0 V logic), phones bolted rigidly on the camera bar, switch / fuse / battery / "
                      "ESP32 USB port reachable without tools, every wire labelled at both ends, and the bring-up "
                      "tests on page 4 done with results written down.", 205), INK, 7.2, va="top")
    pages.append(fig)

    # ---- B2: rover hardware block diagram
    fig, ax = page("Rover hardware block diagram",
                   "Power flow (coloured) and control signals (blue). Exact pins and wire-level detail are in the "
                   "connection diagrams PDF.", 2, T, "Block diagrams")
    box(ax, 12, 146, 48, 28, "Battery", "2S Li-ion with BMS\n7.4 V (8.4 V full)\n2500 mAh ≈ 18.5 Wh", fs=6.8)
    box(ax, 12, 122, 48, 14, "3 A fuse", "right after the battery", fs=6.6, tfs=7.8)
    box(ax, 12, 98, 48, 14, "Rocker switch", "rear, cuts everything", fs=6.6, tfs=7.8)
    wire(ax, [(36, 146), (36, 136)], RED, 2, "end"); wire(ax, [(36, 122), (36, 112)], RED, 2, "end")
    wire(ax, [(36, 98), (36, 88), (68, 88)], RED, 2)
    lab(ax, 38, 90, "BAT 7.4-8.4 V, 18 AWG", RED, 6.4)
    wire(ax, [(68, 79), (68, 178)], RED, 2.2)
    box(ax, 12, 46, 48, 34, "Rules", "", fs=6.4, tfs=7.8, ec=RULE)
    lab(ax, 14.5, 72, "• All grounds joined\n• 1000 µF on battery\n   at the drivers\n• 1000 µF on 6 V rail\n"
                       "• 0.1 µF on each motor\n   and each DRV8833 VM", INK, 6.3, va="top", linespacing=1.3)

    box(ax, 76, 128, 54, 22, "XL4015 buck", "set to 6.0 V BEFORE\nconnecting servos", fs=6.6)
    box(ax, 76, 98, 54, 22, "5 V UBEC (3 A)", "check 5.0 V before\nconnecting the ESP32", fs=6.6)
    box(ax, 76, 68, 54, 22, "Battery divider", "20 k / 10 k\n(optional, to read voltage)", fs=6.6)
    for yy in (139, 109, 79):
        wire(ax, [(68, yy), (76, yy)], RED, 1.6, "end"); dot(ax, 68, yy, RED)
    lab(ax, 76, 125, "6 V rail → 4 servos", AMB, 6.6, va="top", weight="bold")
    wire(ax, [(130, 109), (146, 109)], VIO, 1.6, "end"); lab(ax, 131, 110.5, "5 V → VIN", VIO, 6.2)
    wire(ax, [(130, 79), (146, 79)], BLUE, 1.2, "end"); lab(ax, 131, 80.5, "sense", BLUE, 6.2)
    lab(ax, 76, 95, "5 V rail → ESP32 + HC-SR04", VIO, 6.6, va="top", weight="bold")

    box(ax, 146, 36, 50, 136, "ESP32 DevKit", "Main controller\n\nRuns the firmware\nfrom Member 4\n\nWi-Fi link to laptop\n\n"
                                            "3.3 V pin powers\nMPU6050, encoders,\nDRV8833 SLP pins", fs=6.8)
    wire(ax, [(68, 178), (234, 178), (234, 166)], RED, 1.8, "end")
    wire(ax, [(208, 178), (208, 147), (234, 147), (234, 144)], RED, 1.8, "end"); dot(ax, 208, 178, RED)
    lab(ax, 140, 179.5, "VM: battery straight to both motor drivers", RED, 6.4)

    rows = [  # y, h, title, body, signal label, direction (out/in), power tag
        (150, 16, "DRV8833 #1", "front motor driver", "PWM × 4", "out", ("VM", RED)),
        (128, 16, "DRV8833 #2", "rear motor driver", "PWM × 4", "out", ("VM", RED)),
        (108, 14, "4 × MG90S servo", "steering, one per wheel", "PWM × 4", "out", ("6 V", AMB)),
        (90, 13, "HC-SR04", "front distance", "TRIG / ECHO", "both", ("5 V", VIO)),
        (72, 13, "MPU6050", "gyro + tilt", "I²C", "both", ("3.3 V", GRN)),
        (54, 13, "4 × LM393 encoder", "wheel turns", "pulses × 4", "in", ("3.3 V", GRN)),
        (38, 11, "Status + sync LED", "link / camera timing", "on / off", "out", None),
    ]
    for y, h, t, b, s, d, p in rows:
        box(ax, 214, y, 40, h, t, b, fs=6.2, tfs=7.4)
        yc = y + h / 2
        wire(ax, [(196, yc), (214, yc)], BLUE, 1.2, {"out": "end", "in": "start", "both": "both"}[d])
        lab(ax, 205, yc + 1, s, BLUE, 5.6, ha="center")
        if p and p[0] != "VM":
            ax.add_patch(Rectangle((254, y + h - 6), 11, 6, fc=p[1], ec="none", zorder=3))
            lab(ax, 259.5, y + h - 3, p[0], "white", 6, ha="center", va="center", weight="bold")
    for y, t in ((150, "FL + FR\nmotors"), (128, "RL + RR\nmotors")):
        box(ax, 262, y, 23, 16, t, "", fs=6, tfs=7, center=True)
        wire(ax, [(254, y + 8), (262, y + 8)], RED, 1.6, "end")
    legend(ax, 12, 22, [(RED, "Battery 7.4-8.4 V", "-"), (AMB, "6 V servo rail", "-"), (VIO, "5 V rail", "-"),
                        (GRN, "3.3 V (from ESP32)", "-"), (BLUE, "Signal", "-")])
    lab(ax, 248, 22, "Phones: own batteries,\nnot wired here", MUT, 6.4, va="center")
    pages.append(fig)

    # ---- B3: software block diagram (context)
    fig, ax = page("Software block diagram (for context)",
                   "What runs on the laptop and on the ESP32. Amber boxes depend on the contractor's hardware being "
                   "wired and mounted exactly as specified.", 3, T, "Block diagrams")
    lab(ax, 12, 176, "LAPTOP (Python), Member 4", BLUE, 8.5, va="top", weight="bold")
    L = [("Capture", "photos from both\nphones over Wi-Fi", True), ("Calibration", "lens + stereo\nrectify", False),
         ("Stereo depth", "SGBM, Z = f·B/d", False), ("Odometry", "ORB + ICP,\ntrust filter", False),
         ("Mapping", "TSDF 3-D map,\n5 cm 2-D grid", False), ("Planner", "A*, frontiers,\ngeofence", False),
         ("Navigator", "path → moves\n(PT / PD / D / T)", False)]
    for i, (t, b, hw) in enumerate(L):
        x = 12 + i * 39.5
        box(ax, x, 140, 34, 24, t, b, fs=6.6, tfs=8, ec=AMB if hw else INK, lw=1.6 if hw else 1.1)
        if i: wire(ax, [(x - 5.5, 152), (x, 152)], INK, 1.1, "end")
    lab(ax, 48, 108, "ESP32 FIRMWARE (C++), Member 4", BLUE, 8.5, va="top", weight="bold")
    E = [("Comms", "UDP 4210 / USB\n115200, watchdog", True), ("Commands", "parse PT, PD, D,\nT, M, S, E, H …", False),
         ("Modes", "manual / explore /\nreturn home / park", False), ("Safety", "stop < 20 cm,\nslow < 45 cm, tilt > 25°", False),
         ("Motion", "straight, turn,\n4-wheel steer", False), ("Outputs", "PWM to DRV8833\n+ MG90S servos", True)]
    for i, (t, b, hw) in enumerate(E):
        x = 12 + i * 46
        box(ax, x, 70, 40, 24, t, b, fs=6.6, tfs=8, ec=AMB if hw else INK, lw=1.6 if hw else 1.1)
        if i: wire(ax, [(x - 6, 82), (x, 82)], INK, 1.1, "end")
    box(ax, 150, 36, 86, 18, "Sensor drivers", "HC-SR04 distance, LM393 encoder counts,\nMPU6050 heading + tilt", fs=6.6,
        tfs=8, ec=AMB, lw=1.6)
    wire(ax, [(170, 54), (170, 70)], INK, 1.1, "end"); wire(ax, [(220, 54), (220, 70)], INK, 1.1, "end")
    wire(ax, [(266, 140), (266, 120), (40, 120), (40, 94)], BLUE, 1.3, "end")
    lab(ax, 150, 121.5, "move commands over Wi-Fi (UDP 4210)", BLUE, 6.8)
    wire(ax, [(22, 94), (22, 140)], GRN, 1.3, "end")
    lab(ax, 24, 136, "telemetry 10 Hz:\nheading, distance,\nmode, safety, battery", GRN, 6.4, va="top")
    lab(ax, 12, 40, "Status, " + DATE + ":", INK, 7.6, va="top", weight="bold")
    lab(ax, 12, 35, W("The code is written and has been tested in simulation only, and the firmware compiles for the ESP32. "
                      "Nothing has been tested on real hardware yet; that starts when the contractor hands over the wired rover.", 72), INK, 7, va="top")
    ax.add_patch(Rectangle((246, 30), 6, 4, fc="white", ec=AMB, lw=1.6)); lab(ax, 254, 32, "needs contractor's hardware", INK, 6.6, va="center")
    pages.append(fig)

    # ---- B4: requirements + acceptance
    fig, ax = page("Build requirements and acceptance tests",
                   "From the team's hardware guide and camera requirements. Do the tests in order and write the "
                   "results down; Member 4 signs off after tests 4-13 with the laptop.", 4, T, "Block diagrams")
    req = [
        ("Chassis", "4 identical corner modules: BO motor + MG90S steer + LM393 encoder. Wheelbase and track 180 mm (design value, report the measured one)."),
        ("Wheels", "Robu 65 mm wheels. Encoder disc on each motor's rear shaft (firmware expects 20 slots: report yours)."),
        ("Steering", "±90° per wheel. Leave a loose wire loop so encoder and motor wires do not snag."),
        ("Battery", "2S Li-ion with BMS, 7.4 V (8.4 V full), 2500 mAh. Velcro, removable without tools."),
        ("Protection", "3 A fuse right after the battery; rocker switch at the rear cuts everything."),
        ("Rails", "Servo rail 6.0 V ± 0.1 (XL4015). Logic rail 5.0 V (UBEC). All grounds joined."),
        ("Wire", "18 AWG for battery, fuse, switch, drivers, regulators. 22 AWG or jumpers for signals."),
        ("Capacitors", "1000 µF across battery at drivers; 1000 µF on 6 V rail; 0.1 µF across each motor and at each DRV8833 VM."),
        ("Sensors", "HC-SR04 at the front centre, facing forward. MPU6050 flat, firm, near the centre."),
        ("Cameras", "2 phones in landscape, bolted rigidly on a ≈ 330-350 mm bar (measure the phones), 150-170 mm apart lens-to-lens, lens 235-250 mm high, same height within 1 mm, tilt ~10° down and lockable. Nothing in view."),
        ("Mass", "≤ 2 kg all-up with phones. Weigh and report."),
        ("Access", "Switch, fuse, battery, ESP32 USB port reachable without tools. Vent slots over DRV8833s and XL4015."),
        ("Labels", "Every wire labelled at both ends (FL, FR, RL, RR, 6 V, 5 V, BAT)."),
    ]
    table(ax, 12, 182, ["Item", "Requirement"], req, [22, 112], fs=7.4, rh=7.4, wraps=[20, 76])
    tests = [
        ("1", "Each part on arrival works (motor spins, servo sweeps, ESP32 blinks, HC-SR04 reads, MPU6050 at 0x68)"),
        ("2", "Power board alone: 6.0 V ± 0.1 servo rail, 5.0 V rail, battery V on driver VM"),
        ("3", "Power OFF: no short between any rail and GND"),
        ("4", "ESP32 on 5 V rail, firmware flashed: telemetry on laptop *"),
        ("5", "One motor stall current under ≈ 1.2 A"),
        ("6", "Each motor fwd / back from laptop: right wheel, right way *"),
        ("7", "Each servo 0°, +45°, -45°: right wheel, right way, straight at 0° *"),
        ("8", "Each encoder: one wheel turn = number of disc slots *"),
        ("9", "HC-SR04 at 15 cm / 50 cm / 1 m within ≈ 2 cm *"),
        ("10", "Tilt left / right / nose up: signs correct *"),
        ("11", "Battery monitor (if fitted) within 0.1 V of multimeter *"),
        ("12", "Floor drive: forward, spin, crab; no drag, no snagged wires *"),
        ("13", "Drive slowly at a wall: stops before 20 cm *"),
        ("14", "30-minute run: nothing loose or hot"),
        ("15", "Status LED: steady with the laptop connected, blinking within 2 s of disconnecting *"),
    ]
    yb = table(ax, 152, 182, ["#", "Bring-up test (pass condition)"], tests, [8, 125], fs=7.4, rh=7.4, wraps=[4, 82])
    lab(ax, 152, yb - 3, W("* done together with Member 4 at the laptop. Wrong direction or trim is fixed in the "
                           "firmware settings (INVERT, SERVO_DIR, TRIM, GYRO_SIGN): just report it, do not re-wire.",
                           100), MUT, 6.4, va="top")
    pages.append(fig)
    return pages


def save(pages, name):
    path = os.path.join(OUT, name)
    with PdfPages(path) as pdf:
        for i, f in enumerate(pages, 1):
            pdf.savefig(f)
            f.savefig(os.path.join(PREV, f"{name[:-4]}_{i}.png"), dpi=110)
            plt.close(f)
    print("wrote", path)


if __name__ == "__main__":
    save(block_pages(), "Vishwa_Rover_Block_Diagrams.pdf")
