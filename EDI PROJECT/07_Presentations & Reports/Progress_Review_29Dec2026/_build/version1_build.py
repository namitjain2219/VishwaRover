import os, sys, math
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from kit import *
prs = new_deck(); IMG = "img"; T = MSO_SHAPE
SWAP = "\n\nTO PUT IN THE PHOTO: click the grey picture, press Delete, then click the small picture icon and choose your photo. It crops itself to fit."

# ---------------------------------------------------------------- 1 title
s = slide(prs, "Vishwa Rover", """
SAY: Good morning. We are Group 04 and our project is Vishwa Rover. It is a small four-wheel rover. We drive it from a laptop over Wi-Fi. Later it should make a 3D map of the place around it. Today we will show what works on the real rover, what went wrong, and what is still left.

BEFORE THE REVIEW: write the date on this slide.

LIKELY QUESTION: What does the name mean?
ANSWER: The title we registered is "Live 3D Terrain Mapping and Self-Checked Localization for Signal-Independent Rover Navigation". In simple words: a rover that maps a place and finds its own position without GPS.""" + SWAP, photo=True, num=False)
place(s.shapes.title, .7, 1.05, 5.5, 1.0)
for r in s.shapes.title.text_frame.paragraphs[0].runs: r.font.size = Pt(54)
text(s, .7, 2.2, 5.2, 1.4, "A small rover that will map a place where GPS does not work", 24)
text(s, .7, 3.75, 5.2, .9, ["**EDI Project 1, progress review**", "Date: ____________________"], 18, after=6)
text(s, .7, 5.0, 5.4, 1.75, ["Mahesh Navle, Navneet Garg, Tejal Narkhede,", "Namit Jain, Viraj Nandanwar",
     "Guide: Prof. Saraswati Patil", "Group 04, Division CS-F, DESH, VIT Pune"], 16, GREY, after=6)
photo(s, 6.6, .7, 6.03, 6.1, 1, "The whole rover", ["On a plain floor, in daylight", "From the front corner, camera held low"], IMG)

# ---------------------------------------------------------------- 2 purpose
s = slide(prs, "The goal: a map of a place before people go in", """
SAY: Think of a collapsed building, a cave, or the surface of another planet. GPS does not help there, and sending a person first is dangerous. Our idea is to send a small rover. It carries two phone cameras. The laptop uses the photos to make a 3D map. The picture shows the kind of map we want. It was made by our own software, but the room is a computer-made room. We have not made a map with the real rover yet.

LIKELY QUESTION: Why not just use GPS?
ANSWER: GPS signals come from satellites and are weak indoors and underground. The rover must find its position from its own wheels, motion sensor and cameras.

LIKELY QUESTION: Is this map real?
ANSWER: The software is real and the output is real, but the room is simulated.""")
text(s, .7, 1.6, 4.6, 4.8, ["A collapsed building or a cave can be dangerous, and GPS does not work inside.",
     "A small rover can go in first. Two phone cameras on it take photos. A laptop turns the photos into a 3D map.",
     "**Today the rover drives. The 3D map works only in simulation so far.**"], 20, after=14)
pic(s, f"{IMG}/sim_map.png", 6.3, 1.25, h=5.25, alt="3D map of a simulated room with walls, a floor and three coloured boxes")
text(s, 6.3, 6.6, 6.33, .3, "**Simulation.** Our software mapped a computer-made room. Ceiling removed.", 12, GREY)

# ---------------------------------------------------------------- 3 change
s = slide(prs, "Since 23 December, the rover has started to drive", """
SAY: On 23 December the rover was assembled, but we had not tested anything on it. Now the program runs on the rover, all four wheels drive and steer, and it stops before an obstacle. We also built a dashboard, which is one web page to control the rover. The last row has not changed: the 3D map still works only in simulation.

CHECK BEFORE THE REVIEW: this slide compares with our 23 December slides. If your guide last saw an older version, change the date in the title and in the table.

LIKELY QUESTION: What did your team make and what was made outside?
ANSWER: The chassis and circuit board were built by our teammates and a contractor. The software was written in our group.""")
table(s, .7, 1.5, [2.6, 3.7, 5.63], [
    ["", "23 December", "29 December"],
    ["Program", "Written, not loaded", "Loaded and running on the rover"],
    ["Driving", "Not tested", "Forward, backward and a left turn, on the floor"],
    ["Steering", "Not tested", "All four wheels steer and point straight"],
    ["Obstacle stop", "Not tested", "Stopped before a box in 3 of 3 floor runs"],
    ["Dashboard", "Not built", "Drives the real rover over Wi-Fi"],
    ["Battery only", "Not tested", "Full battery: over 10 minutes, no restart"],
    ["3D map", "Only in simulation", "Still only in simulation"]], 18, .62)

