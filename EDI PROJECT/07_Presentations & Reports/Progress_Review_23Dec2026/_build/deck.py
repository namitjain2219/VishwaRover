"""Vishwa Rover progress review, 23 Dec 2026. python deck.py -> ../*.pptx, ../*.pdf, ../speaker_notes.md"""
import json
import math
import re
from pathlib import Path

from PIL import Image

from deckkit import Line, Pic, Rect, Slide, Text, SW, pic_fit, render, write_pdf, write_pptx

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; A = ROOT / "Assets"
ANC = json.loads((A / "anchors.json").read_text())
INK, OR, GR, LG, BL = "16181D", "D9480F", "5F6672", "C9CDD3", "1864AB"
X = 0.7; WID = SW - 2 * X
slides = []


def T(x, y, w, h, t, size=16, color=INK, **k):
    return Text(x, y, w, h, t if isinstance(t, list) else [t], size=size, color=color, **k)


def S(title, notes, cap=None):
    s = Slide(bg="FFFFFF", notes=notes); slides.append(s)
    s.add(T(X, 0.5, WID, 0.65, title, 30, role="head", title=True, name="Title"))
    s.add(T(SW - X - 1, 6.98, 1, 0.25, str(len(slides)), 12, GR, align="r", name="Page number"))
    if cap: s.add(T(X, 6.98, 11, 0.25, cap, 12, GR, name="Source"))
    return s


def pic(name, x, y, w, h, alt, align="c"):
    p = pic_fit(A / name, x, y, w, h, align); p.alt = alt; return p


# 1 -------------------------------------------------------------------------------- title
s = Slide(bg="FFFFFF"); slides.append(s)
s.notes = ("Good morning. We are Group 4 and this is Vishwa Rover. On 11 December we had parts on a table. Today the rover is assembled. "
           "The software already works in our simulated room. What is left is to load the code and test it on the real rover.\n\n"
           "TO SWAP THE PICTURE: right-click it, choose Change Picture, and pick your rover photo. Then delete the '3D model' line under it.")
s.add(T(X, 0.75, 6, 0.4, "Vishwa Rover", 20, OR, role="head"),
      T(X, 1.35, 6.9, 2.5, "The rover is built. Now we test it.", 54, role="head", pitch=1.08, title=True),
      T(X, 3.95, 5.7, 1.0, "A small rover that maps a room in 3D and finds its own way back.", 20, GR),
      T(X, 5.35, 6.3, 1.5, ["Progress review, December 2026", "Group 04, Division CS-F, DESH, VIT Pune", "Guide: Prof. Saraswati Patil",
                            "Mahesh Navle, Navneet Garg, Tejal Narkhede,\nNamit Jain, Viraj Nandanwar"], 14, after=3))
s.add(pic("model_hero.png", 7.7, 0.45, 5.0, 6.35, "3D model of Vishwa Rover: two phones on a bar above two decks and four wheels", "r"),
      T(7.7, 6.98, 4.93, 0.25, "3D model of our design", 12, GR, align="r"))

# 2 -------------------------------------------------------------------------------- why
s = S("Rescuers need to see inside before they go in",
      "After a building falls, nobody knows what is inside. There is no GPS indoors and it is dangerous to send a person first. "
      "So we send a small rover. It looks around with two phone cameras and the people outside get a map on a laptop.")
s.add(pic("draw_scene.png", 0.35, 1.2, 12.6, 4.9, "Two rescuers with a laptop outside a collapsed building, the rover inside it"),
      T(X, 6.1, 4.2, 0.4, "People stay outside", 20, role="head"), T(6.2, 6.1, 5.5, 0.4, "The rover goes in and sends back a map", 20, OR, role="head"))

# 3 -------------------------------------------------------------------------------- what it does
s = S("It looks, makes a map, and comes home",
      "Three jobs. One, look: the rover stops and both phones take a picture. Two, map: the laptop turns the two pictures into distances and adds them to a 3D map. "
      "Three, come home: the laptop finds a free path back to the start. All three pictures here come from our simulation.",
      "All pictures are from our simulated room.")
