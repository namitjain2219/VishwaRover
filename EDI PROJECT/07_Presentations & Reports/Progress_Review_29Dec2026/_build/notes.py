# title, speaker notes, slide has a photo to swap
N = [
    ("Vishwa Rover", """
SAY: Good morning. We are Group 04 and our project is Vishwa Rover. It is a small four-wheel rover. We drive it from a laptop over Wi-Fi. Later it should make a 3D map of the place around it. Today we will show what works on the real rover, what went wrong, and what is still left.

BEFORE THE REVIEW: write the date on this slide.

LIKELY QUESTION: What does the name mean?
ANSWER: The title we registered is "Live 3D Terrain Mapping and Self-Checked Localization for Signal-Independent Rover Navigation". In simple words: a rover that maps a place and finds its own position without GPS.""", True),
    ("The goal: a map of a place before people go in", """
SAY: Think of a collapsed building, a cave, or the surface of another planet. GPS does not help there, and sending a person first is dangerous. Our idea is to send a small rover. It carries two phone cameras. The laptop uses the photos to make a 3D map. The picture shows the kind of map we want. It was made by our own software, but the room is a computer-made room. We have not made a map with the real rover yet.

LIKELY QUESTION: Why not just use GPS?
ANSWER: GPS signals come from satellites and are weak indoors and underground. The rover must find its position from its own wheels, motion sensor and cameras.

LIKELY QUESTION: Is this map real?
ANSWER: The software is real and the output is real, but the room is simulated.""", False),
    ("Since 23 December, the rover has started to drive", """
SAY: On 23 December the rover was assembled, but we had not tested anything on it. Now the program runs on the rover, all four wheels drive and steer, and it stops before an obstacle. We also built a dashboard, which is one web page to control the rover. The last row has not changed: the 3D map still works only in simulation.

CHECK BEFORE THE REVIEW: this slide compares with our 23 December slides. If your guide last saw an older version, change the date in the title and in the table.

LIKELY QUESTION: What did your team make and what was made outside?
ANSWER: The chassis and circuit board were built by our teammates and a contractor. The software was written in our group.""", False),
    ("The ESP32 runs the rover, the laptop gives the orders", """
SAY: Start in the middle. The ESP32 is a small computer board on the rover. On the left are the sensors. They tell it how far the next object is, whether the rover is tilting or turning, and how many times the wheel has turned. On the right are four motors that roll the wheels and four servos that steer them. The red lines are power. The battery feeds the circuit board, and the board shares out the power. At the top is the laptop. It talks to the ESP32 over Wi-Fi. The dashed line is the phone camera video. We have tested one phone with the dashboard. The second is still to be added.

LIKELY QUESTION: Why does the laptop do the mapping and not the ESP32?
ANSWER: Comparing photos needs much more memory and speed than an ESP32 has. The ESP32 does the fast safety work.

LIKELY QUESTION: Are the motors connected straight to the ESP32?
ANSWER: No. ESP32 pins can only give a small signal. A motor driver between them gives the motor its current. The left pair of motors shares one signal and the right pair shares the other.

LIKELY QUESTION: What happens if the laptop stops talking?
ANSWER: The program stops the motors. With the wheels in the air they stopped after 0.5 seconds in normal driving. We still have to test a real Wi-Fi drop.""", False),
    ("A small computer, three sensors and eight motors", """
SAY: This is the circuit board and the parts on the rover. The ESP32 is the small computer. The front sensor measures distance with sound. The motion sensor feels tilt and turning. A magnet on the rear left wheel passes a Hall sensor once in each turn, so we can count turns. Four motors drive and four servos steer.

LIKELY QUESTION: How does the wheel sensor give distance?
ANSWER: The wheel is 65 mm wide, so one turn is about 20 cm. One count means about 20 cm. Between counts the program estimates the distance, so a short move can be a few centimetres wrong.

LIKELY QUESTION: Why is there no battery level?
ANSWER: The circuit board has no part to measure the battery voltage. We would have to add one.""", True),
    ("Every wheel can turn, so the rover needs little space", """
SAY: In a car only the front wheels steer. On our rover all four wheels steer, each with its own servo motor. In the first drawing all wheels point forward, and it drives straight. In the second drawing every wheel turns by 45 degrees. Together they point around a circle, so the rover spins on the spot. In the third drawing all wheels turn by 90 degrees and the rover slides sideways, like a crab. Below each drawing we say how far it was tested.

LIKELY QUESTION: Why 45 degrees?
ANSWER: The wheels are at the corners of a square. At 45 degrees each wheel lies on the circle around the middle of the rover, so no tyre is dragged.

LIKELY QUESTION: What did you measure for the turn?
ANSWER: One left turn on the floor. The motion sensor said 87 degrees and it looked like about a quarter turn. We have not measured 90 degree turns properly, and right turns were not measured.

LIKELY QUESTION: What does the motor do while the wheels steer?
ANSWER: It waits until the wheels are close to the right angle, so the tyres are not dragged.""", False),
    ("Small corrections made all four wheels point straight", """
SAY: When we told the rover to drive straight, the wheels did not all point straight. The drawing on the left shows how much each wheel was off. We sent one small correction to each wheel and looked until it was straight. Then we saved the four numbers in the program. Now they are used every time the rover moves.

LIKELY QUESTION: Why were the wheels not straight?
ANSWER: The most likely reason is the arm on the servo. It fits on small teeth, so it can only be fixed in steps. The rest has to be corrected in the program.

LIKELY QUESTION: How exact is this?
ANSWER: It was set by eye, not with a measuring tool. All four wheels look straight now.

NOTE: plus means the front of the wheel is turned to the left, minus means to the right.""", False),
    ("The rover stops by itself 20 cm before an obstacle", """
SAY: The sensor at the front sends out a sound that we cannot hear. The sound hits the box and comes back. The ESP32 measures the time and works out the distance. If the box is more than 45 cm away, the rover drives normally. Between 45 and 20 cm it slows down. Closer than 20 cm, it is not allowed to go forward. It can still go back or turn away.

LIKELY QUESTION: How is the distance calculated?
ANSWER: Distance = speed of sound x time / 2. We divide by two because the sound goes there and comes back. Example: 1.2 milliseconds is about 20 cm.

LIKELY QUESTION: How did you test it?
ANSWER: First with the wheels in the air: a hand closer than 20 cm stopped the motors 9 times out of 9. Then on the floor with a box: 3 of 3 runs stopped at 19 to 20 cm. That distance is read by the rover's own sensor, which sits a little behind the front edge, so the real gap is a few centimetres smaller.

LIKELY QUESTION: What can it not see?
ANSWER: Only the front is covered. It cannot see the sides, the back or stairs.""", False),
    ("One page on the laptop controls the whole rover", """
SAY: This is our dashboard. It is a web page that runs on the laptop. The map on the left shows where the rover thinks it is. On the right are the two cameras and the distance to the next object. At the bottom left are the drive buttons. You must hold a button to drive. When you let go, the rover stops. The red STOP button is always in the same place, and the space bar does the same. This picture is from our simulator, which is why it shows two cameras. We have also used the page to drive the real rover over Wi-Fi.

LIKELY QUESTION: What works with the real rover?
ANSWER: Live readings, driving, STOP, exploring and driving home were used on the real rover. We tested one phone camera. The second camera and the depth picture are not tested on the real rover.

LIKELY QUESTION: What is autonomy?
ANSWER: The rover drives by itself. It is off at every start. If we switch it on and nobody gives a command for 15 seconds, it begins to explore. A person can always take over.

LIKELY QUESTION: Does it need the internet?
ANSWER: No. The laptop and the rover only need to be on the same Wi-Fi.""", False),
    ("What we tested on the real rover, and what we got", """
SAY: These are results from the real rover, not from simulation. We started with the wheels in the air because that is safe. Then we did short drives on the floor. The rover drove about one metre when we asked for one metre. It stopped before a box three times out of three. In the last test it ran on a full battery, without any cable, for more than ten minutes and did not restart. Exploring and driving home both started, but we did not measure how close it came to home.

LIKELY QUESTION: How many times did you repeat each test?
ANSWER: The box stop was done three times after the last fix. The 1 metre drive and the left turn were done once with the final settings, so we still have to repeat them.

LIKELY QUESTION: In the 1 metre test, did all sensors agree?
ANSWER: No. The tape showed about 100 cm and the rover estimated 98 cm, but the front sensor changed by only about 90 cm. We have not explained this yet.

LIKELY QUESTION: How do you know it did not restart?
ANSWER: The dashboard keeps a log. From 00:35 to 00:45 on 29 December it shows no restart and no lost contact. Then we switched the rover off.""", False),
    ("Our biggest problem: weak power restarted the rover", """
SAY: On 27 December the rover kept restarting when it ran only on the battery. Follow the circle. Wi-Fi switches on and needs more current. The 5 volt supply cannot give enough, so the voltage drops. The ESP32 protects itself and restarts. Then Wi-Fi switches on again, and the circle repeats. This is called a brown-out. We found it by adding a start-up diary to the program. It saves the reason for each restart. On 29 December, with a full battery, it ran for more than ten minutes without a restart. But the supply is still weak, so we do not call this solved.

LIKELY QUESTION: Did you measure the voltage?
ANSWER: No, we did not measure it with a meter. The ESP32 reported "low voltage" as the reason for the restart.

LIKELY QUESTION: What is a buck converter and why is it better?
ANSWER: It is a small board that changes the battery voltage to 5 volts by switching very fast, so it wastes little energy. A linear regulator such as the 7805 turns the extra voltage into heat.

LIKELY QUESTION: Which parts get too warm?
ANSWER: Black parts on the circuit board. We think they are the 7805 voltage regulators, but we still have to confirm that.""", False),
    ("Other problems we found, and how we solved them", """
SAY: Testing on the real rover showed problems that we could not see in simulation. I will explain two of them. The first: when we lifted the left side, the rover said the front was up. The sensor sits turned on the board, so two directions were swapped. We changed them in the program and checked both by hand. The second: the dashboard could not listen to the rover on Windows. The program tried to listen before its network connection was ready. We fixed the order and it connected.

LIKELY QUESTION: Why did it stop 27 cm away and not at 20?
ANSWER: The rover slows down near a box. The motor power became so low that the wheels stood still and hummed. We set a lowest power for that zone.

LIKELY QUESTION: How do you stop wires from coming loose again?
ANSWER: We pushed them back in and all wheels work. A lasting fix, such as locking connectors or tying the wires down, is still to be done.

LIKELY QUESTION: What was the Windows error?
ANSWER: Error 10022. It appears when a program listens on a network socket that is not yet bound to a port.""", False),
    ("The mapping software works, but only in simulation", """
SAY: This is the part we do next. Two phones will take a photo at the same moment, like our two eyes. Look at the green box: it is at a slightly different place in the two photos. A near object shifts more than a far one. From this shift the laptop works out the distance of each point. The colour picture shows that: red is near, blue is far. Many of these pictures are joined into a map. All pictures here come from a computer-made room.

LIKELY QUESTION: How exact is it?
ANSWER: In simulation the average position error went down from 13.8 cm with the wheels only to about 5 cm with the cameras. We have no number for a real room yet.

LIKELY QUESTION: What is needed before it works on the rover?
ANSWER: Fix both phones firmly, add the second phone, and calibrate the cameras with a printed chessboard. Then we record the first real room.

LIKELY QUESTION: What is calibration?
ANSWER: We photograph a board whose size we know. From that the program learns the lens and the distance between the two phones.""", False),
    ("What is still open, and what we do next", """
SAY: We want to be clear about what is not finished. The first job is the power supply, because every other test depends on it. Then we measure driving and turning properly. Then we test what happens when Wi-Fi drops, first with the wheels in the air. After that we add the second phone, calibrate, and record the first real room.

LIKELY QUESTION: When will it be finished?
ANSWER: Give the date you agreed with your guide. We have not written a date here because it depends on the new power parts.

LIKELY QUESTION: What is the biggest risk?
ANSWER: The power supply. If it is weak, the rover can restart in the middle of a run.

LIKELY QUESTION: Why test Wi-Fi drop again if the motors already stopped?
ANSWER: We only tested the laptop going silent, with the wheels in the air. A real drop on the floor is a different test.""", False),
    ("Our team", """
SAY: This is our team. Each person will say in one sentence what they did. We thank our guide, Prof. Saraswati Patil. We are ready for your questions.

CHECK BEFORE THE REVIEW: the work areas come from our plan of 11 December. Change a line if someone did something else.

LIKELY QUESTION: What did each of you learn?
ANSWER: Each person answers for their own part. Keep one real example ready, such as the loose wire, the swapped tilt directions or the restarts.

LIKELY QUESTION: What was made outside?
ANSWER: A contractor helped to build the chassis and the circuit board. Say clearly which parts your team made.""", True),
]