# ---------------------------------------------------------------- 4 how it works
s = slide(prs, "The ESP32 runs the rover, the laptop gives the orders", """
SAY: Start in the middle. The ESP32 is a small computer board on the rover. On the left are the sensors. They tell it how far the next object is, whether the rover is tilting or turning, and how many times the wheel has turned. On the right are four motors that roll the wheels and four servos that steer them. The orange lines are power. The battery feeds the circuit board, and the board shares out the power. At the top is the laptop. It talks to the ESP32 over Wi-Fi. The dashed line is the phone camera video. We have tested one phone with the dashboard. The second is still to be added.

LIKELY QUESTION: Why does the laptop do the mapping and not the ESP32?
ANSWER: Comparing photos needs much more memory and speed than an ESP32 has. The ESP32 does the fast safety work.

LIKELY QUESTION: Are the motors connected straight to the ESP32?
ANSWER: No. ESP32 pins can only give a small signal. A motor driver between them gives the motor its current. The left pair of motors shares one signal and the right pair shares the other.

LIKELY QUESTION: What happens if the laptop stops talking?
ANSWER: The program stops the motors. With the wheels in the air they stopped after 0.5 seconds in normal driving. We still have to test a real Wi-Fi drop.""")
ink, pw = INK, RED
node(s, 5.2, 1.5, 2.9, .95, "Laptop", "dashboard and mapping")
node(s, 5.2, 3.35, 2.9, 1.3, "ESP32", "small computer on the rover", lw=2.25, size=22)
node(s, 5.2, 5.7, 2.9, .95, "Circuit board (PCB)", "shares out the power", line=RED)
node(s, .7, 5.7, 2.9, .95, "Battery", "two cells, about 7.4 V", line=RED)
node(s, .7, 1.5, 2.9, .95, "Phone cameras", "one tested, one to add")
for i, (a, b) in enumerate([("Distance sensor", "sees what is in front"), ("Motion sensor", "feels tilting and turning"), ("Wheel sensor", "counts wheel turns")]):
    yy = 2.8 + i * .85; node(s, .7, yy, 2.9, .7, a, b, size=16)
    line(s, 3.6, yy + .35, 4.4, yy + .35)
line(s, 4.4, 3.15, 4.4, 4.85); line(s, 4.4, 4.0, 5.2, 4.0, end=True)
node(s, 9.7, 2.8, 2.5, .95, "4 drive motors", "roll the wheels"); node(s, 9.7, 4.25, 2.5, .95, "4 servo motors", "steer the wheels")
line(s, 8.1, 4.0, 8.9, 4.0); line(s, 8.9, 3.27, 8.9, 4.72)
line(s, 8.9, 3.27, 9.7, 3.27, end=True); line(s, 8.9, 4.72, 9.7, 4.72, end=True)
line(s, 6.65, 2.45, 6.65, 3.35, end=True, start=True, lw=2.25); text(s, 6.8, 2.72, 2.4, .35, "Wi-Fi, both ways", 14, GREY)
line(s, 3.6, 1.97, 5.2, 1.97, end=True, dash=True); text(s, 3.7, 1.62, 1.4, .3, "Wi-Fi video", 14, GREY)
line(s, 3.6, 6.17, 5.2, 6.17, RED, 2.25, end=True)
line(s, 6.65, 5.7, 6.65, 4.65, RED, 2.25, end=True); text(s, 6.8, 5.0, 1.6, .35, "5 V", 14, RED)
line(s, 8.1, 6.17, 12.63, 6.17, RED, 2.25); line(s, 12.63, 6.17, 12.63, 3.27, RED, 2.25)
line(s, 12.63, 3.27, 12.2, 3.27, RED, 2.25, end=True); line(s, 12.63, 4.72, 12.2, 4.72, RED, 2.25, end=True)
text(s, 8.3, 5.8, 3, .35, "motor and servo power", 14, RED)