cw = 3.5
for i, (f, h, b, alt) in enumerate([("sim_left.png", "Look", "It stops and both phones take a photo.", "Left camera view of a green box in the simulated room"),
                                    ("sim_map.png", "Map", "The laptop turns photos into a 3D map (point cloud).", "3D map of the simulated room"),
                                    ("sim_plan.png", "Come home", "It plans a clear path to the start (A* search).", "Floor plan with an orange path home")]):
    x = X + i * 4.21
    s.add(pic(f, x, 1.65, cw, 2.95, alt), T(x, 4.85, cw, 0.5, h, 26, OR, role="head"), T(x, 5.4, cw, 0.8, b, 18))
    if i < 2: s.add(Line(x + cw + 0.1, 3.12, x + 4.11, 3.12, INK, 2.5, arrow="end"))

# 4 -------------------------------------------------------------------------------- changes
s = S("What changed since 11 December",
      "Five things changed. The biggest: the rover is now assembled. The body and wiring were made by an outside contractor from our diagrams, and the software is ours. "
      "The slotted disc could not be fitted on our motor, so we moved to a magnet and a Hall sensor. "
      "We added a light that shows if the laptop is connected. We also drew full wiring diagrams, and all 53 software tests pass.")
rows = [("Rover body", "Parts on a table", "Assembled"), ("Counting distance", "Slotted disc, would not fit", "Magnet and Hall sensor"),
        ("Connection check", "Nothing on the rover", "A status light"), ("Wiring", "One overview diagram", "84 connections drawn"),
        ("Software tests", "51 passing", "53 passing")]
cx = (X, 4.2, 8.45)
s.add(T(cx[1], 1.6, 3.6, 0.4, "11 December", 18, GR, role="head"), T(cx[2], 1.6, 4.2, 0.4, "Now", 18, OR, role="head"))
for i, r in enumerate(rows):
    y = 2.1 + i * 0.92
    s.add(Line(X, y, SW - X, y, LG, 0.75), T(cx[0], y, 3.4, 0.92, r[0], 18, GR, valign="m"), T(cx[1], y, 3.5, 0.92, r[1], 20, valign="m"),
          T(cx[2], y, 4.2, 0.92, r[2], 22, role="head", valign="m"), Line(7.65, y + 0.46, 8.2, y + 0.46, OR, 2.25, arrow="end"))

# 5 -------------------------------------------------------------------------------- the rover
s = S("The rover and its parts",
      "The two phones on top are the eyes. The black board is the ESP32, the small computer that runs the wheels. Battery and motor boards sit between the decks. "
      "Each wheel is driven and also steers. The two orange labels are new: the wheel sensor and the status light.\n\n"
      "TO SWAP THE PICTURE: right-click it, choose Change Picture, pick your photo, then move the line ends to the right parts and delete the '3D model' caption.",
      "3D model of our design. Orange parts are new since 11 December. Real positions may differ slightly.")
an = ANC["model_hero"]; ph = 5.55; pw = ph * an["ratio"]; px, py = 4.55, 1.3
s.add(pic("model_hero.png", px, py, pw, ph, "Labelled 3D model of the rover"))
for key, side, ly, h, b, c in [("esp32", "l", 2.2, "ESP32 board", "Runs the wheels and sensors", INK), ("led", "l", 3.7, "Status light", "Shows if the laptop is connected", OR),
                               ("sonar", "l", 5.2, "Ultrasonic sensor", "Stops it before it hits something", INK),
                               ("phones", "r", 1.4, "Two Android phones", "The eyes of the rover", INK), ("deckl", "r", 4.0, "Between the decks", "Battery, motor drivers, power boards", INK),
                               ("hall", "r", 5.5, "Wheel sensor", "Counts how far each wheel rolls", OR)]:
    ax, ay = px + an[key][0] * pw, py + an[key][1] * ph
    lx, lw = (X, 2.3) if side == "l" else (9.55, 3.1)
    s.add(T(lx, ly, lw, 0.36, h, 20, c, role="head"), T(lx, ly + 0.38, lw, 0.6, b, 16))
    s.add(Line(lx + (2.35 if side == "l" else -0.12), ly + 0.2, ax, ay, c, 1.5))

