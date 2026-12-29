"""New drawings of the team book."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Code_Guide_29Dec2026/_build"))
from figs_new import *
IM = Path(__file__).resolve().parent / "img"
PC = [OR, TEAL, BLUE, SAND]

def team():
    d = [("Part 1", "Body and driving", "motors, servos, battery,\ncircuit board, the page"), ("Part 2", "Senses and safety", "distance, motion and\nwheel sensor, Wi-Fi"),
         ("Part 3", "Eyes", "two phones, chessboard,\nflashing LED"), ("Part 4", "Map", "laptop: depth, 3D map,\nfloor plan")]
    w, g = 146, 32; p = []
    for i, (a, b, c) in enumerate(d):
        x = i * (w + g); ink = INK if i == 3 else "#fff"
        p += [R(x, 0, w, 92, PC[i]), T(x + 10, 20, a, 12, ink), B(x + 10, 41, b, 15, ink), T(x + 10, 61, c, 10.8, ink)]
        if i < 3: p.append(A(x + w + 3, 46, x + w + g - 3, 46, INK, 2, i == 0))
    for i, t in enumerate(("commands down,\nposition up", "position of\nevery photo", "photo pairs")): p.append(T(w + g / 2 + i * (w + g), 108, t, 10.8, GREY, "middle"))
    return svg(126, *p)

def pins(rows, note=""):
    h = 34; H_ = len(rows) * h; p = [R(0, 0, 92, H_, INK), B(46, H_ / 2, "ESP32", 15, "#fff", "middle"), T(46, H_ / 2 + 16, "pin numbers", 10.5, "#fff", "middle")]
    for i, (pin, way, name, use, c) in enumerate(rows):
        y = i * h + h / 2; p += [R(92, y - 9, 34, 18, PALE), B(109, y + 4.5, pin, 12.5, INK, "middle")]
        p.append(A(130, y, 236, y, c, 2) if way == "out" else A(236, y, 130, y, c, 2) if way == "in" else A(130, y, 236, y, c, 2, True))
        p += [R(242, y - 12, 6, 24, c), B(256, y - 1, name, 12.5), T(256, y + 12, use, 10.8, GREY)]
    return svg(H_ + (18 if note else 2), *p, T(0, H_ + 15, note, 10.8, GREY) if note else "")
pins1 = lambda: pins([("16", "out", "Motor driver, M1", "left pair of motors, forwards", OR), ("4", "out", "Motor driver, M2", "left pair, backwards", OR), ("2", "out", "Motor driver, M3", "right pair, forwards", OR), ("15", "out", "Motor driver, M4", "right pair, backwards", OR),
    ("19", "out", "Servo 1", "front left wheel", TEAL), ("18", "out", "Servo 2", "rear left wheel", TEAL), ("5", "out", "Servo 3", "rear right wheel", TEAL), ("17", "out", "Servo 4", "front right wheel", TEAL)])
pins2 = lambda: pins([("12", "out", "Ultrasonic sensor, TRIG", "\"make a sound now\"", OR), ("13", "in", "Ultrasonic sensor, ECHO", "high until the echo is back", OR), ("35", "in", "Hall sensor", "one signal per wheel turn", TEAL), ("21", "both", "Motion sensor, SDA", "the data, both ways", BLUE), ("22", "out", "Motion sensor, SCL", "the clock tick for the data", BLUE),
    ("23", "out", "LED", "connection, and flashes for the camera test. Not on the circuit board", SAND), ("32, 33", "out", "Text display, RS and E", "says that a letter is ready", GREY), ("25-14", "out", "Text display, D4 to D7", "the letter itself, pins 25, 26, 27 and 14", GREY)])

def power():
    p = [blk(0, 40, 104, 56, "Battery", "2 cells, 7.4 V", OR, a="middle"), A(106, 68, 150, 68, OR, 3), blk(154, 40, 104, 56, "Circuit board", "shares it out", TEAL, a="middle")]
    p += [P("M206 38V14H330", OR, 3, head=True), blk(336, 0, 130, 36, "Motor driver", "", TEAL, a="middle"), A(468, 18, 520, 18, OR, 3), blk(526, 0, 154, 36, "4 motors", "", INK, a="middle")]
    p += [A(260, 68, 330, 68, OR, 3), R(336, 46, 130, 44, "#fff", OR, 3), B(401, 65, "5 V part", 13, OR, "middle"), T(401, 81, "the weak spot", 11, OR, "middle")]
    p += [A(468, 68, 520, 68, OR, 1.6), blk(526, 46, 154, 44, "ESP32", "Wi-Fi: sudden big need", INK, a="middle")]
    p += [P("M494 68V120H520", OR, 1.6, head=True), blk(526, 100, 154, 40, "Servos, sensors", "", INK, a="middle")]
    p += [blk(154, 118, 180, 40, "USB cable or power bank", "", BLUE, a="middle"), P("M336 138H508V80H522", BLUE, 2.6, head=True), T(154, 174, "Blue: the help for demonstrations. It feeds the ESP32 directly, past the weak spot.", 11.5, BLUE)]
    return svg(180, *p)

def heights():
    ph = lambda x, y, lx, ly, t: R(x, y, 168, 82, INK) + R(x + 6, y + 6, 156, 70, "#24383d") + C(lx, ly, 9, "#fff") + C(lx, ly, 5, BLUE) + B(x + 84, y + 100, t, 12.5, INK, "middle")
    p = [ph(0, 22, 24, 38, "Left phone"), ph(186, 22, 210, 88, "Right phone, other way up")]
    p += [L(24, 38, 392, 38, OR, 1.4, "5 4"), L(210, 88, 392, 88, OR, 1.4, "5 4"), A(382, 42, 382, 84, OR, 2, True), B(400, 60, "difference in height", 13, OR), T(400, 77, "allowed, measured by the calibration", 11.5), L(24, 14, 210, 14, BLUE, 1), A(26, 14, 208, 14, BLUE, 2, True), B(400, 18, "distance between the lenses", 13, BLUE), T(400, 34, "measure it with a ruler", 11.5)]
    return svg(128, *p)

def triangle():
    p = [B(0, 14, "Seen from above", 13), C(60, 190, 9, INK), C(160, 190, 9, INK), T(60, 216, "left camera", 11.5, INK, "middle"), T(160, 216, "right camera", 11.5, INK, "middle"), A(72, 190, 148, 190, BLUE, 1.6, True), T(110, 183, "15 cm", 11, BLUE, "middle")]
    p += [R(98, 100, 24, 18, OR), R(98, 30, 24, 18, TEAL), L(60, 182, 108, 120, OR, 1.8), L(160, 182, 112, 120, OR, 1.8), L(60, 182, 107, 50, TEAL, 1.4, "5 4"), L(160, 182, 113, 50, TEAL, 1.4, "5 4"), T(130, 113, "near box", 11.5, OR), T(130, 43, "far box", 11.5, TEAL)]
    for k, (y, t, o, g) in enumerate(((22, "What the left camera sees", 560, 500), (124, "What the right camera sees", 400, 460))):
        p += [T(270, y + 45, t.replace(" sees", "\nsees").replace("What the ", ""), 12), R(370, y, 270, 80, PALE), R(o, y + 26, 34, 40, OR), R(g, y + 20, 17, 20, TEAL)]
    p += [L(560, 88, 560, 214, OR, 1, "3 3"), L(400, 190, 400, 214, OR, 1, "3 3"), A(558, 212, 402, 212, OR, 2, True), T(480, 230, "the near box jumps a lot", 11.5, OR, "middle"), L(500, 62, 500, 112, TEAL, 1, "3 3"), L(460, 112, 460, 144, TEAL, 1, "3 3"), A(498, 112, 462, 112, TEAL, 2, True), T(510, 116, "the far box only a little", 11.5, TEAL)]
    return svg(236, *p)

def photo(name, vb, pts, width=100):
    x0, y0, w, h = vb; s = f'<image href="{(IM / name).as_uri()}" x="0" y="0" width="1434" height="{ {"photo_front.jpg": 1725, "photo_rover.jpg": 1725, "photo_board.jpg": 1927}[name] }"/>'
    for i, (x, y, *_) in enumerate(pts): s += f'<circle cx="{x}" cy="{y}" r="27" fill="#fff" stroke="{BLUE}" stroke-width="7"/><text x="{x}" y="{y + 12}" font-size="34" font-weight="700" text-anchor="middle">{i + 1}</text>'
    k = '<ol class="key">' + "".join(f"<li><b>{a}</b> {b}</li>" for *_, a, b in pts) + "</ol>" if pts else ""
    return f'<svg style="width:{width}%" viewBox="{x0} {y0} {w} {h}" xmlns="http://www.w3.org/2000/svg">{s}</svg>{k}'
PH = {"front": (lambda: photo("photo_rover.jpg", (0, 290, 1434, 1010), []), "The real rover on the floor. The phones are not on it yet."),
 "parts": (lambda: photo("photo_front.jpg", (150, 350, 1130, 1010), [(425, 640, "Battery", "two cells, label 2500"), (600, 800, "Motor driver", "black heat sink"), (1010, 720, "ESP32", "the rover's computer"), (1145, 825, "Power part", "with a metal tab"), (890, 830, "Plugs", "for servos and sensors"), (400, 1105, "Motor", "with gears"), (335, 925, "Servo", "turns the wheel unit"), (300, 1165, "Wheel", "65 mm")], 86), "The real rover from the front. Point at these parts when you speak."),
 "sense": (lambda: photo("photo_front.jpg", (150, 560, 1130, 520), [(715, 985, "Ultrasonic sensor", "looks forwards"), (690, 665, "Motion sensor", "probably this small board, read its label"), (1035, 705, "ESP32", "reads all sensors, has the Wi-Fi antenna")], 86), "The real rover from the front. The Hall sensor sits at the rear left wheel and cannot be seen here. The LED and the display are not in the photo."),
 "board": (lambda: photo("photo_board.jpg", (0, 780, 1434, 900), [(1050, 1100, "ESP32", "metal cover, the radio is under it"), (560, 1130, "USB socket", "cable or power bank goes here"), (570, 1250, "BOOT button", "only for loading a program"), (70, 1530, "Motor driver", "blue screw plugs"), (1235, 1480, "Plug with four wires", "one of the sensor plugs")], 70), "The real circuit board from above.")}