# ---------------------------------------------------------------- 5 parts
s = slide(prs, "A small computer, three sensors and eight motors", """
SAY: This is the circuit board and the parts on the rover. The ESP32 is the small computer. The front sensor measures distance with sound. The motion sensor feels tilt and turning. A magnet on the rear left wheel passes a Hall sensor once in each turn, so we can count turns. Four motors drive and four servos steer.

LIKELY QUESTION: How does the wheel sensor give distance?
ANSWER: The wheel is 65 mm wide, so one turn is about 20 cm. One count means about 20 cm. Between counts the program estimates the distance, so a short move can be a few centimetres wrong.

LIKELY QUESTION: Why is there no battery level?
ANSWER: The circuit board has no part to measure the battery voltage. We would have to add one.""" + SWAP, photo=True)
photo(s, .7, 1.5, 5.5, 5.15, 2, "The circuit board, from above", ["ESP32, wires and black", "voltage parts clearly visible"], IMG)
table(s, 6.75, 1.4, [2.45, 3.43], [
    ["Part", "What it does"],
    ["ESP32", "Reads sensors, moves the wheels, uses Wi-Fi"],
    ["HC-SR04", "Measures distance in front with sound"],
    ["MPU6515", "Feels tilting and turning"],
    ["Hall sensor", "Counts turns with a magnet on one wheel"],
    ["4 BO motors", "Roll the wheels, 100 RPM type"],
    ["4 MG995 servos", "Turn each wheel to its steering angle"],
    ["PCB", "Joins the parts and shares out the power"]], 16, .67)

# ---------------------------------------------------------------- 6 steering
s = slide(prs, "Every wheel can turn, so the rover needs little space", """
SAY: In a car only the front wheels steer. On our rover all four wheels steer, each with its own servo motor. In the first drawing all wheels point forward, and it drives straight. In the second drawing every wheel turns by 45 degrees. Together they point around a circle, so the rover spins on the spot. In the third drawing all wheels turn by 90 degrees and the rover slides sideways, like a crab. Below each drawing we say how far it was tested.

LIKELY QUESTION: Why 45 degrees?
ANSWER: The wheels are at the corners of a square. At 45 degrees each wheel lies on the circle around the middle of the rover, so no tyre is dragged.

LIKELY QUESTION: What did you measure for the turn?
ANSWER: One left turn on the floor. The motion sensor said 87 degrees and it looked like about a quarter turn. We have not measured 90 degree turns properly, and right turns were not measured.

LIKELY QUESTION: What does the motor do while the wheels steer?
ANSWER: It waits until the wheels are close to the right angle, so the tyres are not dragged.""")
def rover(cx, cy, ang, sz=2.0, body=PALE, wheel=INK, front=True):
    h = sz / 2; rect(s, cx - h * .6, cy - h * .82, sz * .6, sz * .82, fill=body, line=INK, lw=1.25, name="body")
    for i, (dx, dy) in enumerate([(-h, -h), (h, -h), (-h, h), (h, h)]):
        rect(s, cx + dx - .13, cy + dy - .32, .26, .64, fill=wheel, rot=ang[i], name="wheel " + ["FL", "FR", "RL", "RR"][i])
    if front: text(s, cx - .7, cy - h * .85 + .08, 1.4, .3, "front", 14, GREY, align="c")