# 6 -------------------------------------------------------------------------------- wiring
s = S("How everything is connected",
      "One battery feeds three voltages. Motors take battery power directly, the steering motors get 6 volts, and the ESP32 gets 5 volts. "
      "The ESP32 then talks to every part on the pins shown on the right. These pin numbers are the same ones used in our code.",
      "Pins are from our code. Wheel sensor signal must stay at 3.3 V or less. To be checked on the rover before power-on.")


def bx(x, y, w, h, t, sub="", fill=None, col=INK):
    s.add(Rect(x, y, w, h, fill=fill, line=None if fill else INK, lw=1.5))
    s.add(Text(x + 0.08, y, w - 0.16, h, [[(t, {"role": "head", "size": 17})]] + ([[(sub, {"size": 14})]] if sub else []), color=col, align="c", valign="m"))


bx(X, 3.35, 1.55, 1.1, "Battery", "7.4 V"); bx(2.7, 3.35, 1.45, 1.1, "Fuse", "3 A + switch")
s.add(Line(2.25, 3.9, 2.7, 3.9, OR, 2.5, arrow="end"), Line(4.15, 3.9, 4.45, 3.9, OR, 2.5), Line(4.45, 2.15, 4.45, 5.65, OR, 2.5))
for y, t, u in ((2.15, "7.4 V", "to motor drivers"), (3.9, "6 V", "to steering servos"), (5.65, "5 V", "to ESP32 and sensors")):
    s.add(Line(4.45, y, 4.8, y, OR, 2.5, arrow="end"), T(4.9, y - 0.34, 1.9, 0.36, t, 20, OR, role="head"), T(4.9, y + 0.04, 2.0, 0.6, u, 14))
s.add(Line(6.85, 5.65, 7.2, 5.65, OR, 2.5, arrow="end"))
bx(7.2, 1.7, 1.35, 4.75, "ESP32", "the rover's\ncontroller", fill=INK, col="FFFFFF")
dev = [("4 drive motors", "25, 26   27, 14   32, 33   4, 13", "7.4 V"), ("4 steering servos", "5   16   17   15", "6 V"), ("Wheel sensors", "34   35   39   23", "5 V"),
       ("Ultrasonic sensor", "18   19", "5 V"), ("Tilt and turn sensor", "21   22", "3.3 V"), ("Status light", "12", "pin")]
s.add(T(9.35, 1.32, 2.6, 0.3, "Part and ESP32 pins", 13, GR), T(11.75, 1.32, 0.88, 0.3, "Power", 13, GR, align="r"))
for i, (n, p, v) in enumerate(dev):
    y = 2.05 + i * 0.81
    s.add(Line(8.55, y, 9.2, y, INK, 1.75, arrow="start" if i in (2, 4) else "both" if i == 3 else "end"),
          T(9.35, y - 0.32, 2.6, 0.32, n, 18, role="head"), T(9.35, y + 0.01, 3.0, 0.3, p, 14, GR), T(11.75, y - 0.3, 0.88, 0.3, v, 16, OR, role="head", align="r"))

# 7 -------------------------------------------------------------------------------- magnets
s = S("A magnet tells us how far the wheel has rolled",
      "A magnet is fixed on the wheel. Each time it passes the sensor we get one count. One full turn is 20.4 centimetres. "
      "With one magnet we only know the distance in 20 centimetre jumps. With six magnets each jump is 3.4 centimetres, which is small enough for our map software. "
      "If asked: these are calculated from the 65 mm wheel, not measured yet.\n\nCHECK BEFORE PRESENTING: say how many magnets are really on your wheels.",
      "Calculated from the 65 mm wheel, not measured yet. The final number of magnets is still to be confirmed.")
