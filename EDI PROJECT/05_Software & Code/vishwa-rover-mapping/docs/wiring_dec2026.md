# Wiring and firmware for the PCB (26 Dec 2026)

Source: the team's circuit diagram and pin list. The firmware follows this table (`firmware/rover_esp32/config.h`).
Status: loaded on the rover on 27 Dec 2026. Tested with the wheels in the air, then in short drives on the floor (USB cable on).

| Tested on the rover, 27 Dec 2026 | Result |
|---|---|
| ESP32 start, ultrasonic readings | works |
| Motion sensor (ID 0x74) and gyro | works; gravity 0.99 g. left/right sign checked in the floor turn |
| 4 servos | order (FL, RL, RR, FR) and direction corrected in config.h and confirmed by eye |
| 4 motors | all spin. Front left started late; a 0.2 s starting kick (KICK_PWM) fixed it, confirmed by eye |
| Motor noise freezing the ESP32 for 1 s (built-in I2C driver) | fixed with soft_i2c.h; longest delay 1 ms in the last run |
| Magnet count | one per turn: every 1.9-1.7 s at power 150, every 1.3 s at power 200 |
| Obstacle stop | works, wheels in the air: 9 of 9 hand passes closer than 20 cm stopped the motors, and they restarted after |
| Floor drive, "D 30" | first run went backwards, INVERT settings changed; second run went forwards, turned 0.8 deg, but only about 18 cm (tape and front sensor agree) while the rover estimated 28 cm. EST_FULL_MPS lowered to 0.13 |
| Floor drive, "D 100" (after that change) | forwards, turned 0.6 deg, stopped by itself after 12 s. Tape: about 100 cm; rover estimate 98 cm; front sensor changed by only about 90 cm (difference not explained yet) |
| Floor turn, 90 deg left (18 deg test spin + "T 72") | turned left, about a quarter turn by eye; gyro said 87 deg. GYRO_SIGN 1 is right |
| Battery only, after a full charge | ran 5 min and spun the wheels in the air without a restart, then fell back into low-voltage restarts (13 of 15 starts in the diary). U1 still needs a 5 V, 2 A buck converter |
| USB + battery, wheels in the air, over Wi-Fi | forward, backward, forward: all four wheels spun, no restart |
| Rear left servo | stopped obeying commands (still jerked at power-on); worked again after its cable was reconnected. All four steer 40 deg on command |
| Dashboard with the real rover (USB) | live readings, STOP and Release confirmed by the rover. Stop on key release / closed tab and the phone cameras not checked yet |
| Dashboard over Wi-Fi (USB only as power) | 10 messages/s, STOP and Release confirmed by the rover. Needed a fix in rover_link.py (Windows error 10022) |
| Battery only again, cable pulled | restarts: 5 messages at 8.5 s after its start, then silent for the rest of a 45 s watch. Battery charge at that moment not known |
| Battery only, fully charged, no USB, driven from the dashboard (29 Dec) | user: all working. Dashboard log 00:35 to 00:45: no restart and no lost contact in over 10 minutes; the log shows front stops, tilt warnings, explore and drive-home starting, one "stuck" warning. At 00:45:43 the user switched the rover off. Not measured: distances, turn angles, how close it got to home |
| Battery only, not freshly charged (29 Dec, 01:31 to 02:10) | restarts again and again, mostly while standing still; 12 to 20 s without contact each time. Start-up diary: 13 of the last 15 starts = voltage dropped too low. Wi-Fi itself fine |
| Less current: Wi-Fi power 5 dBm, CPU 80 MHz (29 Dec) | loaded. On USB power: 148 of 148 answers once connected, worst 365 ms, longest loop 7 ms. On battery alone, standing still: ran about 100 s, then restarted and was silent for about 25 s. Not enough: the 5 V supply must be fixed. Battery charge at that moment not confirmed |
| Time to reconnect after a restart (29 Dec, USB power) | the phone hotspot refuses the first attempt every time (reason 2). Retrying at once: 16.3 s instead of 21.7 s (9 of 9 starts). Remembering the channel gave no gain. Wi-Fi power back to 8.5 dBm: 5 dBm was not the cause |
| Wheel alignment (29 Dec) | trims FL +5, FR +8, RL -15, RR +8 deg loaded; all four straight by eye (user). RL is large: at full sideways steering it can not turn far enough |
| Battery only, used battery (29 Dec, 02:36) | at least 2 restarts in 110 s, silent 21 to 23 s each time. Parts on the PCB got too warm earlier (user) (probably the 7805s, not confirmed). Open: 5 V buck converter |
| Turning and exploring cut the connection (29 Dec, dashboard log 21:53 to 22:07) | restarts of the ESP32, not Wi-Fi (likely the 5 V dipping when four servos start together, not measured): "Turn 90 right" at 22:03:11 lost contact 1 s later, exploring lost it after 3 s and 10 s, and each time the ESP32 came back freshly started. It also restarted 2 times while only standing still. New firmware moves the servos one after another at half speed and switches their pulses off after 1.5 s of standing. Loaded 29 Dec over USB: starts cleanly, 0 restarts in 32 s standing on USB power. The start-up diary read then: 11 of the last 15 starts = voltage dropped too low. Turning and exploring NOT tested yet |
| Floor turns with the new steering, USB + battery (29 Dec, 22:30) | "T 90" first stopped at 52 deg: at power 120 the rover stood still. TURN_MIN_PWM 140 and a climbing push (TURN_BOOST_PWM) added and loaded. Then 87.6 deg left in 7.2 s, 87.4 deg right in 4.6 s (gyro), "D 30" and "D -30" twice each, no restart |
| Battery only, over Wi-Fi (29 Dec, 22:42) | cable pulled without a restart. "Turn 90 left": the rover did not react at all and its readings did not change (not explained yet). "Turn 90 right": contact lost after 1 s, ESP32 restarted, back after 16 s. Steering one servo at a time is NOT enough on this supply. Battery charge not known. Exploring and drive home not tested |
| Battery only, second round (29 Dec, 22:46 to 22:55) | "Turn 90 left" 87 deg and "Turn 90 right" back to 0 deg, both without a restart. Then exploring: started, contact lost 1.7 s later, ESP32 restarted, back after 24 s; lost again a few seconds later while standing still; lost again 1.3 s after "D 30". Stopped there. Battery charge not known. Exploring and drive home still NOT tested |
| Explore and drive home, USB in + battery (29 Dec, about 22:56) | explored about 20 s: drove 0.37 m and turned to look around, no restart. Drive home FAILED: turned to 150 deg, then stood still about 25 s, wheels pushed but not turning, and parked asking for help (tilt 26 deg shown at the end, perhaps lifted by hand). Cause in the code: the way home used the old weak turn. Changed the same night to the measured turn with the climbing push (autonomy.h `homeStep`). Passes in the simulator; NOT loaded on the rover, NOT tested on it |
| Commands ignored over Wi-Fi (29 Dec) | several one-time commands got no reaction; pings to the rover lost 6 to 70 % (part of that may be restarts). The dashboard now repeats a command until the rover's status shows it (hub.py, `_ask`). Passed with a simulated lossy link, not used with the real rover yet |
| Rear left servo stopped again (29 Dec, evening) | later steered to 90 deg and back on command (user saw it), motors off, no restart in the servo tests. Second time this servo stopped: loose plug or cable suspected, not proven |
| Hand tests, motors off | front sensor steady at 53.7 cm with a box 50 cm from the rover front (sensor sits further back); SLOW below 45 cm and STOP below 20 cm, 3 of 3; tilt alarm on at 25.7 deg |
| Tilt directions | sideways and front-back were swapped; fixed with ACCEL_FORWARD / ACCEL_LEFT. Both directions checked on the rover after the fix (left side up = sideways 34 deg, front-back 3) |
| Heading, quarter turn left by hand on a table | gyro +91.5 deg, then no drift for 18 s |
| Wheel counter by hand | one count per turn, none doubled (6 counts while about 5 turns were made) |
| Floor drive, "D -30" | backwards, turned 1.6 deg; front sensor changed by about 31 cm, rover estimate 28 cm |
| Floor obstacle test, driving at a box | did NOT reach the 20 cm stop: slowed so much that it stood still 27 cm away with the motors humming. MIN_MOVE_PWM 110 added |
| Floor obstacle test again | works: stopped by itself, 18.5 cm from the box by its own sensor (1 run). The sensor sometimes jumped to a far reading for a moment (71 cm when really about 36): filter added (FAR_JUMP_CM). Then 3 of 3 runs stopped at 19-20 cm with no false jumps |
| Wi-Fi (2.4 GHz phone hotspot, USB still plugged in) | works: about 10 messages/s, longest gap 133-344 ms. Laptop goes silent (wheels in the air): motors stop after 0.5 s in normal driving, 1.6 s in a measured move |
| Running without USB (battery only) | FAILED 27 Dec: ESP32 light on, but the rover never appeared on Wi-Fi, also after EN. With USB plugged in it had been running for only 20 s and Wi-Fi worked at once. Cause found with the start-up diary (bootlog.h): 14 starts in a row ended in a low-voltage reset at the moment Wi-Fi was switched on. The 5 V from U1 (7805, C2 100 uF) dips. Lower Wi-Fi power and keeping that reset off during Wi-Fi start got it connected, but it restarted about 7.5 s after every start, when the reset came back on: the supply stays too low. Next: full charge, check U1 and the VIN jumper solder, then a 5 V 2 A buck converter. Voltage itself not measured |
| No laptop cable: ESP32 on a USB power bank, motors on the battery, commands over Wi-Fi | drives; longest gap while driving 171 ms, no restart. "D 30" went too far because the run before it (battery off by mistake) had used up the distance estimate; fixed in wheel_sensor.h (checked by calculation only). Next "D 30" after a fresh start: 4.0 s, turned 0.7 deg, about 25 cm by tape, rover estimate 28 cm |
| Turning right, display, LED | not tested |