X = [2.35, 6.67, 10.98]; Y = 3.15
rover(X[0], Y, [0, 0, 0, 0]); rover(X[1], Y, [45, -45, -45, 45]); rover(X[2], Y, [90, 90, 90, 90])
line(s, X[0], Y + .55, X[0], Y - .35, RED, 3, end=True)
arc(s, X[1] - .42, Y - .28, .84, .84, 60, 330, RED, 3, end=False, start=True)
line(s, X[2] + .5, Y + .1, X[2] - .5, Y + .1, RED, 3, end=True)
for x, a, b, c in [(X[0], "Drive straight", "All wheels point forward.", "Tested on the floor, forward and backward."),
                   (X[1], "Turn on the spot", "Each wheel turns 45°, so the wheels follow a circle.", "One left turn tested on the floor. Right turn not measured."),
                   (X[2], "Slide sideways", "Each wheel turns 90°, and the rover moves like a crab.", "Built, no floor test written down yet.")]:
    text(s, x - 1.65, 4.85, 3.5, 1.9, ["**" + a + "**", b], 18, after=4)
    text(s, x - 1.65, 6.1, 3.5, .7, c, 14, GREY)

# ---------------------------------------------------------------- 7 alignment
s = slide(prs, "Small corrections made all four wheels point straight", """
SAY: When we told the rover to drive straight, the wheels did not all point straight. The drawing on the left shows how much each wheel was off. We sent one small correction to each wheel and looked until it was straight. Then we saved the four numbers in the program. Now they are used every time the rover moves.

LIKELY QUESTION: Why were the wheels not straight?
ANSWER: The most likely reason is the arm on the servo. It fits on small teeth, so it can only be fixed in steps. The rest has to be corrected in the program.

LIKELY QUESTION: How exact is this?
ANSWER: It was set by eye, not with a measuring tool. All four wheels look straight now.

NOTE: plus means the front of the wheel is turned to the left, minus means to the right.""")
def big(cx, ang, labels, wheel):
    cy, h = 3.75, 1.35
    rect(s, cx - .95, cy - 1.2, 1.9, 2.4, fill=PALE, line=INK, lw=1.25, name="body"); text(s, cx - .7, cy - 1.08, 1.4, .3, "front", 14, GREY, align="c")
    for i, (dx, dy) in enumerate([(-h, -h), (h, -h), (-h, h), (h, h)]):
        rect(s, cx + dx - .16, cy + dy - .42, .32, .84, fill=wheel, rot=ang[i], name="wheel")
        if labels:
            line(s, cx + dx, cy + dy - .62, cx + dx, cy + dy + .62, LINE, 1, dash=True)
            text(s, cx + dx + (.4 if dx > 0 else -1.4), cy + dy - .2, 1.0, .4, labels[i], 20, RED, True, align="l" if dx > 0 else "r")
big(3.2, [5, 8, -15, 8], ["5°", "8°", "15°", "8°"], RED); big(7.75, [0] * 4, None, INK)
text(s, 1.2, 6.05, 4, .4, "Before: how far each wheel was off", 16, align="c"); text(s, 6.0, 6.05, 3.5, .4, "After the correction", 16, align="c")
text(s, 10.05, 2.1, 2.6, 4.3, ["We told every wheel to point straight. None of them did.", "We corrected each wheel by eye and saved the four numbers in the program.", "All four now look straight."], 18, after=12)
text(s, .7, 6.62, 8, .3, "Drawing, seen from above. The angles are the corrections saved in the program.", 12, GREY)