C = (2.75, 3.75); R = 1.85


def disc(r, fill, c=C, line=None): s.add(Rect(c[0] - r, c[1] - r, 2 * r, 2 * r, fill=fill, line=line, oval=True))


disc(R, INK); disc(1.42, "E9EBEE"); disc(0.28, INK)
for k in range(6):
    a = math.radians(k * 60); disc(0.15, OR, (C[0] + 1.12 * math.cos(a), C[1] - 1.12 * math.sin(a)))
s.add(Rect(4.12, 3.55, 0.75, 0.4, fill=BL), T(4.98, 3.42, 1.5, 0.35, "Hall sensor", 16, BL, role="head"), T(4.98, 3.74, 1.5, 0.3, "fixed to the frame", 13, GR),
      Line(2.0, 1.75, 2.62, 2.45, OR, 1.5), T(X, 1.42, 1.6, 0.35, "Magnet", 16, OR, role="head"))
s.els[-2] = Line(1.62, 1.72, C[0] - 0.56, C[1] - 0.97, OR, 1.5)
s.add(Line(X, 5.6, 6.1, 5.6, INK, 2), Line(1.4, 5.95, 5.4, 5.95, INK, 1.75, arrow="both"), T(1.4, 6.05, 4.0, 0.4, "one full turn = 20.4 cm", 18, role="head", align="c"))
bx0, sc = 8.35, 3.55 / 20.4
s.add(T(7.0, 1.45, 5.6, 0.4, "Distance per count", 18, role="head"))
for i, (n, v) in enumerate(((1, 20.4), (2, 10.2), (4, 5.1), (6, 3.4), (8, 2.6))):
    y = 2.2 + i * 0.72; c = OR if n == 6 else LG
    s.add(T(6.65, y, 1.55, 0.45, f"{n} magnet" + ("s" if n > 1 else ""), 16, align="r", valign="m"), Rect(bx0, y, v * sc, 0.45, fill=c),
          T(bx0 + max(v, 4.05) * sc + 0.12, y, 1.0, 0.45, f"{v} cm", 16, OR if n == 6 else INK, role="head", valign="m"))
s.add(Line(bx0 + 4 * sc, 2.05, bx0 + 4 * sc, 5.75, INK, 1.25, dash=True), T(bx0 + 4 * sc - 0.05, 5.85, 3.6, 0.9, "Our map software needs 4 cm or less, so 6 magnets is the minimum.", 16))

# 8 -------------------------------------------------------------------------------- LED
s = S("One light shows if the rover is connected",
      "This is the new status light. If it stays on, the laptop is talking to the rover. If it blinks, the rover has not heard from the laptop for one and a half seconds. "
      "The laptop sends a small hello about four times every second. The code is written and compiles. We have not seen it run on the rover yet.",
      "The code compiles. Not yet run on the assembled rover.")
for on, y, h, b in ((True, 1.45, "Steady: connected", "The laptop says hello about 4 times a second."), (False, 4.2, "Blinking: not connected", "No hello for 1.5 seconds.")):
    s.add(pic("draw_led_on.png", X, y, 2.1, 2.4, "Orange LED glowing"))
    if not on: s.add(pic("draw_led_off.png", X + 1.7, y, 2.1, 2.4, "The same LED switched off"))
    s.add(T(5.0, y + 0.25, 7.6, 0.5, h, 28, OR if on else INK, role="head"), T(5.0, y + 0.8, 7.6, 0.4, b, 18))
    hi, lo = y + 1.5, y + 2.1
    s.add(T(5.0, hi - 0.16, 0.5, 0.3, "on", 14, GR), T(5.0, lo - 0.16, 0.5, 0.3, "off", 14, GR))
    if on: s.add(Line(5.6, hi, 12.6, hi, OR, 4))
    else:
        w = 0.7
        for k in range(10):
            yy = hi if k % 2 == 0 else lo; s.add(Line(5.6 + k * w, yy, 5.6 + (k + 1) * w, yy, INK, 3))
            if k < 9: s.add(Line(5.6 + (k + 1) * w, hi, 5.6 + (k + 1) * w, lo, INK, 3))
        s.add(T(5.6, lo + 0.12, 5, 0.3, "changes every 0.3 seconds", 14, GR))

