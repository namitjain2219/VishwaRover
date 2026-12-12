"""Vishwa Rover progress review deck (11 Dec 2026). Run from this folder: python deck.py"""
import json, sys
from pathlib import Path
from deckkit import Text, Rect, Line, Pic, Slide, pic_fit, render, write_pptx, write_pdf

HERE = Path(__file__).parent
OUT = HERE.parent
A = OUT / "Assets"
N = json.load(open(A / "sim_numbers.json"))
ANC = json.load(open(A / "concept_anchors.json"))
R = N["report"]; TE = R["trajectory_error"]

INK, MUT, DIM, RULE = "15181C", "555D68", "868D97", "D3D8DE"
BLUE, AMB, GRN, RED, VIO = "1F66D1", "B56A00", "0F7F52", "C4362B", "6E45C9"
BG = "F3F4F6"
TOTAL = 26
slides = []


def S(kicker, title, notes=""):
    s = Slide(notes=notes, bg=BG)
    n = len(slides) + 1
    s.add(Text(0.6, 0.42, 9, 0.3, [kicker.upper()], size=11, color=BLUE, role="label"),
          Text(0.6, 0.68, 12.1, 0.7, [title], size=28, role="head"),
          Text(0.6, 7.02, 8, 0.25, ["VISHWA ROVER  ·  Progress Review  ·  11 Dec 2026"], size=9, color=DIM, role="label"),
          Text(11.73, 7.02, 1.0, 0.25, [f"{n:02d} / {TOTAL}"], size=9, color=DIM, role="label", align="r"))
    slides.append(s)
    return s


def T(x, y, w, h, paras, size=14, **k):
    return Text(x, y, w, h, paras, size=size, **k)


def bullets(x, y, w, items, size=14, gap=6, color=INK, h=None):
    paras = [{"runs": [("—  ", {"color": BLUE}), *(it if isinstance(it, list) else [(it, {})])], "after": gap} for it in items]
    return Text(x, y, w, h or 0.42 * len(items) + 0.3, paras, size=size, color=color)


def box(x, y, w, h, title, sub="", col=MUT, tsize=13, ssize=10.5, dash=False):
    els = [Rect(x, y, w, h, fill="FFFFFF", line=col, lw=1.1, dash=dash)]
    paras = [[(title, {"role": "head", "size": tsize})]]
    if sub:
        paras.append([(sub, {"color": MUT, "size": ssize})])
    els.append(Text(x + 0.12, y, w - 0.24, h, paras, size=tsize, valign="m", align="c", pitch=1.15))
    return els


def arrow(x1, y1, x2, y2, col=MUT, dash=False, both=False, lw=1.4):
    return Line(x1, y1, x2, y2, color=col, lw=lw, dash=dash, arrow="both" if both else "end")


def table(x, y, cols, rows, size=11.5, rh=0.36, head_col=MUT, colors=None):
    els = []
    cx = [x]
    for w in cols:
        cx.append(cx[-1] + w)
    for r, row in enumerate(rows):
        yy = y + r * rh
        for c, cell in enumerate(row):
            col = head_col if r == 0 else (colors[r][c] if colors and colors.get(r) and colors[r].get(c) else INK)
            els.append(Text(cx[c] + 0.05, yy, cols[c] - 0.1, rh, [str(cell)], size=size if r else size - 1,
                            color=col, role="label" if r == 0 else "body", valign="m"))
        els.append(Line(x, yy + rh, cx[-1], yy + rh, color=RULE if r else "A3AAB3", lw=0.75))
    return els


def caption(x, y, w, txt, col=MUT, size=10):
    return Text(x, y, w, 0.3, [txt], size=size, color=col, role="body")


CONCEPT = "Proposed Conceptual Design — Subject to Hardware Integration"
SIMLBL = "Simulated room · recorded 11 Dec 2026 · not real-world data"

# ------------------------------------------------------------------ 1 title
s = Slide(bg=BG, notes="MSR format: title, division, group, day/date, presenters, guide, department, institute. PRNs to be added by each member.")
s.add(pic_fit(A / "concept_hero.png", 6.9, 0.2, 6.3, 6.6),
      Text(0.7, 0.75, 6, 0.3, ["EDI 1 · MID-SEMESTER PROGRESS REVIEW"], size=12, color=BLUE, role="label"),
      Text(0.7, 1.1, 6.6, 1.2, ["VISHWA ROVER"], size=54, role="head"),
      Text(0.7, 2.15, 6.2, 1.0, ["Live 3D mapping and self-checked localization for signal-independent rover navigation"], size=17, color=MUT),
      *table(0.7, 3.35, [1.9, 4.2], [["", ""], ["Division", "CS-F"], ["Group", "04"], ["Day / date", "Friday, 11 December 2026"],
                                    ["Project guide", "Prof. Saraswati Patil"],
                                    ["Department", "DESH, VIT Pune"]], size=12.5, rh=0.34),
      Text(0.7, 5.55, 6.2, 1.2, [[("Presented by  ", {"color": MUT}), ("Namit Chetan Jain", {"bold": True}), (" on behalf of Group 04", {"color": MUT})],
                                 [("Mahesh Navle · Navneet Garg · Tejal Narkhede · Namit Jain · Viraj Nandanwar", {"color": INK})]], size=12.5, after=4),
      Text(7.2, 6.85, 5.9, 0.3, ["Render: " + CONCEPT], size=9, color=DIM, role="label", align="r"))
slides.append(s)

# ------------------------------------------------------------------ 2 overview
s = S("Overview", "A low-cost rover that maps a room in 3D and finds its way back",
      "One-sentence pitch, then the three parts.")
cols = [("SEE", "Two Android phones on a rigid bar form a stereo camera. They stream over Wi-Fi to the laptop.", BLUE),
        ("MAP", "The laptop turns image pairs into depth, point clouds, a 3D mesh and a 2D floor plan, and checks its own pose.", GRN),
        ("MOVE", "An ESP32 drives 4 wheels with 4-wheel steering, keeps the safety rules, and can return home on its own.", AMB)]