# ---------------------------------------------------------------- 8 obstacle stop
s = slide(prs, "The rover stops by itself 20 cm before an obstacle", """
SAY: The sensor at the front sends out a sound that we cannot hear. The sound hits the box and comes back. The ESP32 measures the time and works out the distance. If the box is more than 45 cm away, the rover drives normally. Between 45 and 20 cm it slows down. Closer than 20 cm, it is not allowed to go forward. It can still go back or turn away.

LIKELY QUESTION: How is the distance calculated?
ANSWER: Distance = speed of sound x time / 2. We divide by two because the sound goes there and comes back. Example: 1.2 milliseconds is about 20 cm.

LIKELY QUESTION: How did you test it?
ANSWER: First with the wheels in the air: a hand closer than 20 cm stopped the motors 9 times out of 9. Then on the floor with a box: 3 of 3 runs stopped at 19 to 20 cm. That distance is read by the rover's own sensor, which sits a little behind the front edge, so the real gap is a few centimetres smaller.

LIKELY QUESTION: What can it not see?
ANSWER: Only the front is covered. It cannot see the sides, the back or stairs.""")
fy, bx = 4.35, 11.2                                       # floor line, box front; 1 cm = 0.1 in
z = lambda cm: bx - cm * .1
rect(s, z(20), fy, 2.0, .16, fill=RED, name="stop zone"); rect(s, z(45), fy, 2.5, .16, fill=AMBER, name="slow zone"); rect(s, .7, fy, z(45) - .7, .16, fill=LINE, name="free zone")
rect(s, bx, fy - 1.55, 1.43, 1.55, fill=PALE, line=INK, lw=1.25, name="box"); text(s, bx, fy - .95, 1.43, .4, "Box", 18, align="c")
fx = z(72)
rect(s, fx - 2.5, fy - 1.15, 2.5, .62, fill=PALE, line=INK, lw=1.25, name="rover body"); text(s, fx - 2.5, fy - 1.0, 2.2, .35, "Rover", 18, align="c")
for wx in (fx - 2.2, fx - .95): shape(s, T.OVAL, wx, fy - .65, .65, .65, fill=INK, name="wheel")
rect(s, fx, fy - 1.0, .14, .3, fill=INK, name="distance sensor")
text(s, fx - .9, fy - 1.62, 1.9, .3, "Distance sensor", 14, GREY, align="c")
line(s, fx + .3, fy - 1.0, bx - .1, fy - 1.0, INK, 1.5, end=True, dash=True); line(s, bx - .1, fy - .7, fx + .3, fy - .7, INK, 1.5, end=True, dash=True)
text(s, 5.6, fy - 1.38, 4, .3, "sound goes out", 14, GREY, align="c"); text(s, 5.6, fy - .62, 4, .3, "echo comes back", 14, GREY, align="c")
text(s, .7, 1.3, 11.9, .8, "The front sensor sends a sound and waits for the echo. A longer wait means more distance.", 20)
text(s, .7, 4.65, 5.5, 1.0, ["**More than 45 cm**", "Normal speed"], 18, after=2)
text(s, z(45), 4.65, 2.3, 1.0, ["**45 to 20 cm**", "Slows down"], 18, after=2)
text(s, z(20), 4.65, 3.4, 1.3, ["**Under 20 cm**", "Forward is blocked. It can still go back or turn."], 18, after=2)
text(s, .7, 6.1, 11.9, .75, "**Floor test: 3 of 3 runs stopped at 19 to 20 cm**, read by the rover's own sensor.", 20)

# ---------------------------------------------------------------- 9 dashboard
s = slide(prs, "One page on the laptop controls the whole rover", """
SAY: This is our dashboard. It is a web page that runs on the laptop. The map on the left shows where the rover thinks it is. On the right are the two cameras and the distance to the next object. At the bottom left are the drive buttons. You must hold a button to drive. When you let go, the rover stops. The red STOP button is always in the same place, and the space bar does the same. This picture is from our simulator, which is why it shows two cameras. We have also used the page to drive the real rover over Wi-Fi.

LIKELY QUESTION: What works with the real rover?
ANSWER: Live readings, driving, STOP, exploring and driving home were used on the real rover. We tested one phone camera. The second camera and the depth picture are not tested on the real rover.

LIKELY QUESTION: What is autonomy?
ANSWER: The rover drives by itself. It is off at every start. If we switch it on and nobody gives a command for 15 seconds, it begins to explore. A person can always take over.

LIKELY QUESTION: Does it need the internet?
ANSWER: No. The laptop and the rover only need to be on the same Wi-Fi.""")
pic(s, f"{IMG}/dash_live.png", .7, 1.45, w=9.1, alt="Dashboard in simulator mode: map, two camera pictures, depth, distance ahead, drive buttons and STOP", border=True)
text(s, 10.15, 1.4, 2.5, 5.2, ["**Map:** where the rover thinks it is", "**Cameras:** what it sees", "**Distance ahead:** how far to the next object", "**Hold to drive:** let go and it stops", "**STOP:** always at the top right"], 18, after=14)
text(s, .7, 6.65, 9.1, .3, "**Simulation.** With the real rover we have tested driving, STOP, live readings and one camera.", 12, GREY)

