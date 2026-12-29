import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from kit import *
from notes import N
prs = new_deck(); IMG = "img"; T = MSO_SHAPE; HEAD = "+mj-lt"
SWAP = "\n\nTO CHANGE THE PHOTO: right-click the picture and choose Change Picture."
STOPNOTE = """SAY: This is a photo from our own video, not a simulation. We drove the rover towards a box from the laptop. It slowed down and stopped by itself. The dashboard on the laptop shows 19 cm, and its event list says: obstacle at 20 cm, rover stopped.

IF THERE IS TIME: play our film here. The whole stop is in one shot, without a cut.

LIKELY QUESTION: Is 19 cm measured with a tape?
ANSWER: No. It is the reading of the rover's own front sensor. The sensor sits a little behind the front edge, so the real gap is a few centimetres smaller."""
def go(i, ground="Facts", photo=False, num=True, title=None):
    t, n, sw = N[i - 1]
    return slide(prs, title or t, n + (SWAP if sw else ""), ground, photo, num)

# ---- 1 title
s = go(1, "Rover", True, False)
place(s.shapes.title, .7, .75, 6, 2.6)
r = s.shapes.title.text_frame.paragraphs[0]; r.line_spacing = .85
for q in r.runs: q.font.size = Pt(96)
text(s, .7, 3.55, 5.6, 1, "A small rover that will map a place where GPS does not work", 24)
text(s, .7, 4.75, 5.6, .8, ["**EDI Project 1, progress review**", "Date: ____________________"], 18, after=4)
text(s, .7, 5.75, 5.9, 1.4, ["Mahesh Navle, Navneet Garg, Tejal Narkhede,", "Namit Jain, Viraj Nandanwar",
     "Guide: Prof. Saraswati Patil", "Group 04, Division CS-F, DESH, VIT Pune"], 14, after=3)
realphoto(s, 7.1, 0, 6.233, 7.5, f"{IMG}/photo_rover.jpg", "The real Vishwa Rover on the floor, seen from the front corner", "Photo 1")

# ---- 2 goal
s = go(2, "Simulation")
pic(s, f"{IMG}/map_clear.png", 6.1, 1.4, h=5.75, alt="3D map of a simulated room with walls, a floor and three coloured boxes")
text(s, .7, 1.65, 4.7, 4.8, ["A collapsed building or a cave can be dangerous, and GPS does not work inside.",
     "A small rover can go in first. Two phone cameras on it take photos. A laptop turns them into a 3D map."], 20, after=14)
text(s, .7, 4.75, 4.9, 1.3, "Today the rover drives. The 3D map still works only in simulation.", 26, YELLOW, font=HEAD)
text(s, .7, 6.75, 7, .3, "**Simulation.** Our software mapped a computer-made room. Ceiling removed.", 12, GREY)

# ---- 3 change
s = go(3)
table(s, .7, 1.45, [2.7, 3.3, 5.93], [
    ["", "23 December", "29 December"],
    ["Program", "Written, not loaded", "Loaded and running on the rover"],
    ["Driving", "Not tested", "Forward, backward and a left turn, on the floor"],
    ["Steering", "Not tested", "All four wheels steer and point straight"],
    ["Obstacle stop", "Not tested", "Stopped before a box in 3 of 3 floor runs"],
    ["Dashboard", "Not built", "Drives the real rover over Wi-Fi"],
    ["Battery only", "Not tested", "Full battery: over 10 minutes, no restart"],
    ["3D map", "Only in simulation", "Still only in simulation"]], 18, .63, bigsize=22, fill={2: YELLOW}, tint={1: GREY})

# ---- 4 how it works
s = go(4)
node(s, .7, 1.5, 2.9, .95, "Phone cameras", "one tested, one to add", TEAL)
node(s, 5.2, 1.5, 2.9, .95, "Laptop", "dashboard and mapping", TEAL)
node(s, 5.2, 3.2, 2.9, 1.6, "ESP32", "small computer on the rover", YELLOW, DARK, size=34, subsize=15)
for i, (a, b) in enumerate([("Distance sensor", "sees what is in front"), ("Motion sensor", "feels tilting and turning"), ("Wheel sensor", "counts wheel turns")]):
    yy = 2.8 + i * .85; node(s, .7, yy, 2.9, .72, a, b, WHITE, DARK, DARK, size=17, subsize=13)
    line(s, 3.6, yy + .36, 4.4, yy + .36, lw=2.25)