for i, (h, b, c) in enumerate(cols):
    x = 0.6 + i * 4.1
    s.add(Text(x, 1.9, 3.7, 0.6, [h], size=30, role="head", color=c),
          Line(x, 2.6, x + 3.6, 2.6, color=RULE, lw=1),
          Text(x, 2.8, 3.6, 1.6, [b], size=15, color=INK))
s.add(Text(0.6, 4.7, 12, 0.4, ["Where we are on 11 Dec 2026"], size=16, role="head"),
      bullets(0.6, 5.15, 12, [
          "Laptop software is written and passes 51 automated tests, but has only run on simulated and synthetic data.",
          "Robu parts are received; firmware boots on the ESP32 and sends telemetry. Motors, chassis and wiring are not built yet.",
          "Both phones stream to the laptop (10 Dec). Calibration on the real bar is the next step."], size=13.5, gap=4))

# ------------------------------------------------------------------ 3 problem
s = S("Problem and motivation", "Rescuers need a map of spaces they cannot see into",
      "Collapsed buildings, fire, tunnels: GPS and signals drop, LiDAR is expensive.")
s.add(bullets(0.6, 1.8, 6.2, [
    [("No GPS indoors or underground. ", {"bold": True}), ("The rover must know where it is from its own sensors.", {})],
    [("Links drop. ", {"bold": True}), ("Wi-Fi can fail behind walls, so the rover must stay safe and get back without it.", {})],
    [("LiDAR costs lakhs. ", {"bold": True}), ("A student team needs a camera-based option at a fraction of the price.", {})],
    [("Unsafe for people. ", {"bold": True}), ("Sending a small rover first reduces the risk to the first responders.", {})]], size=15, gap=12),
    Text(7.4, 1.8, 5.3, 0.4, ["OUR ANSWER"], size=11, color=BLUE, role="label"),
    Text(7.4, 2.15, 5.3, 2.4, ["Stereo vision from two phones + wheel odometry + gyro, fused on a laptop into a 3D map that checks itself."], size=21, role="head", pitch=1.2),
    Line(7.4, 4.6, 12.7, 4.6, color=RULE),
    *table(7.4, 4.75, [2.6, 2.7], [["", ""], ["Parts bought (Robu)", "₹4,224"], ["Cameras", "2 phones, already owned"], ["Processing", "Existing laptop"]], size=13, rh=0.4))

# ------------------------------------------------------------------ 4 objectives
s = S("Objectives", "Five objectives, each with a number we can test",
      "Targets come from the components & goal document and ROADMAP 13.3. None are met on real hardware yet.")
s.add(*table(0.6, 1.75, [3.4, 5.0, 3.7], [
    ["OBJECTIVE", "MEASURABLE TARGET", "STATUS 11 DEC"],
    ["Accurate stereo depth", "≤ 2 % depth error up to 3 m", "Sim: 0.62 % median"],
    ["Good calibration", "Reprojection < 0.5 px · baseline ± 3 mm", "Synthetic: 0.13 px"],
    ["3D map of a room", "Mesh + floor plan of a 3 × 3 m course", "Sim room only"],
    ["Autonomous exploring", "No collisions · ≥ 60 % coverage", "Not tested on rover"],
    ["Return to start point", "Home within 30 cm in 5/5 runs", "Not tested on rover"],
    ["Reliable platform", "30 min driving with no ESP32 reset", "Not tested"],
    ["Demo", "Full demo + backup video by 30 Dec", "Planned"]], size=13.5, rh=0.55,
    colors={i: {2: AMB} for i in range(1, 8)}))
s.add(caption(0.6, 6.3, 12, "Sim = our simulator; synthetic = computer-generated calibration images. Neither counts as a real-world result."))

# ------------------------------------------------------------------ 5 hero with callouts
s = S("Proposed rover", "One rover: stereo phone bar on top, two decks of electronics below",
      "Concept render from our own 3D model of the planned parts. Not a photo: the rover is not built yet.")
H = ANC["concept_hero"]; iw, ih = H["size"]
px, py, pw = 3.3, 1.35, 6.7
ph = pw * ih / iw
s.add(Pic(str(A / "concept_hero.png"), px, py, pw, ph))
sc = pw / iw
labels = [("phones", "2 Android phones · landscape · lenses ~16 cm apart", "r", 1.7),
          ("bar", "Aluminium bar ~340 mm on a post with 2 struts", "l", 2.6),
          ("esp32", "Upper deck: ESP32 + MPU-6050 gyro", "l", 4.0),
          ("battery", "Lower deck: 2S battery, drivers, regulators", "r", 4.5),
          ("sonar", "HC-SR04 ultrasonic, front", "l", 5.4),
          ("wheel_fl", "65 mm wheels · BO motors · MG90S steering", "r", 6.2)]
for key, txt, side, ly in labels:
    ax, ay = H["pts"][key]
    X, Y = px + ax * sc, py + ay * sc
    if side == "l":
        s.add(Text(0.6, ly - 0.25, 3.0, 0.5, [txt], size=11.5, align="r", valign="m"), Line(3.65, ly, X, Y, color="A3AAB3", lw=0.9))
    else:
        s.add(Text(10.3, ly - 0.25, 2.6, 0.5, [txt], size=11.5, valign="m"), Line(X, Y, 10.2, ly, color="A3AAB3", lw=0.9))
    s.add(Rect(X - 0.04, Y - 0.04, 0.08, 0.08, fill=BLUE, oval=True))
s.add(caption(0.6, 6.7, 12, CONCEPT, col=AMB))

# ------------------------------------------------------------------ 6 views
s = S("Views and camera mount", "Front, side and top views with the planned dimensions",
      "Dimensions are design values from the execution plan; they will be measured after the chassis is built.")
for i, (f, lbl) in enumerate([("concept_front.png", "FRONT"), ("concept_side.png", "SIDE"), ("concept_top.png", "TOP")]):
    x = 0.5 + i * 3.05
    s.add(pic_fit(A / f, x, 1.5, 2.9, 3.6), caption(x, 5.15, 2.9, lbl))