# ---------------------------------------------------------------- 10 tests
s = slide(prs, "What we tested on the real rover, and what we got", """
SAY: These are results from the real rover, not from simulation. We started with the wheels in the air because that is safe. Then we did short drives on the floor. The rover drove about one metre when we asked for one metre. It stopped before a box three times out of three. In the last test it ran on a full battery, without any cable, for more than ten minutes and did not restart. Exploring and driving home both started, but we did not measure how close it came to home.

LIKELY QUESTION: How many times did you repeat each test?
ANSWER: The box stop was done three times after the last fix. The 1 metre drive and the left turn were done once with the final settings, so we still have to repeat them.

LIKELY QUESTION: In the 1 metre test, did all sensors agree?
ANSWER: No. The tape showed about 100 cm and the rover estimated 98 cm, but the front sensor changed by only about 90 cm. We have not explained this yet.

LIKELY QUESTION: How do you know it did not restart?
ANSWER: The dashboard keeps a log. From 00:35 to 00:45 on 29 December it shows no restart and no lost contact. Then we switched the rover off.""")
table(s, .7, 1.4, [3.3, 4.3, 4.33], [
    ["Test", "How we did it", "Result"],
    ["Drive forward 1 m", "Floor, measured with a tape, 1 run", "About 100 cm, turned by 0.6°"],
    ["Turn left", "Floor, motion sensor, 1 run", "87°, about a quarter turn by eye"],
    ["Stop before a box", "Floor, rover's own sensor", "3 of 3 runs, at 19 to 20 cm"],
    ["Stop for a hand", "Wheels in the air", "9 of 9 times"],
    ["Wi-Fi link", "Messages counted on the laptop", "About 10 per second, longest gap 0.34 s"],
    ["Laptop goes silent", "Wheels in the air, normal driving", "Motors stopped after 0.5 s"],
    ["Battery only, no cable", "Full battery, driven from the dashboard", "More than 10 minutes, no restart"],
    ["Explore and drive home", "Started from the dashboard", "Both started. Accuracy not measured"]], 16, .55)
text(s, .7, 6.55, 10.5, .3, "The last two tests were on 29 December, on battery only. The others were on 27 December, most with a USB cable as power.", 12, GREY)

# ---------------------------------------------------------------- 11 brown-out
s = slide(prs, "Our biggest problem: weak power restarted the rover", """
SAY: On 27 December the rover kept restarting when it ran only on the battery. Follow the circle. Wi-Fi switches on and needs more current. The 5 volt supply cannot give enough, so the voltage drops. The ESP32 protects itself and restarts. Then Wi-Fi switches on again, and the circle repeats. This is called a brown-out. We found it by adding a start-up diary to the program. It saves the reason for each restart. On 29 December, with a full battery, it ran for more than ten minutes without a restart. But the supply is still weak, so we do not call this solved.

LIKELY QUESTION: Did you measure the voltage?
ANSWER: No, we did not measure it with a meter. The ESP32 reported "low voltage" as the reason for the restart.

LIKELY QUESTION: What is a buck converter and why is it better?
ANSWER: It is a small board that changes the battery voltage to 5 volts by switching very fast, so it wastes little energy. A linear regulator such as the 7805 turns the extra voltage into heat.

LIKELY QUESTION: Which parts get too warm?
ANSWER: Black parts on the circuit board. We think they are the 7805 voltage regulators, but we still have to confirm that.""")
node(s, 2.75, 1.65, 2.9, .95, "Wi-Fi switches on", "needs more current"); node(s, 5.2, 3.5, 2.5, .95, "5 V supply drops", "it is too weak", line=RED, lw=2.25)
node(s, 2.75, 5.35, 2.9, .95, "ESP32 sees low voltage", "and switches itself off"); node(s, .7, 3.5, 2.5, .95, "ESP32 starts again", "from the beginning")
line(s, 5.65, 2.12, 6.45, 3.5, end=True, lw=2.25); line(s, 6.45, 4.45, 5.65, 5.82, end=True, lw=2.25)
line(s, 2.75, 5.82, 1.95, 4.45, end=True, lw=2.25); line(s, 1.95, 3.5, 2.75, 2.12, end=True, lw=2.25)
text(s, 8.4, 1.55, 4.23, 5.2, ["**What we saw:** on battery only, 14 starts in a row ended in a restart when Wi-Fi switched on.",
     "**How we found it:** we added a diary to the program. It saves the reason for each restart.",
     "**What we changed:** lower Wi-Fi power. On a full battery it then ran for more than 10 minutes.",
     "**Still open:** parts on the board get too warm. We plan to fit 5 V buck converters."], 18, after=14)