| Part | ESP32 pins |
|---|---|
| Motors M1, M2 (left pair: forwards, backwards) | 16, 4 |
| Motors M3, M4 (right pair: forwards, backwards) | 2, 15 |
| Servos 1-4 (MG995): front left, rear left, rear right, front right | 19, 18, 5, 17 |
| HC-SR04 trigger, echo | 12, 13 |
| Hall sensor (1 magnet, on the rear left wheel) | 35 |
| Motion sensor SDA, SCL ("ADXL" on the PCB; the fitted chip has ID 0x74 = MPU6515, with a gyro) | 21, 22 |
| Display RS, E, D4, D5, D6, D7 | 32, 33, 25, 26, 27, 14 |
| LED: connection + camera sync (not on the PCB, add 220 ohm) | 23 |

| Move | High pins |
|---|---|
| Forward | M1, M3 |
| Backward | M2, M4 |
| Left | M2, M3 |
| Right | M1, M4 |

## Electrical warning
HC-SR04 echo, and the Hall output if its board pulls it up to 5 V, put 5 V on ESP32 inputs. The ESP32 datasheet
limits a pin to about 3.6 V. It may seem to work and fail later. A 1k/2k divider on each fixes it; no code change needed.

## What this hardware cannot do
- **Heading** comes from the gyro and drifts slowly. If the gyro is missing it is only estimated from the wheels, and
  a rover with one side 10 % slower turned about 45 degrees unnoticed over 3 m in simulation.
- **Return home** is not tested yet. Stay next to the rover when testing it.
- **Distance** is estimated between magnet pulses (one per 20 cm), so single short moves can be a few cm off.
- **Stuck detection** covers one wheel only and needs about 2-3 missed turns.
- **Orbit (`O`)** is refused: it needs different front and rear motor speeds.

## First tests, wheels off the ground
1. Upload, open Serial Monitor at 115200: expect `tilt sensor: MPU60xx/65xx OK` and `gyro: OK`.
2. `K 20 1`, `K 20 2`, `K 20 3`, `K 20 4`: servos FL, FR, RL, RR move one at a time. Wrong wheel: swap PIN_SERVO_xx.
   Wrong way (+ must turn the wheel's front LEFT): change SERVO_DIR_xx. Then try `K 45`, `K 90` and stop if a servo hums.
3. `M 100 100` (repeat it, it stops after 0.5 s): all wheels forwards. Wrong side: INVERT_LEFT / INVERT_RIGHT.
4. On the floor: `D 30` five times, then measure one. Drive 2 m straight and set LEFT_POWER / RIGHT_POWER.
5. `T 90`: measure the real turn.