s.add(Text(9.85, 1.5, 3.0, 0.3, ["PLANNED SIZES"], size=11, color=BLUE, role="label"),
      *table(9.85, 1.85, [1.75, 1.25], [["", ""], ["Wheel square", "180 mm"], ["Wheel Ø", "65 mm"], ["Deck height", "≈ 135 mm"],
                                        ["Camera bar", "≈ 340 mm"], ["Lens spacing", "15–17 cm"], ["Camera tilt", "≈ 10° down"], ["Mass target", "≤ 2 kg"]], size=12, rh=0.4),
      Text(0.5, 5.6, 9.0, 0.9, ["The phones and bar form one rigid unit: it is calibrated on a stand and then bolted to the rover unchanged, so the calibration stays valid."], size=13, color=MUT),
      caption(0.5, 6.7, 12, CONCEPT, col=AMB))

# ------------------------------------------------------------------ 7 system architecture
s = S("System architecture", "The laptop thinks, the ESP32 acts, the phones see",
      "Blue = data, amber = control, dashed = wireless.")
s.add(*box(0.6, 1.9, 2.6, 1.0, "Phone L", "IP Webcam · HTTP MJPEG", BLUE),
      *box(0.6, 3.3, 2.6, 1.0, "Phone R", "IP Webcam · HTTP MJPEG", BLUE),
      *box(4.6, 1.6, 4.0, 3.0, "", "", MUT),
      Text(4.75, 1.68, 3.7, 0.3, ["LAPTOP · Python"], size=11, color=BLUE, role="label"),
      bullets(4.75, 2.05, 3.75, ["capture + timestamps", "calibration · stereo depth", "3D map · pose check", "floor plan · A* routes", "dashboard (planned)"], size=12, gap=1),
      *box(10.0, 1.6, 2.7, 1.5, "ESP32", "firmware C++ · 50 Hz loop\nsafety · odometry · return home", AMB, ssize=10),
      *box(10.0, 3.6, 2.7, 1.0, "Motors + servos", "2× DRV8833 · 4× MG90S", MUT),
      *box(10.0, 5.1, 2.7, 1.0, "Sensors", "HC-SR04 · MPU-6050 · 4× LM393", MUT),
      arrow(3.2, 2.4, 4.6, 2.6, BLUE, dash=True), arrow(3.2, 3.8, 4.6, 3.6, BLUE, dash=True),
      arrow(8.6, 2.15, 10.0, 2.15, AMB, dash=True), arrow(10.0, 2.65, 8.6, 2.65, BLUE, dash=True),
      arrow(11.35, 3.1, 11.35, 3.6, AMB), Line(12.7, 5.6, 12.95, 5.6, color=BLUE, lw=1.4), Line(12.95, 5.6, 12.95, 2.6, color=BLUE, lw=1.4), arrow(12.95, 2.6, 12.7, 2.6, BLUE),
      Text(8.65, 1.7, 1.35, 0.4, ["commands"], size=10, color=AMB, role="label", align="c"),
      Text(8.65, 2.7, 1.35, 0.6, ["telemetry\n33 fields 10 Hz"], size=10, color=BLUE, role="label", align="c"),
      Text(3.15, 2.95, 1.45, 0.3, ["Wi-Fi video"], size=10, color=BLUE, role="label", align="c"),
      Text(0.6, 5.0, 8.0, 1.4, [[("Link: ", {"bold": True}), ("USB serial on the bench, Wi-Fi UDP port 4210 on the floor. ", {}),
                                ("If the laptop link is lost for 1.5 s the ESP32 stops, and with autonomy armed it returns home along its breadcrumbs.", {"color": MUT})]], size=13))

# ------------------------------------------------------------------ 8 components
s = S("Hardware components", "Robu order received and checked: ₹4,224",
      "All items below were received (10 Dec doc). Local parts (MDF, aluminium, bearings, bolts) are being bought.")
rows = [["ITEM", "QTY", "ROLE", "₹"],
        ["ESP32 DevKit", "1", "controller, Wi-Fi", "434"], ["BO motor 100 RPM", "4", "drive", "272"],
        ["MG90S servo", "4", "4-wheel steering", "504"], ["DRV8833 driver", "2", "motor drivers", "158"],
        ["2S 7.4 V 2500 mAh", "1", "battery (protected)", "699"], ["Charger", "1", "battery charging", "709"],
        ["UBEC 5 V / 3 A", "1", "ESP32 + sonar power", "304"], ["XL4015 buck @ 6.0 V", "1", "servo power", "259"],
        ["MPU-6050", "1", "gyro / tilt", "199"], ["LM393 speed sensor", "4", "wheel encoders", "192"],
        ["HC-SR04", "1", "front distance", "79"], ["65 mm wheels", "4", "", "116"], ["M3×40 standoffs", "set", "deck spacing", "299"]]
s.add(*table(0.6, 1.55, [2.6, 0.6, 2.3, 0.7], rows, size=11.5, rh=0.36),
      pic_fit(A / "concept_electronics_top.png", 7.5, 1.55, 4.3, 4.3),
      caption(7.5, 5.95, 5, "Lower deck layout, top view (proposed)", col=AMB),
      Text(7.5, 6.25, 5.3, 0.6, ["Front = top edge · green perfboard · red battery · blue XL4015 · black UBEC · purple DRV8833"], size=10, color=MUT))

# ------------------------------------------------------------------ 9 connections
s = S("Hardware connection diagram", "Power and signal paths, with the pins assigned in firmware",
      "Pins come from firmware config.h and are marked PROPOSAL until M2/M5 confirm wiring. Wiring is not built yet.")
s.add(*box(0.5, 1.6, 2.2, 0.8, "2S battery 7.4 V", "", RED), *box(0.5, 2.85, 2.2, 0.8, "3 A fuse + switch", "", RED),
      *box(0.5, 4.1, 2.2, 0.8, "XL4015: 6.0 V", "servo rail", RED), *box(0.5, 5.35, 2.2, 0.8, "UBEC: 5 V", "ESP32 VIN · HC-SR04", RED),
      arrow(1.6, 2.4, 1.6, 2.85, RED), arrow(1.6, 3.65, 1.6, 4.1, RED), Line(2.7, 3.25, 3.0, 3.25, color=RED),
      Line(3.0, 3.25, 3.0, 5.75, color=RED), arrow(3.0, 5.75, 2.7, 5.75, RED),
      Text(2.75, 2.9, 1.6, 0.3, ["to DRV8833 VM"], size=10, color=RED, role="label"),
      *box(4.6, 2.6, 2.6, 2.4, "ESP32", "3.3 V logic\nWi-Fi UDP 4210\nUSB serial", AMB))