# 9 -------------------------------------------------------------------------------- stereo
s = S("Two phones see depth the way two eyes do",
      "Look at the two photos. The orange spot moves a lot between them, so it is near. The blue spot moves less, so it is farther away. "
      "The computer measures this shift for every spot and works out the distance. This is called stereo vision. "
      "In our simulation the middle error was 0.62 percent. We have not measured it with the real phones yet.",
      "Simulated camera pair, lenses 12 cm apart. Distance = focal length x lens gap / shift. White areas = no reliable answer.")
iw, k = 4.15, 4.15 / 640; ih = 360 * k; y1, y2 = 1.62, 4.42
s.add(pic("sim_left.png", X, y1, iw, ih, "Left photo"), pic("sim_right.png", X, y2, iw, ih, "Right photo"))
s.add(T(X, y1 - 0.3, 3, 0.28, "Left phone", 14, GR), T(X, y2 - 0.29, 1.2, 0.28, "Right phone", 14, GR))
for (u, v, sh), c in (((330, 300, 60), OR), ((222, 120, 36), BL)):
    xl, xr = X + u * k, X + (u - sh) * k; r = 0.11
    s.add(Line(xl, y1 + v * k + r, xl, y2 + v * k, c, 1.5, dash=True), Line(xl, y2 + v * k, xr + r, y2 + v * k, c, 2.5, arrow="end"))
    for cx_, cy_ in ((xl, y1 + v * k), (xr, y2 + v * k)): s.add(Rect(cx_ - r, cy_ - r, 2 * r, 2 * r, fill=c, line="FFFFFF", lw=1.5, oval=True))
s.add(T(5.35, 2.0, 2.2, 0.4, "Big shift", 22, OR, role="head"), T(5.35, 2.4, 2.1, 0.7, "60 pixels, so it is near: 1.0 m", 16),
      T(5.35, 3.45, 2.2, 0.4, "Small shift", 22, BL, role="head"), T(5.35, 3.85, 2.1, 0.7, "36 pixels, so it is far: 1.7 m", 16),
      Line(5.35, 5.2, 7.2, 5.2, INK, 2.5, arrow="end"))
s.add(pic("sim_depth.png", 7.5, 1.65, 5.13, 3.98, "Depth picture: red is near, green and blue are far"), T(7.5, 5.75, 5.1, 0.7, "Depth picture: red is near, blue is far", 18, role="head"))

# 10 ------------------------------------------------------------------------------- map
s = S("The 3D map our software makes",
      "This is real output from our software, but the room is simulated. The rover stopped 27 times. At each stop the software added new points. "
      "You can see the walls, the floor and three boxes: blue, orange and green. The holes are places the cameras never saw clearly.",
      "Real output of our code on a simulated room, run on 23 December. Ceiling removed. Not a real room yet.")
s.add(pic("sim_map.png", 4.0, 1.2, 8.63, 5.7, "Coloured 3D point map of the simulated room with walls and three boxes", "r"))
for i, (n, t) in enumerate((("27", "stops"), ("69,046", "points in the map"), ("13.6 m²", "of floor covered"))):
    s.add(T(X, 1.8 + i * 1.5, 3.6, 0.7, n, 40, OR, role="head"), T(X, 2.5 + i * 1.5, 3.4, 0.4, t, 18))