line(s, 4.4, 3.16, 4.4, 4.86, lw=2.25); line(s, 4.4, 4.0, 5.2, 4.0, end=True, lw=2.25)
node(s, 9.6, 2.8, 2.6, .95, "4 drive motors", "roll the wheels"); node(s, 9.6, 4.25, 2.6, .95, "4 servo motors", "steer the wheels")
line(s, 8.1, 4.0, 8.85, 4.0, lw=2.25); line(s, 8.85, 3.27, 8.85, 4.72, lw=2.25)
line(s, 8.85, 3.27, 9.6, 3.27, end=True, lw=2.25); line(s, 8.85, 4.72, 9.6, 4.72, end=True, lw=2.25)
line(s, 6.65, 2.45, 6.65, 3.2, TEAL, 3, end=True, start=True); text(s, 6.85, 2.65, 2.4, .35, "Wi-Fi, both ways", 14, TEAL, True)
line(s, 3.6, 1.97, 5.2, 1.97, TEAL, 3, end=True, dash=True); text(s, 3.75, 1.55, 1.4, .3, "Wi-Fi video", 14, TEAL, True)
node(s, .7, 5.7, 2.9, .95, "Battery", "two cells, about 7.4 V", RED); node(s, 5.2, 5.7, 2.9, .95, "Circuit board (PCB)", "shares out the power", RED)
line(s, 3.6, 6.17, 5.2, 6.17, RED, 3.5, end=True)
line(s, 6.65, 5.7, 6.65, 4.8, RED, 3.5, end=True); text(s, 6.85, 5.1, 1.6, .35, "5 V", 14, RED, True)
line(s, 8.1, 6.17, 12.65, 6.17, RED, 3.5); line(s, 12.63, 6.17, 12.63, 3.25, RED, 3.5)
line(s, 12.65, 3.27, 12.2, 3.27, RED, 3.5, end=True); line(s, 12.65, 4.72, 12.2, 4.72, RED, 3.5, end=True)
text(s, 8.4, 5.76, 3.5, .35, "motor and servo power", 14, RED, True)

# ---- 5 parts
s = go(5, "Facts", True, title="One small computer, three sensors, eight motors")
place(s.shapes.title, .7, .45, 6.7, 1.3)
realphoto(s, 7.75, 0, 5.583, 7.5, f"{IMG}/photo_board.jpg", "The real circuit board from above, with the ESP32 in the middle", "Photo 2")
table(s, .7, 1.95, [2.35, 4.35], [
    ["Part", "What it does"],
    ["ESP32", "Reads sensors, runs motors, uses Wi-Fi"],
    ["HC-SR04", "Measures the distance in front with sound"],
    ["MPU6515", "Feels tilting and turning"],
    ["Hall sensor", "Counts turns with a magnet on one wheel"],
    ["4 BO motors", "Roll the wheels, 100 RPM type"],
    ["4 MG995 servos", "Turn each wheel to its steering angle"],
    ["PCB", "Joins the parts and shares out the power"]], 16, .62, bigsize=20, pad=.02)
for sh in s.placeholders:
    if sh.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER: sh._element.getparent().remove(sh._element)

# ---- 6 steering
s = go(6, "Rover")
def rover(cx, cy, ang, h, ww, wl, body, wheel):
    rect(s, cx - h * .6, cy - h * .82, h * 1.2, h * 1.64, fill=body, name="body")
    for i, (dx, dy) in enumerate([(-h, -h), (h, -h), (-h, h), (h, h)]):
        rect(s, cx + dx - ww / 2, cy + dy - wl / 2, ww, wl, fill=wheel, rot=ang[i], name="wheel " + ["FL", "FR", "RL", "RR"][i])
    text(s, cx - .7, cy - h * .82 + .07, 1.4, .3, "front", 14, SLATE, align="c")
X = [2.35, 6.67, 10.98]; Y = 3.05
for x, a in zip(X, ([0] * 4, [45, -45, -45, 45], [90] * 4)): rover(x, Y, a, 1.18, .32, .78, WHITE, DARK)
line(s, X[0], Y + .72, X[0], Y - .5, RED, 6, end=True)
arc(s, X[1] - .5, Y - .33, 1.0, 1.0, 60, 330, RED, 6, end=False, start=True)
line(s, X[2] + .58, Y + .15, X[2] - .58, Y + .15, RED, 6, end=True)
for x, a, b, c in [(X[0], "Drive straight", "All wheels point forward.", "**Tested** on the floor, forward and backward."),
                   (X[1], "Turn on the spot", "Each wheel turns 45°, so the wheels follow a circle.", "**Tested once** on the floor, to the left. Right turn not measured."),
                   (X[2], "Slide sideways", "Each wheel turns 90°, and the rover moves like a crab.", "**Built.** No floor test written down yet.")]:
    text(s, x - 1.65, 4.8, 3.5, .5, a, 28, font=HEAD); text(s, x - 1.65, 5.35, 3.3, .75, b, 16); text(s, x - 1.65, 6.12, 3.3, .75, c, 16)