pins = [("2× DRV8833 + 4 motors", "PWM · FL 25/26 · FR 27/14 · RL 32/33 · RR 4/13"),
        ("4× MG90S steering", "PWM · FL 5 · FR 16 · RL 17 · RR 15"),
        ("4× LM393 encoders", "GPIO in · FL 34 · FR 35 · RL 39 · RR 23"),
        ("HC-SR04", "GPIO · TRIG 18 · ECHO 19 (1k/2k divider)"),
        ("MPU-6050", "I²C · SDA 21 · SCL 22 · addr 0x68"),
        ("Sync LED · battery sense", "GPIO 2 · ADC 36 (20k/10k, disabled)")]
for i, (a, b) in enumerate(pins):
    y = 1.6 + i * 0.78
    s.add(Text(8.1, y, 4.8, 0.3, [a], size=13, role="head"), Text(8.1, y + 0.3, 4.8, 0.3, [b], size=11, color=MUT, role="mono"),
          Line(7.2, 3.8, 8.0, y + 0.25, color="A3AAB3", lw=0.8))
s.add(caption(0.5, 6.55, 12.3, "Pin numbers are assigned in firmware/config.h (marked PROPOSAL). Not yet wired or verified on hardware.", col=AMB))

# ------------------------------------------------------------------ 10 wireless cameras
s = S("Wireless camera architecture", "Two phones replace USB cameras: no cable to the rover",
      "Decided 10 Dec. Tapo cameras dropped. Phone IPs change per network: use DHCP reservation.")
s.add(pic_fit(A / "sim_left.png", 0.6, 1.7, 3.6, 2.05), pic_fit(A / "sim_right.png", 0.6, 3.95, 3.6, 2.05),
      caption(0.6, 6.05, 3.6, "Left / right frames (simulated)"),
      arrow(4.4, 2.7, 5.4, 3.5, BLUE, dash=True), arrow(4.4, 5.0, 5.4, 4.0, BLUE, dash=True),
      *box(5.5, 3.2, 2.6, 1.1, "Wi-Fi router", "same network as laptop", BLUE, dash=True),
      arrow(8.1, 3.75, 9.0, 3.75, BLUE),
      Text(9.1, 1.7, 3.8, 0.3, ["LAPTOP CAPTURE (capture/)"], size=11, color=BLUE, role="label"),
      bullets(9.1, 2.05, 3.8, ["http://<phone-ip>:8080/video", "one reader thread per phone", "timestamp model per camera", "auto-reconnect on drop", "stop-and-shoot: rover stops, then a pair is taken"], size=12.5, gap=3),
      Text(9.1, 4.6, 3.8, 1.5, [[("Why stop-and-shoot? ", {"bold": True}), ("The phones are not hardware-synced. Shooting while still removes motion error between left and right frames.", {"color": MUT})]], size=12.5),
      caption(0.6, 6.5, 12, "Verified: both phones streamed to the laptop on 10 Dec. Not yet verified: sync test, 10-minute stability, calibration.", col=AMB))

# ------------------------------------------------------------------ 11 stereo depth
d = N["depth"]
s = S("Stereo vision and depth", "Depth comes from how far a point shifts between the two images",
      "Z = f·B/d. Larger baseline B gives better depth at range. Sim baseline 12 cm, real phones about 16 cm.")
s.add(Text(0.6, 1.6, 4.6, 0.9, ["Z = f · B / d"], size=40, role="head", color=BLUE),
      Text(0.6, 2.55, 4.6, 1.3, [[("Z", {"bold": True}), (" distance  ·  ", {"color": MUT}), ("f", {"bold": True}), (" focal length (px)  ·  ", {"color": MUT}),
                                 ("B", {"bold": True}), (" lens spacing  ·  ", {"color": MUT}), ("d", {"bold": True}), (" pixel shift (disparity)", {"color": MUT})]], size=13),
      bullets(0.6, 3.5, 4.6, ["Rectify both images so matches lie on the same row", "SGBM block matching finds the shift d", "CLAHE evens out lighting", "Left/right check + WLS filter remove bad matches", "Blank, textureless areas are masked out"], size=12.5, gap=2),
      pic_fit(A / "sim_left.png", 5.6, 1.6, 3.5, 2.0), pic_fit(A / "sim_depth.png", 9.3, 1.6, 3.5, 2.0),
      caption(5.6, 3.62, 3.5, "Left image"), caption(9.3, 3.62, 3.5, "Depth (near = bright)"),
      *table(5.6, 4.05, [2.9, 1.0, 1.4, 1.0], [["RECIPE (SIM)", "VALID", "MEDIAN ERR", "TIME"],
                                              ["A  raw SGBM", "53 %", "0.68 %", "37 ms"], ["B  + CLAHE", "53 %", "0.75 %", "30 ms"],
                                              ["C  + L/R + WLS (default)", "44 %", "0.62 %", "65 ms"]], size=12, rh=0.4),
      caption(5.6, 5.75, 7.3, SIMLBL + " · real-phone accuracy test due 17 Dec", col=AMB))

# ------------------------------------------------------------------ 12 mapping
s = S("3D reconstruction and mapping", "Each stop adds a depth cloud; the map grows into a mesh",
      "Pipeline in mapping/build_map.py. Open3D TSDF returned empty in 0.20, so we use our own NumPy TSDF.")
steps = ["Depth to point cloud", "ORB visual odometry", "ICP refine (capped)", "Trust check", "Loop closure + pose graph", "TSDF fusion to mesh", "Floor plan (5 cm grid)"]
for i, st in enumerate(steps):
    y = 1.65 + i * 0.66
    s.add(*box(0.6, y, 3.2, 0.5, st, "", BLUE if i < 6 else GRN, tsize=12))
    if i:
        s.add(arrow(2.2, y - 0.16, 2.2, y, MUT))