# 11 ------------------------------------------------------------------------------- error
s = S("Cameras keep the rover from getting lost",
      "The black line is the true path: two metres forward and back. Using only the wheels, the rover thinks it ended 30 centimetres away from the start. "
      "When the cameras correct it, the average error falls from 13.8 to about 5 centimetres. We ran it three times and got 4.8, 5.5 and 5.7. "
      "This is in simulation. We will repeat the same test on the real floor.",
      "Simulated drive, 2.1 m out and back. The sideways scale is stretched. Chart shows the 4.8 cm run; other runs gave 5.5 and 5.7 cm.")
s.add(pic("sim_path.png", X - 0.1, 1.45, 8.6, 5.2, "Chart of true path, wheels-only path and our corrected path"))
s.add(T(9.6, 1.55, 3.1, 0.35, "Average error", 16, GR), T(9.6, 1.95, 3.1, 0.9, "13.8 cm", 44, GR, role="head"), T(9.6, 2.75, 3.1, 0.4, "wheels only", 18),
      Line(10.1, 3.35, 10.1, 4.0, INK, 2.5, arrow="end"), T(9.6, 4.15, 3.1, 0.9, "about 5 cm", 44, OR, role="head"), T(9.6, 4.95, 3.03, 0.8, "wheels, cameras and map together", 18))

# 12 ------------------------------------------------------------------------------- status
s = S("What is done and what is not",
      "This is our honest status. A filled dot means yes, an empty dot means not yet. Almost everything is made. The mapping work also runs in simulation. "
      "But the last column is mostly empty, and that is exactly our work for the coming week. "
      "Before we load the code we must change one setting, so that it counts magnets and not disc slots.\n\nUPDATE THIS SLIDE if you test anything before the review.",
      "Filled dot = yes, empty dot = not yet. ESP32 and phones were checked before assembly. All 53 software tests passed on 23 December.")
cols = (6.3, 8.6, 10.9)
for c, t in zip(cols, ("Made", "Works in simulation", "Checked on real parts")): s.add(T(c - 1.1, 1.3, 2.2, 0.3, t, 15, GR, role="head", align="c"))
st = [("Rover body and wiring", 1, None, 0), ("Driving, steering, obstacle stop", 1, None, 0), ("ESP32 starts and sends data", 1, None, 1), ("Phone video reaches the laptop", 1, None, 1),
      ("Camera calibration", 1, 1, 0), ("Depth from two photos", 1, 1, 0), ("3D map and position", 1, 1, 0), ("Planning the route home", 1, 1, 0), ("Magnet count set in the code", 0, None, 0), ("Live dashboard", 0, None, 0)]
for i, (n, *v) in enumerate(st):
    y = 1.68 + i * 0.515
    s.add(Line(X, y, SW - X, y, LG, 0.75), T(X, y, 5, 0.515, n, 18, valign="m"))
    for c, q in zip(cols, v):
        if q is None: s.add(T(c - 0.8, y, 1.6, 0.515, "not simulated" if v[0] else "–", 13, GR, align="c", valign="m"))
        else: s.add(Rect(c - 0.115, y + 0.143, 0.23, 0.23, fill=OR if q else "FFFFFF", line=OR if q else GR, lw=1.75, oval=True))

# 13 ------------------------------------------------------------------------------- tests
s = S("How we will test: one step at a time",
      "We go from safe to risky. First load the code. Then run the wheels in the air, so the rover cannot drive off the table. Then the sensors, then the cameras, and only then a full run on the floor. "
      "We move to the next step only when the current one passes. If it fails we fix it and repeat.",
      "Pass marks are our project targets. No step has been done on the assembled rover yet.")
steps = [("Load the code", "Set the magnet count first", "Light stays on, data reaches the laptop"), ("Wheels in the air", "Rover on a stand", "All 4 wheels spin and steer the right way"),
         ("Sensors", "Turn a wheel by hand, hold a box in front", "Right count per turn, stops 20 cm away"), ("Cameras", "Calibrate, then measure with a tape", "Depth error 2% or less up to 3 m"),
         ("Full run", "Map a 3 x 3 m area and return", "Back within 30 cm of the start, 5 times out of 5")]