# ---- 7 alignment
s = go(7)
def big(cx, ang, labels, wheel):
    cy, h = 3.75, 1.4
    rect(s, cx - .95, cy - 1.2, 1.9, 2.4, fill=YELLOW, name="body"); text(s, cx - .7, cy - 1.1, 1.4, .3, "front", 14, DARK, align="c")
    for i, (dx, dy) in enumerate([(-h, -h), (h, -h), (-h, h), (h, h)]):
        if labels: line(s, cx + dx, cy + dy - .72, cx + dx, cy + dy + .72, SLATE, 1.25, dash=True)
        rect(s, cx + dx - .19, cy + dy - .48, .38, .96, fill=wheel, rot=ang[i], name="wheel")
        if labels: text(s, cx + dx + (.42 if dx > 0 else -1.42), cy + dy - .28, 1.0, .5, labels[i], 32, RED, align="l" if dx > 0 else "r", font=HEAD)
big(3.2, [5, 8, -15, 8], ["5°", "8°", "15°", "8°"], RED); big(7.75, [0] * 4, None, DARK)
text(s, .7, 6.0, 5, .45, "Before: how far each wheel was off", 20, align="c", font=HEAD); text(s, 6.0, 6.0, 3.5, .45, "After the correction", 20, align="c", font=HEAD)
text(s, 10.05, 1.9, 2.6, 4.6, ["We told every wheel to point straight. None of them did.", "We corrected each wheel by eye and saved the four numbers in the program.", "**All four now look straight.**"], 18, after=12)
text(s, .7, 6.75, 8, .3, "Drawing, seen from above. The angles are the corrections saved in the program.", 12, GREY)

# ---- 8 obstacle stop: the slide is the floor, 1 cm = 0.11 inch
s = go(8, num=False)
bx, top, fy = 11.5, 2.3, 4.85; z = lambda cm: bx - cm * .11
rect(s, 0, top, z(45), 7.5 - top, fill=GREEN, name="free zone"); rect(s, z(45), top, z(20) - z(45), 7.5 - top, fill=YELLOW, name="slow zone")
rect(s, z(20), top, bx - z(20), 7.5 - top, fill=RED, name="stop zone"); rect(s, bx, top, 13.333 - bx, 7.5 - top, fill=DARK, name="box")
text(s, bx, 3.35, 13.333 - bx, .6, "Box", 28, WHITE, align="c", font=HEAD)
fx = z(72)
rect(s, fx - 2.6, fy - 1.3, 2.6, .75, fill=WHITE, name="rover body"); text(s, fx - 2.6, fy - 1.17, 2.6, .45, "Rover", 22, DARK, align="c", font=HEAD)
for wx in (fx - 2.35, fx - .95): shape(s, T.OVAL, wx, fy - .7, .7, .7, fill=DARK, name="wheel")
rect(s, fx, fy - 1.15, .17, .38, fill=DARK, name="distance sensor"); text(s, fx - 1.0, fy - 1.72, 2.2, .3, "distance sensor", 14, WHITE, True, align="c")
line(s, 0, fy, bx, fy, DARK, 2.5, name="floor")
line(s, fx + .35, fy - 1.1, bx - .12, fy - 1.1, DARK, 3, end=True, dash=True); line(s, bx - .12, fy - .78, fx + .35, fy - .78, DARK, 3, end=True, dash=True)
text(s, z(45) + .1, fy - 1.5, 2.6, .3, "sound goes out", 14, DARK, True, align="c"); text(s, z(45) + .1, fy - .68, 2.6, .3, "echo comes back", 14, DARK, True, align="c")
for x, w, a, b, c in [(.7, 5, "More than 45 cm", "Normal speed", WHITE), (z(45) + .2, 2.4, "45 to 20 cm", "Slows down", DARK), (z(20) + .15, 1.95, "Under 20 cm", "Forward is blocked. It can go back or turn.", WHITE)]:
    text(s, x, 5.2, w, .5, a, 26, c, font=HEAD); text(s, x, 5.75, w, 1.3, b, 18, c)