s.add(pic_fit(A / "sim_cloud.png", 4.2, 1.55, 5.3, 3.65), caption(4.2, 5.25, 5.3, "Fused point cloud of the simulated room"),
      *table(9.8, 1.65, [1.9, 1.1], [["SIM RUN", ""], ["Frames", R["frames"]], ["Points", f"{R['points']:,}"], ["Triangles", f"{R['triangles']:,}"],
                                     ["Floor known", f"{R['floor']['known_m2']} m²"], ["Loop closures", R["loop_closures"]], ["Time", f"{R['seconds']} s"]], size=12, rh=0.4),
      caption(4.2, 6.5, 8.6, SIMLBL, col=AMB))

# ------------------------------------------------------------------ 13 trust
s = S("Self-checked localization", "Every new frame is checked before it is allowed into the map",
      "mapping/trust.py: compares visual and wheel motion, ICP fit and overlap.")
s.add(pic_fit(A / "sim_trust_cloud.png", 0.5, 1.5, 6.6, 4.8),
      Text(7.5, 1.6, 5.3, 0.3, ["THREE OUTCOMES"], size=11, color=BLUE, role="label"))
for i, (lbl, c, txt, n) in enumerate([("ACCEPT", GRN, "Camera and wheels agree, good overlap: fused at full weight.", R["accepted"]),
                                      ("DOWNWEIGHT", AMB, "Some doubt: fused, but counts less.", R["downweighted"]),
                                      ("REJECT", RED, "Disagreement: frame left out, pose from wheels + gyro.", R["rejected"])]):
    y = 2.0 + i * 1.15
    s.add(Text(7.5, y, 1.1, 0.8, [str(n)], size=34, role="head", color=c),
          Text(8.7, y + 0.02, 4.2, 0.3, [lbl], size=13, role="head", color=c),
          Text(8.7, y + 0.35, 4.2, 0.7, [txt], size=12, color=MUT))
s.add(Text(7.5, 5.5, 5.3, 0.8, ["Frames in the simulated run (27 total). Colours in the cloud show which frames each point came from."], size=12, color=INK),
      caption(0.5, 6.5, 12, SIMLBL, col=AMB))

# ------------------------------------------------------------------ 14 localization
s = S("Localization accuracy", "Camera + loop closure cut path error from 13.8 cm to 5.5 cm",
      "Simulator has ground truth. Wheels-only drifts 30 cm by the end of the loop.")
s.add(pic_fit(A / "sim_trajectory.png", 0.5, 1.5, 7.4, 4.8))
w, m, b = TE["wheels_only"], TE["map"], TE["before_loop_closure"]
s.add(*table(8.2, 1.7, [1.9, 0.95, 0.95, 0.95], [["SIM ERROR", "WHEELS", "NO LOOP", "FINAL"],
                                                   ["Mean path", f"{w['mean_cm']} cm", f"{b['mean_cm']} cm", f"{m['mean_cm']} cm"],
                                                   ["Max", f"{w['max_cm']} cm", f"{b['max_cm']} cm", f"{m['max_cm']} cm"],
                                                   ["End of loop", f"{w['end_cm']} cm", f"{b['end_cm']} cm", f"{m['end_cm']} cm"],
                                                   ["Heading mean", f"{w['mean_deg']}°", f"{b['mean_deg']}°", f"{m['mean_deg']}°"]], size=12, rh=0.45,
          colors={r: {3: GRN} for r in range(1, 5)}),
      Text(8.2, 4.2, 4.6, 1.6, ["Earlier comparison (phase 8 doc): RTAB-Map mean path error 39 cm on the same kind of run. The default engine will be chosen on real runs on 22 Dec."], size=12, color=MUT),
      caption(0.5, 6.5, 12, SIMLBL, col=AMB))

# ------------------------------------------------------------------ 15 autonomy flow
s = S("Autonomous navigation logic", "Observe, map, decide, move, check — one stop at a time",
      "Priority: E-stop > ESP32 safety > human > laptop autonomy > ESP32 return-home.")
loop = ["Stop + shoot pair", "Depth + cloud", "Update map + pose", "Trust check", "Pick goal (frontier / home)", "A* route to PT/PD", "Send move, read telemetry"]
cx, cy, rx, ry = 4.0, 4.0, 3.0, 2.05
import math
pos = []
for i, st in enumerate(loop):
    a = -math.pi / 2 + i * 2 * math.pi / len(loop)
    pos.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
for i, (x, y) in enumerate(pos):
    s.add(*box(x - 0.93, y - 0.28, 1.86, 0.56, loop[i], "", BLUE, tsize=11.5))
for i in range(len(pos)):
    (x1, y1), (x2, y2) = pos[i], pos[(i + 1) % len(pos)]
    dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    t = min(0.98 / max(abs(ux), 1e-6), 0.34 / max(abs(uy), 1e-6))
    s.add(arrow(x1 + ux * t, y1 + uy * t, x2 - ux * t, y2 - uy * t, MUT, lw=1.1))
s.add(Text(cx - 1.2, cy - 0.3, 2.4, 0.6, ["laptop loop"], size=12, color=DIM, role="label", align="c", valign="m"),
      Text(8.1, 1.6, 4.7, 0.3, ["SAFETY ALWAYS WINS (ESP32)"], size=11, color=RED, role="label"),
      *table(8.1, 1.95, [2.3, 2.4], [["", ""], ["Obstacle < 20 cm", "STOP"], ["Obstacle < 45 cm", "SLOW"], ["3 sonar misses", "FAULT → stop"],
                                     ["Tilt > 25°", "park autonomy"], ["No command 500 ms", "watchdog stop"], ["Link lost 1.5 s", "stop / return home"],
                                     ["Human input", "takes over at once"]], size=12, rh=0.42),
      caption(8.1, 5.5, 4.7, "15 s with no human (armed) → explore ≤ 10 m, ≤ 5 min, then return.", col=MUT),
      caption(0.6, 6.5, 12, "Laptop loop: navigator implemented + sim-tested; live loop (dashboard) not built. ESP32 rules: implemented, bench test pending.", col=AMB))

# ------------------------------------------------------------------ 16 return home
hr = N["routes"]["home"]; fr = N["routes"]["frontier"]
s = S("Return to position", "Two ways home: a route on the map, or ESP32 breadcrumbs",
      "Navigator (new, mapping/navigator.py) turns an A* path into PT/PD commands the firmware already understands.")
