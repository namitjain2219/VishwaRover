"""New drawings for the code guide. Reuses the drawing helpers of the earlier book (read only)."""
import ast, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, "D:/VishwaRover-data/explained_pdf_source/scripts")
from figs_svg import F as OLD, T, B, L, A, P, R, C, svg, INK, BLUE, OR, GR, GREY, PALE, TEAL, SAND
V = Path.cwd()
LC = {"C++": OR, "Python": BLUE, "JavaScript": SAND, "HTML and CSS": GREY}
def blk(x, y, w, h, t, sub="", fill=TEAL, ink="#fff", a="start"):
    n = len(sub.split("\n")) if sub else 0; y0 = y + (h - (15 + n * 13.5)) / 2 + 12
    cx = x + 10 if a == "start" else x + w / 2
    return R(x, y, w, h, fill) + B(cx, y0, t, 13, ink, a) + (T(cx, y0 + 15, sub, 10.8, ink, a) if sub else "")

def arch():
    p = [B(0, 14, "On the rover", 14), B(262, 14, "On the laptop", 14), B(530, 14, "On the screen", 14)]
    p += [T(0, 30, "written in C++", 11, OR), T(262, 30, "written in Python", 11, BLUE), T(530, 30, "JavaScript, HTML, CSS", 11, GREY)]
    p += [L(0, 38, 170, 38, OR, 2), L(262, 38, 450, 38, BLUE, 2), L(530, 38, 680, 38, GREY, 2)]
    p += [blk(0, 54, 170, 58, "Talk", "comms.h, net.h", OR), blk(0, 118, 170, 58, "Decide", "autonomy.h, turn.h, straight.h", OR),
          blk(0, 182, 170, 58, "Protect", "safety.h", OR), blk(0, 246, 170, 58, "Sense and move", "ultrasonic.h, odometry.h,\nmotors.h", OR)]
    p += [blk(262, 54, 188, 58, "Link to the rover", "rover_link.py, hub.py", BLUE), blk(262, 118, 188, 58, "Web server", "server.py, video.py, jobs.py", BLUE),
          blk(262, 182, 188, 58, "Record photos", "camera.py, record_run.py", BLUE), blk(262, 246, 188, 58, "Build the map", "stereo_depth.py, build_map.py", BLUE)]
    p += [blk(530, 118, 150, 58, "The page", "index.html, main.js,\nflat.js, solid.js", GREY)]
    p += [A(174, 83, 258, 83, INK, 2, True), T(216, 66, "text lines", 11, INK, "middle"), T(216, 101, "Wi-Fi or USB", 10.5, GREY, "middle")]
    p += [A(454, 147, 526, 147, INK, 2, True), T(490, 136, "live link", 11, INK, "middle")]
    p += [B(530, 206, "Two phones", 13), T(530, 222, "send video over Wi-Fi", 11), A(526, 211, 454, 211, INK, 2)]
    p += [T(530, 270, "The map is built after\nthe drive, from saved files", 11, GREY), A(356, 240, 356, 245, INK, 1.4)]
    return svg(306, *p)

def langs(rows):
    m = max(r[1] for r in rows); p = []
    for i, (n, k, f) in enumerate(rows):
        y = 6 + i * 32; w = 400 * k / m
        p += [B(0, y + 16, n, 13), R(120, y, w, 23, LC[n]), T(120 + w + 10, y + 16, f"{k:,} lines in {f} files", 12)]
    return svg(len(rows) * 32 + 4, *p)