text(s, .7, 1.22, 11.9, .9, ["The front sensor sends a sound and waits for the echo. A longer wait means more distance.",
     "**Floor test: 3 of 3 runs stopped at 19 to 20 cm**, read by the rover's own sensor."], 18, after=2)

# ---- 8b real stop
s = slide(prs, "On the real rover: it stopped with 19 cm left", STOPNOTE, "Facts", False, False)
pic(s, f"{IMG}/photo_stop.jpg", 0, 0, w=13.333, alt="The real rover standing still in front of a box, with the laptop dashboard next to it showing 19 cm"); p = s.shapes[-1]._element; p.getparent().insert(2, p)
text(s, .7, 1.22, 11, .4, "The laptop shows the distance the rover measured itself: 19 cm.", 20)

# ---- 9 dashboard
s = go(9, "Simulation")
pic(s, f"{IMG}/dash_live.png", .7, 1.35, w=9.45, alt="Dashboard in simulator mode: map, two camera pictures, depth, distance ahead, drive buttons and STOP", border=True)
for i, (a, b) in enumerate([("Map", "where the rover thinks it is"), ("Cameras", "what it sees"), ("Distance ahead", "how far to the next object"), ("Hold to drive", "let go and it stops"), ("STOP", "always at the top right")]):
    text(s, 10.5, 1.28 + i * 1.08, 2.3, .4, a, 22, YELLOW, font=HEAD); text(s, 10.5, 1.68 + i * 1.08, 2.35, .6, b, 16)
text(s, .7, 6.8, 9.4, .3, "**Simulation.** With the real rover we have tested driving, STOP, live readings and one camera.", 12, GREY)

# ---- 10 tests
s = go(10)
table(s, .7, 1.35, [3.35, 4.2, 4.38], [
    ["Test", "How we did it", "Result"],
    ["Drive forward 1 m", "Floor, measured with a tape, 1 run", "About 100 cm, turned by 0.6°"],
    ["Turn left", "Floor, motion sensor, 1 run", "87°, a quarter turn by eye"],
    ["Stop before a box", "Floor, rover's own sensor", "3 of 3 runs, at 19 to 20 cm"],
    ["Stop for a hand", "Wheels in the air", "9 of 9 times"],
    ["Wi-Fi link", "Messages counted on the laptop", "About 10 a second, gaps to 0.34 s"],
    ["Laptop goes silent", "Wheels in the air, normal driving", "Motors stopped after 0.5 s"],
    ["Battery only, no cable", "Full battery, from the dashboard", "Over 10 minutes, no restart"],
    ["Explore, drive home", "Started from the dashboard", "!Both started, not measured"]], 16, .58, big=(0, 2), tint={1: GREY, 2: TEAL})
text(s, .7, 6.62, 10.7, .3, "The last two tests were on 29 December, on battery only. The others were on 27 December, most with a USB cable as power.", 12, GREY)

# ---- 11 restarts
s = go(11, "Problem")
cx, cy, R = 3.95, 4.0, 1.42
for a in (0, 90, 180, 270): arc(s, cx - R, cy - R, 2 * R, 2 * R, a - 80, a - 12, WHITE, 6)
text(s, cx - 1.2, cy - .98, 2.4, 1.2, "14", 88, YELLOW, align="c", font=HEAD); text(s, cx - 1, cy + .3, 2, .6, "starts in a row ended like this", 14, align="c")
for x, y, w, al, a, b in [(cx - 1.7, 1.55, 3.4, "c", "Wi-Fi switches on", "and needs more current"), (5.6, 3.6, 1.9, "l", "5 V drops", "the supply is too weak"),
                          (cx - 1.7, 5.62, 3.4, "c", "ESP32 sees low voltage", "and switches itself off"), (.5, 3.6, 1.8, "r", "ESP32 starts", "again, from the beginning")]:
    text(s, x, y, w, .45, a, 22, align=al, font=HEAD); text(s, x, y + .42, w, .6, b, 15, align=al)
for i, (a, b) in enumerate([("How we found it", "We added a diary to the program. It saves the reason for each restart."),
                            ("What we changed", "Lower Wi-Fi power. On a full battery it then ran for more than 10 minutes."),
                            ("Still open", "On a part-used battery it still restarts, and some parts get too warm. We plan to fit 5 V buck converters.")]):
    text(s, 8.35, 1.5 + i * 1.75, 4.3, .45, a, 24, YELLOW, font=HEAD); text(s, 8.35, 1.97 + i * 1.75, 4.3, 1.1, b, 18)