# ---------------------------------------------------------------- 12 problems
s = slide(prs, "Other problems we found, and how we solved them", """
SAY: Testing on the real rover showed problems that we could not see in simulation. I will explain two of them. The first: when we lifted the left side, the rover said the front was up. The sensor sits turned on the board, so two directions were swapped. We changed them in the program and checked both by hand. The second: the dashboard could not listen to the rover on Windows. The program tried to listen before its network connection was ready. We fixed the order and it connected.

LIKELY QUESTION: Why did it stop 27 cm away and not at 20?
ANSWER: The rover slows down near a box. The motor power became so low that the wheels stood still and hummed. We set a lowest power for that zone.

LIKELY QUESTION: How do you stop wires from coming loose again?
ANSWER: We pushed them back in and all wheels work. A lasting fix, such as locking connectors or tying the wires down, is still to be done.

LIKELY QUESTION: What was the Windows error?
ANSWER: Error 10022. It appears when a program listens on a network socket that is not yet bound to a port.""")
table(s, .7, 1.4, [3.75, 4.0, 4.18], [
    ["What went wrong", "Why", "What we did, and the check"],
    ["Rover drove backwards", "Motor direction was reversed", "Changed the setting. Drives forward"],
    ["Tilt directions were swapped", "Sensor sits turned on the board", "Swapped them back. Checked by hand"],
    ["No Wi-Fi link on Windows", "Program listened too early", "Fixed the order. The link now works"],
    ["A wheel stopped working", "Loose motor and servo wires", "Reconnected them. All wheels work"],
    ["Stood still 27 cm from the box", "Too little motor power when slow", "Set a lowest power. Now stops at 20 cm"],
    ["False jumps in distance", "Sensor sometimes read too far", "Added a filter. No false jump in 3 runs"]], 16, .74)

# ---------------------------------------------------------------- 13 mapping
s = slide(prs, "The mapping software works, but only in simulation", """
SAY: This is the part we do next. Two phones will take a photo at the same moment, like our two eyes. Look at the green box: it is at a slightly different place in the two photos. A near object shifts more than a far one. From this shift the laptop works out the distance of each point. The colour picture shows that: red is near, blue is far. Many of these pictures are joined into a map. All pictures here come from a computer-made room.

LIKELY QUESTION: How exact is it?
ANSWER: In simulation the average position error went down from 13.8 cm with the wheels only to about 5 cm with the cameras. We have no number for a real room yet.

LIKELY QUESTION: What is needed before it works on the rover?
ANSWER: Fix both phones firmly, add the second phone, and calibrate the cameras with a printed chessboard. Then we record the first real room.

LIKELY QUESTION: What is calibration?
ANSWER: We photograph a board whose size we know. From that the program learns the lens and the distance between the two phones.""")
text(s, .7, 1.3, 11.9, .8, "Two photos taken side by side show how far away things are. Many of them make a map.", 20)
yy = 2.45
pic(s, f"{IMG}/sim_left.png", .7, yy, w=2.85, alt="Left camera photo of a green box, simulated"); pic(s, f"{IMG}/sim_right.png", .7, yy + 1.72, w=2.85, alt="Right camera photo of the same box, simulated")
pic(s, f"{IMG}/sim_depth.png", 4.75, yy + .28, h=2.76, alt="Distance picture: red is near, blue is far"); 
pic(s, f"{IMG}/sim_plan.png", 9.05, yy + .23, w=3.58, alt="Floor plan of the simulated room with a route home")
line(s, 3.75, yy + 1.66, 4.55, yy + 1.66, end=True, lw=2.25); line(s, 8.3, yy + 1.66, 8.95, yy + 1.66, end=True, lw=2.25)
text(s, .7, 5.95, 3.2, .7, ["**1. Two photos**", "left phone, right phone"], 16, after=2)
text(s, 4.75, 5.95, 3.8, .7, ["**2. Distance**", "red is near, blue is far"], 16, after=2)
text(s, 9.05, 5.95, 3.6, .7, ["**3. Floor plan**", "black: walls, orange: way home"], 16, after=2)
text(s, .7, 6.75, 10.5, .3, "**Simulation.** All pictures come from a computer-made room. No real room has been mapped yet.", 12, GREY)