s.add(pic_fit(A / "sim_floorplan_routes.png", 0.5, 1.5, 5.6, 4.8),
      Text(6.5, 1.6, 3.0, 0.3, ["1 · MAP ROUTE (LAPTOP)"], size=11, color=BLUE, role="label"),
      bullets(6.5, 1.95, 3.0, ["A* on the 5 cm floor grid", "keep only line-of-sight corners", "turn-then-drive, ≤ 50 cm steps"], size=12, gap=2),
      Text(6.5, 3.35, 3.0, 0.3, [f"Home from frame 12 · {hr['length_m']} m"], size=11, color=MUT, role="label"),
      Text(6.5, 3.65, 3.0, 1.0, ["  ".join(hr["commands"][:3]) + "\n" + "  ".join(hr["commands"][3:])], size=12, role="mono", color=BLUE),
      Text(6.5, 4.45, 3.0, 0.3, [f"Nearest frontier · {fr['length_m']} m"], size=11, color=MUT, role="label"),
      Text(6.5, 4.75, 3.0, 0.6, ["  ".join(fr["commands"])], size=12, role="mono", color=AMB),
      Text(9.9, 1.6, 3.0, 0.3, ["2 · BREADCRUMBS (ESP32)"], size=11, color=AMB, role="label"),
      bullets(9.9, 1.95, 3.0, ["odometry + gyro pose", "drops a crumb every move", "link lost → retrace crumbs", "works with laptop off"], size=12, gap=2),
      Text(9.9, 4.0, 3.0, 1.4, ["Test target: home within 30 cm in 5/5 floor runs, plus 2 runs with the link pulled."], size=12, color=MUT),
      caption(0.5, 6.5, 12.3, "Blue = route home · amber = route to frontier · " + SIMLBL, col=AMB))

# ------------------------------------------------------------------ 17 software architecture
s = S("Software architecture", "Real module names, laptop and firmware",
      "Folder names are the repo folders under 05_Software & Code/vishwa-rover-mapping.")
mods = [("capture/", "camera.py · stereo_pair.py · record_run.py · sim.py", 0.6, 1.7),
        ("calibration/", "chessboard / ChArUco · health check", 0.6, 2.75),
        ("depth/", "stereo_depth.py (SGBM, CLAHE, WLS)", 0.6, 3.8),
        ("mapping/", "build_map · trust · floorplan · navigator", 4.6, 2.75),
        ("sensors/", "rover_link.py · auto_explore.py", 4.6, 4.85),
        ("common/", "config.py · geometry.py", 0.6, 4.85),
        ("firmware/rover_esp32/", "comms · net · autonomy · config.h", 8.6, 4.85),
        ("start.py", "one menu for every tool (26 items)", 8.6, 1.7),
        ("simworld/", "fake room + fake rover for testing", 8.6, 2.75)]
for name, sub, x, y in mods:
    c = AMB if "firmware" in name else (GRN if name in ("start.py", "simworld/") else BLUE)
    s.add(*box(x, y, 3.6, 0.8, name, sub, c, tsize=13, ssize=10))
s.add(arrow(4.2, 2.1, 4.6, 2.95, MUT), arrow(4.2, 3.15, 4.6, 3.15, MUT), arrow(4.2, 4.2, 4.6, 3.35, MUT),
      arrow(6.4, 3.55, 6.4, 4.85, MUT), arrow(8.2, 5.25, 8.6, 5.25, AMB, both=True),
      Text(8.6, 3.75, 3.6, 0.8, ["USB serial or Wi-Fi UDP\n33-field telemetry"], size=10.5, color=AMB, role="label", align="c"),
      caption(0.6, 6.0, 12, "tests/: 51 automated tests (calibration 11 · capture 14 · depth 8 · mapping 12 · navigator 6) — all pass on 11 Dec.", col=GRN))

# ------------------------------------------------------------------ 18 languages
s = S("Languages and technologies", "Python where we think, C++ where we act",
      "Choice of language follows where the code runs.")
s.add(Text(0.6, 1.6, 5.8, 0.5, ["Python 3.11 · laptop"], size=22, role="head", color=BLUE),
      bullets(0.6, 2.2, 5.8, ["Fast to write and test; huge vision ecosystem", "OpenCV 4.11 (contrib): calibration, SGBM, WLS", "NumPy / SciPy: geometry, our TSDF, A*",
                              "Open3D 0.20: point clouds, ICP, pose graph", "pyserial: rover link · PyYAML · matplotlib · pytest"], size=13, gap=4),
      Text(6.9, 1.6, 5.8, 0.5, ["C++ (Arduino) · ESP32"], size=22, role="head", color=AMB),
      bullets(6.9, 2.2, 5.8, ["Hard real-time 50 Hz loop on a ₹434 board", "Safety must run even if the laptop dies", "Wi-Fi UDP + USB serial, same protocol", "about 25 % of flash used", "Built with arduino-cli"], size=13, gap=4),
      Line(0.6, 5.0, 12.7, 5.0, color=RULE),
      Text(0.6, 5.15, 12, 0.9, [[("Also: ", {"bold": True}), ("IP Webcam (Android) for video · RTAB-Map as a second mapping engine for comparison · Git/GitHub for code · versions pinned in requirements-lock.txt.", {"color": MUT})]], size=13))

# ------------------------------------------------------------------ 19 codebase table
s = S("Codebase and modules", "About 8,200 lines, each module with an honest status",
      "Line counts from the repo on 11 Dec 2026.")
rows = [["MODULE", "LANG", "LINES", "TESTS", "STATUS"],
        ["firmware/rover_esp32", "C++", "1,412", "—", "Boots + telemetry on board; motion untested"],
        ["capture/", "Python", "1,597", "14", "Works with phones (stream); sync test pending"],
        ["calibration/", "Python", "1,173", "11", "Verified on synthetic images only"],
        ["depth/", "Python", "429", "8", "Verified in sim; real tuning pending"],
        ["mapping/ (+ navigator)", "Python", "1,763 + nav", "18", "Verified in sim; no real map yet"],
        ["sensors/", "Python", "660", "—", "Link code done; spin-scan explorer"],
        ["simworld/", "Python", "280", "—", "Working simulator"],
        ["common/", "Python", "220", "—", "Config + geometry"],
        ["dashboard/", "—", "0", "—", "Not started (planned 21 Dec)"]]