def key():
    s = [("main.js", "sees the key", "JavaScript"), ("server.py", "takes the message", "Python"), ("hub.py", "is it allowed?", "Python"),
         ("rover_link.py", "sends the line", "Python"), ("comms.h", "reads the line", "C++"), ("motors.h", "turns the wheels", "C++")]
    p = []; w = 100; g = 16
    for i, (n, t, l) in enumerate(s):
        x = i * (w + g); p.append(R(x, 34, w, 48, LC[l]) + B(x + w / 2, 54, n, 12.5, INK if l == "JavaScript" else "#fff", "middle") + T(x + w / 2, 70, t, 10.8, INK if l == "JavaScript" else "#fff", "middle"))
        if i < 5: p.append(A(x + w + 1, 58, x + w + g - 1, 58))
    for a, b, l in ((0, 100, "JavaScript"), (116, 448, "Python"), (464, 680, "C++")): p += [T((a + b) / 2, 18, l, 12, INK, "middle"), L(a, 26, b, 26, LC[l], 2)]
    p += [P("M630 86V112H50V88", GREY, 1.6, head=True), T(340, 106, "the status line comes back 10 times a second", 11.5, GREY, "middle")]
    p += [T(108, 132, "W held down", 11, INK, "middle"), T(398, 132, "M 150 150", 12, INK, "middle"), T(572, 132, "pulses on pins 16 and 2", 11, INK, "middle")]
    return svg(138, *p)

def fw():
    rows = [("The main file", [("rover_esp32.ino", "joins everything, runs the loop")], INK),
            ("Talk", [("comms.h", "commands, status"), ("lcd.h", "text display"), ("net.h", "send a line"), ("extras.h", "LED, signal")], GREY),
            ("Decide", [("autonomy.h", "who is in control, way home")], BLUE),
            ("Move", [("turn.h", "exact angle"), ("straight.h", "exact distance"), ("motors.h", "steering and power")], TEAL),
            ("Sense", [("ultrasonic.h", "distance ahead"), ("safety.h", "CLEAR to STOP"), ("wheel_sensor.h", "distance rolled"), ("odometry.h", "position"), ("soft_i2c.h", "sensor wires")], OR),
            ("Basics", [("config.h", "pins and numbers"), ("wheels.h", "the four wheels"), ("bootlog.h", "start diary"), ("secrets.h", "private Wi-Fi name")], SAND)]
    p = []
    for i, (t, fs, c) in enumerate(rows):
        y = i * 54; p.append(B(0, y + 26, t, 13)); w = (580 - 8 * (len(fs) - 1)) / len(fs)
        for k, (f, d) in enumerate(fs):
            ink = INK if c == SAND else "#fff"; p.append(R(100 + k * (w + 8), y, w, 44, c) + B(108 + k * (w + 8), y + 19, f, 12.5, ink) + T(108 + k * (w + 8), y + 34, d, 10.5, ink))
    return svg(54 * 6 - 6, *p)

PK = ["common", "sensors", "capture", "calibration", "depth", "mapping", "simworld", "dashboard"]
JOB = ["settings, positions", "talk to the rover, drive", "cameras, recording", "measure the lenses", "distance per pixel", "3D map, floor plan", "pretend room", "the live page"]
def uses():
    u = {k: set() for k in PK}
    for k in PK:
        for f in (V / k).glob("*.py"):
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                m = [n.module] if isinstance(n, ast.ImportFrom) and n.module else [a.name for a in n.names] if isinstance(n, ast.Import) else []
                u[k] |= {x.split(".")[0] for x in m if x.split(".")[0] in PK} - {k}
    return u
def pkgs():
    u = uses(); x0, cw, y0, rh = 290, 49, 46, 27; p = [B(0, 34, "This folder", 12.5), B(x0 - 12, 14, "takes code from", 12.5)]
    for j, k in enumerate(PK): p.append(T(x0 + j * cw + cw / 2 - 6, 34, k, 10, INK, "middle"))
    for i, k in enumerate(PK):
        y = y0 + i * rh; p += [L(0, y - 3, 680, y - 3, "#c9d2d0", .8), B(0, y + 15, k, 12.5), T(88, y + 15, JOB[i], 11, GREY)]
        for j, q in enumerate(PK):
            x = x0 + j * cw + cw / 2 - 6
            if q in u[k]: p.append(C(x, y + 11, 6.5, BLUE))
            elif q == k: p.append(L(x - 6, y + 11, x + 6, y + 11, "#c9d2d0", 2))
    p.append(L(0, y0 + 8 * rh - 3, 680, y0 + 8 * rh - 3, "#c9d2d0", .8))
    return svg(y0 + 8 * rh, *p)