# ---------------------------------------------------------------- 14 open + next
s = slide(prs, "What is still open, and what we do next", """
SAY: We want to be clear about what is not finished. The first job is the power supply, because every other test depends on it. Then we measure driving and turning properly. Then we test what happens when Wi-Fi drops, first with the wheels in the air. After that we add the second phone, calibrate, and record the first real room.

LIKELY QUESTION: When will it be finished?
ANSWER: Give the date you agreed with your guide. We have not written a date here because it depends on the new power parts.

LIKELY QUESTION: What is the biggest risk?
ANSWER: The power supply. If it is weak, the rover can restart in the middle of a run.

LIKELY QUESTION: Why test Wi-Fi drop again if the motors already stopped?
ANSWER: We only tested the laptop going silent, with the wheels in the air. A real drop on the floor is a different test.""")
table(s, .7, 1.4, [3.05, 4.45, 4.43], [
    ["Still open", "Where we are today", "Next step"],
    ["1. Power supply", "Still weak, some parts get too warm", "Fit 5 V buck converters, test again"],
    ["2. Exact driving", "1 m drive and left turn done once", "Repeat 1 m and 90° turns, both ways"],
    ["3. Wi-Fi drop", "Built, only tested with a silent laptop", "Switch off Wi-Fi, wheels in the air first"],
    ["4. Driving home", "Starts, accuracy not measured", "Measure the gap to the start with a tape"],
    ["5. Two cameras", "One phone works with the dashboard", "Add the second phone, calibrate both"],
    ["6. Real 3D map", "Works only in simulation", "Record and map the first real room"],
    ["7. Battery level", "No sensor on the circuit board", "Decide with the team if we add one"]], 16, .67)

# ---------------------------------------------------------------- 15 team
s = slide(prs, "Our team", """
SAY: This is our team. Each person will say in one sentence what they did. We thank our guide, Prof. Saraswati Patil. We are ready for your questions.

CHECK BEFORE THE REVIEW: the work areas come from our plan of 11 December. Change a line if someone did something else.

LIKELY QUESTION: What did each of you learn?
ANSWER: Each person answers for their own part. Keep one real example ready, such as the loose wire, the swapped tilt directions or the restarts.

LIKELY QUESTION: What was made outside?
ANSWER: A contractor helped to build the chassis and the circuit board. Say clearly which parts your team made.""" + SWAP, photo=True)
table(s, .7, 1.4, [2.6, 3.4], [
    ["Name", "Work area"],
    ["Mahesh Navle", "Chassis and wheels"],
    ["Navneet Garg", "Electronics and power"],
    ["Tejal Narkhede", "Cameras, testing and report"],
    ["Namit Jain", "All software"],
    ["Viraj Nandanwar", "Sensors and rover tests"]], 18, .62)
text(s, .7, 5.45, 5.7, 1.2, ["**Guide:** Prof. Saraswati Patil", "Group 04, Division CS-F", "DESH, Vishwakarma Institute of Technology, Pune"], 16, after=4)
photo(s, 7.1, 1.5, 5.53, 5.15, 3, "The team with the rover", ["All five members,", "rover in front on a table"], IMG)

prs.core_properties.title = "Vishwa Rover progress review"; prs.core_properties.author = "Group 04, CS-F"
out = os.path.abspath("../Vishwa_Rover_Progress_Review.pptx"); prs.save(out); print(out, len(prs.slides))