# ---- 12 other problems
s = go(12)
table(s, .7, 1.4, [4.05, 3.95, 3.93], [
    ["What went wrong", "Why", "What we did, and the check"],
    ["Rover drove backwards", "Motor direction was reversed", "Changed the setting. Drives forward"],
    ["Tilt directions were swapped", "Sensor sits turned on the board", "Swapped them back, then checked"],
    ["No Wi-Fi link on Windows", "Program listened too early", "Fixed the order. The link now works"],
    ["A wheel stopped working", "Loose motor and servo wires", "Reconnected them. All wheels work"],
    ["Stood still 27 cm from the box", "Too little motor power when slow", "Set a lowest power. Stops at 20 cm"],
    ["False jumps in distance", "Sensor sometimes read too far", "Added a filter. No jump in 3 runs"]], 16, .76, bigsize=22, tint={0: RED, 1: GREY}, pad=.05)

# ---- 13 mapping
s = go(13, "Simulation")
text(s, .7, 1.25, 11.9, .5, "Two photos taken side by side show how far away things are. Many of them make a map.", 20)
yy = 2.15
pic(s, f"{IMG}/sim_left.png", .7, yy, w=3.05, alt="Left camera photo of a green box, simulated"); pic(s, f"{IMG}/sim_right.png", .7, yy + 1.815, w=3.05, alt="Right camera photo of the same box, simulated")
rect(s, 4.65, yy, 3.7, 3.53, fill=WHITE, name="paper"); pic(s, f"{IMG}/sim_depth.png", 4.65, yy + .33, w=3.7, alt="Distance picture: red is near, blue is far")
rect(s, 9.25, yy, 4.083, 3.53, fill=WHITE, name="paper"); pic(s, f"{IMG}/sim_plan.png", 9.4, yy + .25, w=3.75, alt="Floor plan of the simulated room with a route home")
for x in (3.83, 8.43): line(s, x, yy + 1.77, x + .74, yy + 1.77, YELLOW, 5, end=True)
for x, a, b in [(.7, "1. Two photos", "left phone, right phone"), (4.65, "2. Distance", "red is near, blue is far"), (9.25, "3. Floor plan", "black: walls, orange: way home")]:
    text(s, x, 5.78, 3.8, .45, a, 24, YELLOW, font=HEAD); text(s, x, 6.22, 3.8, .4, b, 16)
text(s, .7, 6.8, 10.5, .3, "**Simulation.** All pictures come from a computer-made room. No real room has been mapped yet.", 12, GREY)

# ---- 14 open + next
s = go(14)
table(s, .7, 1.4, [3.2, 4.35, 4.38], [
    ["Still open", "Where we are today", "Next step"],
    ["1. Power supply", "Restarts when the battery is part-used", "Fit 5 V buck converters, test again"],
    ["2. Exact driving", "1 m drive and left turn done once", "Repeat 1 m and 90° turns, both ways"],
    ["3. Wi-Fi drop", "Built, only tested with a silent laptop", "Switch off Wi-Fi, wheels in the air first"],
    ["4. Driving home", "Starts, accuracy not measured", "Measure the gap to the start"],
    ["5. Two cameras", "One phone works with the dashboard", "Add the second phone, calibrate both"],
    ["6. Real 3D map", "Works only in simulation", "Record and map the first real room"],
    ["7. Battery level", "No sensor on the circuit board", "Decide with the team if we add one"]], 16, .66, bigsize=22, fill={2: YELLOW}, tint={1: GREY}, pad=.05)

# ---- 15 team
s = go(15, "Rover", True, False)
table(s, .7, 1.4, [2.75, 3.2], [
    ["Name", "Work area"],
    ["Mahesh Navle", "Chassis and wheels"],
    ["Navneet Garg", "Electronics and power"],
    ["Tejal Narkhede", "Cameras, testing and report"],
    ["Namit Jain", "All software"],
    ["Viraj Nandanwar", "Sensors and rover tests"]], 18, .65, bigsize=24, pad=.02)
text(s, .7, 5.5, 5.9, 1.4, ["**Guide:** Prof. Saraswati Patil", "Group 04, Division CS-F", "DESH, Vishwakarma Institute of Technology, Pune"], 16, after=4)
realphoto(s, 7.1, 0, 6.233, 7.5, f"{IMG}/photo_front.jpg", "The real Vishwa Rover from the front", "Photo 3")

prs.core_properties.title = "Vishwa Rover progress review"; prs.core_properties.author = "Group 04, CS-F"
out = os.path.abspath("../Vishwa_Rover_Progress_Review.pptx"); prs.save(out); print(out, len(prs.slides))