def files():
    p = []; prog = [("sync_test.py", 0), ("calibrate.py", 1), ("record_run.py", 2), ("build_map.py", 3)]
    w, g = 140, 40
    for n, i in prog:
        x = i * (w + g); p.append(R(x, 0, w, 36, BLUE) + B(x + w / 2, 23, n, 13, "#fff", "middle") + A(x + w / 2, 38, x + w / 2, 66))
    d = [("camera_timing.yaml", "delay of each camera"), ("stereo_params.yml", "lens numbers"), ("run folder", "photos, poses.csv,\ntelemetry.csv"), ("results folder", "3D map, floor plan,\nreport")]
    for i, (a, b) in enumerate(d):
        x = i * (w + g); p.append(R(x, 70, w, 58, SAND) + B(x + w / 2, 90, a, 12.5, INK, "middle") + T(x + w / 2, 105, b, 10.8, INK, "middle"))
    p += [P("M70 130V146H430V130", INK, 1.6, head=True), T(80, 160, "used while recording", 10.8, GREY)]
    p += [P("M330 146", INK), P("M322 99H336", INK, 0), P("M502 99H510V18H536", INK, 1.6, head=True), P("M250 130V176H520V26H536", INK, 1.6, head=True), T(330, 190, "used while building the map", 10.8, GREY)]
    p += [A(610, 130, 610, 160), T(610, 175, "the page, view_map.py,\nnavigator.py", 11.5, INK, "middle")]
    return svg(196, *p)

def stages():
    s = [("Speed limit", "140 when it drives by itself"), ("Obstacle", "less or no power forwards"), ("Tilt", "slow, or not at all"), ("Stuck wheel", "1 s rest"), ("Steering", "angles; motors wait"), ("Gentle start", "ramp and kick"), ("Pins", "pulses to the driver")]
    p = []; w, g = 86, 13
    for i, (a, b) in enumerate(s):
        x = i * (w + g); c = OR if 1 <= i <= 3 else BLUE if i == 6 else TEAL
        ls = {0: "140 when it\ndrives by itself", 1: "less or no\npower forwards", 2: "slow, or\nnot at all", 3: "1 second\nof rest", 4: "angles first,\nmotors wait", 5: "ramp up,\nshort kick", 6: "pulses to\nthe driver"}[i]
        p.append(blk(x, 0, w, 66, a, ls, c).replace(f'x="{x + 10:.1f}"', f'x="{x + 7:.1f}"'))
        if i < 6: p.append(A(x + w + 1, 33, x + w + g - 1, 33))
    p.append(T(99, 84, "the three safety checks", 11.5, OR))
    return svg(90, *p)

def screen(img):
    pts = [(330, 42, "Status", "link, Wi-Fi, mode"), (1192, 36, "STOP", "always in the same place"), (560, 165, "Map", "flat.js, solid.js"), (1040, 78, "Cameras", "video.py"), (955, 312, "Depth", "near is warm, unknown is black"), (1380, 312, "Distance ahead", "ultrasonic sensor"), (150, 604, "Hold to drive", "letting go stops"), (455, 604, "Exact move", "cm and degrees"), (690, 604, "Autonomy", "off at every start"), (960, 604, "Record and map", "jobs.py, library.py"), (1238, 604, "Events", "what happened and when")]
    s = f'<image href="{img}" x="0" y="0" width="1440" height="810"/>'
    for i, (x, y, *_) in enumerate(pts): s += f'<circle cx="{x}" cy="{y}" r="17" fill="#fff" stroke="{BLUE}" stroke-width="5"/><text x="{x}" y="{y + 7.5}" font-size="21" font-weight="700" text-anchor="middle">{i + 1}</text>'
    return f'<svg viewBox="0 0 1440 810" xmlns="http://www.w3.org/2000/svg">{s}</svg><ol class="key">' + "".join(f"<li><b>{a}</b> {b}</li>" for *_, a, b in pts) + "</ol>"