s.add(*table(0.6, 1.6, [2.8, 1.0, 1.3, 0.9, 6.1], rows, size=12.5, rh=0.46,
             colors={9: {4: RED}, 1: {4: AMB}, 2: {4: AMB}, 3: {4: AMB}, 4: {4: AMB}, 5: {4: AMB}}))

# ------------------------------------------------------------------ 20 code logic
code = open(HERE.parents[2] / "05_Software & Code/vishwa-rover-mapping/mapping/navigator.py", encoding="utf-8").read().splitlines()
i0 = next(i for i, l in enumerate(code) if l.startswith("def to_moves"))
excerpt = code[i0 + 3:i0 + 19]
s = S("Code logic", "From a path to motor commands: a real excerpt",
      "mapping/navigator.py, to_moves(). Turn by the bearing difference, then drive in equal short steps.")
s.add(Rect(0.6, 1.55, 7.6, 5.0, fill="101214", line=RULE, lw=0.75),
      Text(0.8, 1.7, 7.3, 4.8, [l.replace("    ", "  ") for l in excerpt], size=10.5, role="mono", pitch=1.3, color="C9D1D9"),
      Text(8.6, 1.6, 4.2, 0.3, ["WHAT IT DOES"], size=11, color=BLUE, role="label"),
      bullets(8.6, 1.95, 4.2, ["For each corner of the path, work out the bearing", "Turn = bearing − heading, wrapped to ±180°", "Skip turns under 3°", "Split long drives: 130 cm → 3 × 43 cm",
                               "Output PT (turn) / PD (drive) — commands the firmware already accepts"], size=12.5, gap=4),
      caption(8.6, 5.6, 4.2, "Tested: replaying the moves ends within 8 cm of the goal (test_navigator.py).", col=GRN))

# ------------------------------------------------------------------ 21 dashboard
s = S("Dashboard and expected output", "What the operator will see during the demo",
      "PROPOSED mock-up filled with simulator images and example telemetry. Dashboard code is not written yet (due 21 Dec).")
s.add(pic_fit(A / "concept_dashboard.png", 0.6, 1.5, 8.4, 4.75),
      Text(9.4, 1.6, 3.4, 0.3, ["PLANNED PANELS"], size=11, color=BLUE, role="label"),
      bullets(9.4, 1.95, 3.4, ["live left camera + depth", "growing 3D map / floor plan", "telemetry: battery, Wi-Fi, mode, safety", "buttons: set home, explore, go home, E-stop"], size=12.5, gap=4),
      Text(9.4, 4.4, 3.4, 1.4, ["One process owns the rover link, so commands never clash."], size=12.5, color=MUT),
      caption(0.6, 6.4, 12, "PROPOSED mock-up — not a screenshot of working software", col=AMB))

# ------------------------------------------------------------------ 22 V1 vs V2
s = S("V1 vs V2", "Same software, the computer moves onto the rover",
      "V2 is a proposal for after the EDI demo.")
s.add(Text(0.6, 1.6, 5.8, 0.5, ["V1 · this semester"], size=22, role="head", color=BLUE),
      Text(6.9, 1.6, 5.8, 0.5, ["V2 · proposed"], size=22, role="head", color=VIO))
rows = [("Compute", "Laptop does all 3D work", "Onboard computer (e.g. Jetson / Pi 5)"),
        ("Cameras", "2 phones over Wi-Fi", "Wired stereo module, hardware sync"),
        ("Range", "Within laptop Wi-Fi", "Fully onboard; Wi-Fi only for monitoring"),
        ("Mapping", "Stop-and-go", "Continuous while moving"),
        ("Safety", "ESP32 rules + breadcrumbs", "Same ESP32 layer kept"),
        ("Code", "Python modules", "Same modules, moved unchanged")]
for i, (k, a, b) in enumerate(rows):
    y = 2.3 + i * 0.66
    s.add(Text(0.6, y, 1.4, 0.5, [k], size=11, color=MUT, role="label", valign="m"),
          Text(2.0, y, 4.4, 0.5, [a], size=13.5, valign="m"), Text(6.9, y, 5.8, 0.5, [b], size=13.5, valign="m"),
          Line(0.6, y + 0.58, 12.7, y + 0.58, color=RULE, lw=0.75))

# ------------------------------------------------------------------ 23 progress matrix
STAT = {"C": ("COMPLETED", GRN), "I": ("IMPLEMENTED, NOT VERIFIED", BLUE), "P": ("IN PROGRESS", AMB), "N": ("PENDING", MUT), "X": ("PROPOSED", VIO)}
areas = [("Literature review", "C", "25-paper matrix"), ("Architecture", "C", "V1 design locked"), ("Hardware selection", "C", "V3 list"),
         ("Sourcing", "P", "Robu received; local parts buying"), ("Cameras (phones)", "P", "streams work; bar + calibration next"),
         ("Wireless link", "P", "video works; ESP32 UDP not field-tested"), ("Stereo calibration", "I", "synthetic only"),
         ("Depth", "I", "sim only"), ("3D mapping", "I", "sim only"), ("Localization", "I", "sim only"),
         ("Navigation / return home", "I", "navigator + breadcrumbs, sim/bench"), ("Motor control firmware", "I", "boot verified; no motors wired"),
         ("Mechanical chassis", "N", "drawings due 12 Dec"), ("Dashboard", "N", "mock-up only"), ("Integration", "N", "code freeze 24 Dec"),
         ("Testing", "P", "51 tests pass; hardware tests pending")]
s = S("Progress matrix · 11 Dec 2026", "Strong software base, hardware still to be built",
      "No percentages: status labels only. 'Verified in sim' is not counted as COMPLETED.")
for i, (a, k, note) in enumerate(areas):
    col, y = (0.6, 1.55 + i * 0.6) if i < 8 else (6.75, 1.55 + (i - 8) * 0.6)
    lbl, c = STAT[k]
    s.add(Rect(col, y + 0.12, 0.14, 0.14, fill=c, oval=True),
          Text(col + 0.3, y, 2.6, 0.3, [a], size=12.5, role="head"),
          Text(col + 0.3, y + 0.27, 5.6, 0.28, [[(lbl, {"color": c, "role": "label", "size": 9.5}), ("  ·  " + note, {"color": MUT, "size": 10.5})]], size=10.5))