w = 2.2; gap = (WID - 5 * w) / 4
s.add(T(X, 4.38, 3, 0.35, "Passes when", 15, GR, role="head"))
for i, (h, b, p) in enumerate(steps):
    x = X + i * (w + gap); c = OR if i == 0 else INK
    s.add(T(x, 1.5, w, 0.9, str(i + 1), 54, c, role="head"), T(x, 2.55, w + 0.2, 0.4, h, 20, c, role="head"), T(x, 3.0, w, 1.1, b, 16),
          T(x, 4.75, w, 1.2, p, 17, role="head"))
    if i < 4: s.add(Line(x + 0.75, 1.98, x + w + gap - 0.15, 1.98, INK, 2, arrow="end"))
s.add(T(X, 6.15, 11, 0.45, "If a step fails, we fix it and repeat it before moving on.", 20, OR, role="head"))

# 14 ------------------------------------------------------------------------------- road
s = S("Seven days to the demo",
      "This is our plan for the last week. The rover is ready, so each day has one clear goal. The demo is planned for 30 December. "
      "The risk is that we have little spare time. If autonomous return is not reliable by the 29th, we will show manual driving with live mapping, and play the simulation for the rest. Thank you.\n\n"
      "CHECK BEFORE PRESENTING: confirm these dates with your team and your guide.",
      "Proposed plan. Dates to be confirmed by the team.")
days = [("24 Dec", "Load code, wheels in the air"), ("25 Dec", "Check every sensor"), ("26 Dec", "Calibrate the phones, test depth"), ("27 Dec", "Map a real room by driving it"),
        ("28 Dec", "Return home on its own"), ("29 Dec", "Repeat runs, record backup video"), ("30 Dec", "Final demo")]
x0, x1 = X + 0.12, 11.3; dx = (x1 - x0) / 6; y = 3.2
s.add(Line(x0, y, x1, y, INK, 3))
for i, (d, t) in enumerate(days):
    x = x0 + i * dx; last = i == 6; r = 0.24 if last else 0.12
    s.add(Rect(x - r, y - r, 2 * r, 2 * r, fill=OR if last else INK, oval=True), T(x - 0.12, 2.3, 1.7, 0.4, d, 24 if last else 20, OR if last else INK, role="head"), T(x - 0.12, 3.6, 1.5, 1.4, t, 16, OR if last else INK))
s.add(T(X, 5.35, 3.4, 0.4, "Our backup plan", 20, role="head"), T(X, 5.8, 10.8, 0.8, "If the trip home is not reliable by 29 December, we drive by hand, map live, and show the return in simulation.", 18))

# ------------------------------------------------------------------------------------ out
if __name__ == "__main__":
    R_ = HERE / "_render"; R_.mkdir(exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor
    out = []
    for i, sl in enumerate(slides, 1):
        p = R_ / f"s{i:02d}.png"; render(sl, p, 2400); out.append(p)
    write_pptx(slides, ROOT / "Vishwa_Rover_Progress_Review_Dec2026.pptx", "Vishwa Rover progress review", "Group 04")
    write_pdf(out, ROOT / "Vishwa_Rover_Progress_Review_Dec2026.pdf")
    md = ["# Speaker notes"]
    for i, sl in enumerate(slides, 1):
        t = next(e.paras[0] for e in sl.els if isinstance(e, Text) and e.title); md += [f"\n## {i}. {t}\n", sl.notes]
    (ROOT / "speaker_notes.md").write_text("\n".join(md), encoding="utf-8")
    for a in range(0, 14, 4):
        W = Image.new("RGB", (2420, 1370), "#888888")
        for j, p in enumerate(out[a:a + 4]): W.paste(Image.open(p).resize((1200, 675), Image.LANCZOS), ((j % 2) * 1220, (j // 2) * 695))
        W.save(R_ / f"sheet{a // 4 + 1}.png")