s.add(Line(6.5, 1.6, 6.5, 6.3, color=RULE, lw=0.75))

# ------------------------------------------------------------------ 24 status chart + work done
counts = {k: sum(1 for _, kk, _ in areas if kk == k) for k in STAT}
s = S("Work completed and pending", "What is done, what is next",
      "Counts are the 16 areas of the progress matrix.")
for i, k in enumerate(["C", "I", "P", "N", "X"]):
    lbl, c = STAT[k]; y = 1.65 + i * 0.55
    s.add(Text(0.6, y, 2.9, 0.4, [lbl], size=10.5, color=c, role="label", valign="m"),
          Rect(3.5, y + 0.07, max(0.02, counts[k] * 0.45), 0.26, fill=c),
          Text(3.6 + counts[k] * 0.45, y, 0.5, 0.4, [str(counts[k])], size=13, role="head", valign="m"))
s.add(Text(0.6, 4.6, 6.0, 0.3, ["DONE AND VERIFIED"], size=11, color=GRN, role="label"),
      bullets(0.6, 4.95, 6.0, ["Parts received; ESP32 boots and reports telemetry", "Both phones stream to the laptop", "Full pipeline runs end-to-end in simulation; 51 tests pass"], size=12, gap=2),
      Text(7.0, 1.6, 5.8, 0.3, ["NEXT (OWNER · DATE)"], size=11, color=AMB, role="label"),
      *table(7.0, 1.95, [3.6, 2.2], [["", ""], ["Camera bar + phones fixed", "Navneet/Tejal · 13 Dec"], ["Stereo calibration (< 0.5 px)", "Tejal · 15 Dec"],
                                     ["Wheel modules + rolling chassis", "Mahesh · 17 Dec"], ["Depth accuracy on real pairs", "Tejal · 17 Dec"],
                                     ["Wiring harness + floor safety", "Navneet/Viraj · 19 Dec"], ["Live dashboard", "Namit · 21 Dec"],
                                     ["Laptop explore + map return home", "Namit · 22 Dec"], ["Engine choice on real runs", "Namit · 22 Dec"]], size=11.5, rh=0.46))

# ------------------------------------------------------------------ 25 challenges
s = S("Challenges and solutions", "The risks we know about, and what we are doing",
      "Blockers are mostly hardware timing.")
rows = [["CHALLENGE", "IMPACT", "SOLUTION"],
        ["Phones are not hardware-synced", "Bad depth while moving", "Stop-and-shoot; LED sync test"],
        ["Phone IPs change per network", "Streams fail to start", "DHCP reservation; IPs in config.yaml"],
        ["Blank walls, low light", "Holes in depth", "Texture mask; add light + texture on the course"],
        ["Wheel slip on turns", "Odometry drift (30 cm in sim)", "Visual odometry + trust check + loop closure"],
        ["Wi-Fi drops behind walls", "Laptop loses the rover", "ESP32 stops; breadcrumb return home"],
        ["Chassis not built yet", "No real motion tests", "Test camera bar on a trolley first"],
        ["One coder, heavy load", "Dashboard + autonomy late", "Build on the simulator first; code freeze 24 Dec"],
        ["Open3D 0.20 TSDF empty", "No mesh", "Own NumPy TSDF (done)"]]
s.add(*table(0.6, 1.6, [3.7, 3.3, 5.1], rows, size=12.5, rh=0.52))

# ------------------------------------------------------------------ 26 roadmap + conclusion
s = S("Roadmap and final demo", "From parts on a table to a demo on 30 December",
      "Dates from the 9 Dec execution plan.")
ms = [("13", "Phones on bar"), ("15", "Calibrated · CP1"), ("17", "Rolling chassis · depth test"), ("19", "Wired · floor safety · CP2"),
      ("21", "Dashboard · motion cal"), ("22", "Explore + return home"), ("24", "Code freeze · CP3"), ("26", "20 validation runs"),
      ("28", "Report · backup video"), ("30", "Final demo")]
x0, x1 = 0.8, 12.5
s.add(Line(x0, 2.6, x1, 2.6, color="A3AAB3", lw=1.5))
for i, (dd, t) in enumerate(ms):
    x = x0 + i * (x1 - x0) / (len(ms) - 1)
    c = GRN if dd == "30" else BLUE
    s.add(Rect(x - 0.07, 2.53, 0.14, 0.14, fill=c, oval=True),
          Text(x - 0.6, 1.95, 1.2, 0.4, [f"{dd} Dec"], size=12, role="head", align="c", color=c),
          Text(x - 0.6, 2.8, 1.2, 0.9, [t], size=10.5, align="c", color=MUT))
s.add(Text(0.6, 4.1, 6, 0.3, ["DEMO SCRIPT (5 MIN)"], size=11, color=BLUE, role="label"),
      bullets(0.6, 4.45, 6, ["Set home, drive manually, build the map live", "Hand over: rover explores on its own", "Go home to the recorded point", "Pull the link: ESP32 returns on its own"], size=12.5, gap=2),
      Text(7.0, 4.1, 5.8, 0.3, ["CONCLUSION"], size=11, color=GRN, role="label"),
      Text(7.0, 4.45, 5.8, 2.0, ["The software is ready and proven in simulation. The next three weeks are about proving it on the real rover, with numbers."], size=17, role="head", pitch=1.25))

assert len(slides) == TOTAL, len(slides)
pngs = []
rd = OUT / "_render"; rd.mkdir(exist_ok=True)
only = [int(a) for a in sys.argv[1:]]
for i, sl in enumerate(slides, 1):
    p = rd / f"slide_{i:02d}.png"
    if not only or i in only:
        render(sl, p, 1600 if only else 2400)
    pngs.append(p)
if not only:
    write_pptx(slides, OUT / "Vishwa_Rover_Progress_Review.pptx", title="Vishwa Rover — Progress Review", author="Group 04")
    write_pdf(pngs, OUT / "Vishwa_Rover_Progress_Review.pdf")
print("ok", len(slides))
