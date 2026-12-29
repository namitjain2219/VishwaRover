# Vishwa Rover: Body, Hardware and Procurement Guide

**Owner:** ____________________ (body, outer body, all hardware connections, component procurement)
**Project:** Vishwa Rover, EDI Group 04
**Last updated:** 9 Dec 2026 (no 3D printing: MDF + aluminium)
**Source files this guide follows:**
- `03_Component Selection/Vishwa_Rover_Components_List_V3.xlsx` (the shopping list, with links)
- `03_Component Selection/Vishwa_Rover_Chassis_Design.html` (drawings, power budget, design checks)
- `05_Software & Code/vishwa-rover-mapping/firmware/rover_esp32/config.h` (pin map the firmware already uses)

If anything here disagrees with the spreadsheet, the spreadsheet's price/link wins and this guide's wiring wins. Tell the software owner (Member 4) before you change any pin.

---

## 1. Your job in one paragraph

You build the physical rover: buy every part, build the frame (lower deck, upper deck, 4 steering wheel modules, rocking rear axle, camera bar), build the outer body/cover, and do all the wiring (power, motors, servos, sensors). You hand over a rover that powers on safely, passes the bring-up tests in section 8, and comes with the measurements in section 9. The software team writes the code; you make sure every wire goes where `config.h` says.

### Locked team decisions (do not change without the whole team)

| Decision | What it means for you |
|---|---|
| Budget **under ₹10,000**, cameras included, laptop excluded | V3 list totals ≈ ₹9,599 with the Tapo cameras; with borrowed phones instead it is ≈ ₹6,200 + 2 phone clamps. Still ask before buying anything not on the list. |
| **4-wheel drive + 4-wheel steering** (Option B) | 4 BO motors + 4 MG90S servos, one of each per wheel. |
| **ESP32 only** drives the rover; all heavy processing on the laptop | No Raspberry Pi / onboard computer. |
| **Cameras = 2 Android phones** (IP Webcam app, video over Wi-Fi), decided 10 Dec 2026 | No Tapo cameras, no USB webcams, no ESP32-CAM. The phones run on their own batteries: no camera wiring on the rover. |
| Body must **not be metal around the cameras/ESP32** | Metal blocks Wi-Fi. Decks and housings are MDF; aluminium only for the forks, rear beam and camera bar, all away from the ESP32 and the camera antennas. |

---

## 2. Procurement plan

Order in this sequence so the long-lead items arrive first. Prices are from 4–6 Dec 2026 listings; **check the live page before paying** and tell the team if anything changed by more than ₹50.

| Order | Shop | Items (V3 list #) | Approx. total |
|---|---|---|---|
| 1 | **Robu.in** | Battery, charger, 4 × MG90S, ESP32, 5 V UBEC, 4 × BO motor, XL4015 buck, MPU6050, 4 × LM393, 2 × DRV8833, 4 × 65 mm wheels, HC-SR04, brass standoffs (#1–13) | ₹4,224 |
| 2 | **Rajiv Electronics** | 4–5 encoder discs, resistor box, 2 × 1000 µF, 6 × 0.1 µF (#14–17) | ₹156 |
| 3 | **Local mobile shop** | 2 × rigid phone clamp with a screw mount (replaces the Tapo C110 #18 and the boost parts #19–20, which are no longer bought). Phones are borrowed. | ≈ ₹400–800 |
| 4 | **Local electronics shop** | Jumpers, 22/18 AWG wire, heat-shrink, headers, screw terminals, perfboard, fuse holder + 3 A fuses, rocker switch, zip ties, spiral wrap (#21–34) | ₹485 |
| 5 | **Hardware / plywood shop** | 6 mm MDF sheet (decks + module parts), aluminium angle 20 × 20 × 2 (camera bar) and 25 × 25 × 3 (forks), 20 × 3 aluminium strip (rear beam), 623ZZ + 625ZZ bearings, M5 pivot set, M3 bolts/nuts/nylocks/washers, nylon standoffs, BO motor clamps (#35–47) | ≈ ₹900 |
| 6 | **Local carpenter / hardware shop** | Cut the MDF to the 1:1 drawings (decks, 4 servo housings, 2 risers, pivot block); forks and rear beam cut from aluminium with a hacksaw. **No 3D printing** (#48–52) | ≈ ₹100–200 |
| 7 | Local / print shop | Velcro strap, foam tape, printed checkerboard on rigid board (#53–55) | ₹180 |

### Procurement rules
1. **Keep every bill/screenshot** in `03_Component Selection/Receipts/` and add the real price to a "Paid" column in the V3 sheet.
2. **Free-delivery thresholds:** combine into as few orders as possible (Robu in one go).
3. **Check before ordering:**
   - Phone clamps: try them on the actual phones (without cases) in the shop; they must grip without wobbling.
   - Brass standoffs (#13) went out of stock once; buy when available.
   - Bearings: buy locally if possible, Amazon packs otherwise.
4. **On arrival, test immediately** (section 8, step 1) so a dead part can be returned inside the return window.
5. Buy **1 spare** encoder disc and keep the **2 spare fuses**.

### Tools to borrow (do not buy)
Soldering iron + solder + flux, multimeter, hacksaw + flat file, drill with 3 mm and 5 mm bits, screwdrivers, 2.5/3 mm hex keys, pliers, wire stripper, heat gun, hot glue gun, jigsaw or coping saw, 10 mm and 16 mm (or step) drill bits for the bearings.

---

## 3. The body: key dimensions

| Thing | Value | Why it matters |
|---|---|---|
| Wheel layout | Corners of a **180 × 180 mm** square (wheelbase = track) | Spin-on-the-spot sets every wheel to exactly 45°. Firmware assumes this. |
| Wheels | 65 mm rubber, on BO motors | Firmware `WHEEL_DIAMETER_M 0.065` |
| Steering circle per wheel | ≈ **70 mm radius** below the deck | Nothing (wires, beam, battery) may sit inside these circles below the deck. |
| Deck height | ≈ **135 mm** (servo stands vertically above its wheel) | Gives ≈ 95 mm belly clearance. |
| Decks | 2 × 6 mm MDF (4–6 mm plywood is lighter), cut locally to a 1:1 drawing **only as big as needed** (a full 300 × 300 mm piece of 6 mm MDF weighs ≈ 0.4 kg), edges sealed | Lower deck: battery, power, drivers. Upper deck: ESP32, IMU, camera post. |
| Deck spacing | M3 × 40 mm brass standoffs | |
| Rear axle | Rocking beam on an **M5 × 40 bolt through 2 × 625ZZ** bearings, running fore-aft | Keeps all 4 tyres on uneven ground (≈ 15 mm). |
| Wheel pivot | **M3 bolt + 623ZZ bearing** per module, steering axis through the tyre centre | The bolt carries the weight; the 9 g servo only turns the wheel. |
| Camera post | 60 mm aluminium angle at the **exact centre** of the rover, 2 diagonal struts | Centre = the point the rover spins about; struts stop phone shake. |
| Camera bar | 20 × 20 × 2 mm aluminium angle, ≈ **two phone lengths + 1 cm** (≈ 33–35 cm; measure the phones) | Holds 2 phones in landscape, side by side, lenses 15–17 cm apart. Buy 1 m of angle instead of 0.5 m. |
| Lens height | ≈ 235–250 mm above floor, tilted ≈ 10° down | |
| Centre of gravity | ≈ 111 mm high | Tips only past ≈ 39°; firmware tilt-stops at 25°. Keep the battery **low and central**. |
| Total mass target | **≤ 2 kg** with the phones (original estimate 1.2 kg, before the MDF body) | Flat floors are fine at any likely weight; ramp limit ≈ 15° at 1.2 kg, ≈ 7° at 2 kg. Keep it light; weigh it. |

### One wheel module (build 4 identical)
```
        deck
   ┌──────────────┐
   │ MDF          │  ← servo housing (MG90S stands vertically, fixed by its tabs)
   │ housing      │
   └──────┬───────┘
          │  M3 bolt + 623ZZ bearing  (carries the load)
   ┌──────┴───────┐
   │    fork      │  ← 25×25×3 aluminium angle: BO motor in a steel clamp + LM393
   │ [BO motor]───┼──( 65 mm wheel )   encoder disc on the motor's 2nd shaft
   └──────────────┘
   steering axis passes through the centre of the tyre
```

### Outer body (cover)
The outer body is yours to design, within these rules:
- **Material:** MDF, card or thin plywood for the demo shell. **No metal** around the ESP32 or phones (Wi-Fi).
- **Never cover:** the two phone camera lenses, the HC-SR04 front "eyes", the sync LED facing the cameras, or the ArUco tag on top.
- **Keep reachable without tools:** the rear power switch, the fuse, the battery (Velcro), the ESP32 USB port (for flashing).
- **Ventilation:** leave slots over the DRV8833s and the XL4015 (they get warm).
- **Clearance:** the cover must not reach below the deck into the 70 mm steering circles.
- **Weight:** aim for ≤ 100 g.
- Lock-nuts (nylock) on every joint that vibrates. Bolt the IMU firmly to the frame; **no foam tape under the MPU6050** (it would add wobble to the gyro).

### Drawings still to be made (your deliverable)
No 3D printing. Make **1:1 dimensioned drawings** (printed at 100 % and stuck on the material as cutting templates) for: MDF servo housing (23 × 12.5 mm cut-out, tab holes ≈ 27.8 mm apart), aluminium-angle steering fork (BO motor clamp + LM393 + 623ZZ pivot), MDF front riser, aluminium-strip rear rocking beam, MDF rear pivot block (2 × 625ZZ), lower and upper decks, outer cover. Save them in `04_Design & Architecture/Drawings/`. Seal every MDF edge with paint or varnish (MDF swells when damp).

---

## 4. Power system

```
 2S Li-ion 7.4 V (8.4 V full), with BMS
        │
   [3 A fuse]  ← right after the battery
        │
   [rocker switch, rear of lower deck]
        │
        ├── 1000 µF cap ── GND   (at the drivers)
        │
        ├──► DRV8833 #1 VM  ──► FL + FR motors
        ├──► DRV8833 #2 VM  ──► RL + RR motors
        │
        ├──► XL4015 buck, SET TO 6.0 V ──► 4 × MG90S servo power (+ 1000 µF cap)
        │
        ├──► 5 V UBEC ──► ESP32 VIN, HC-SR04 VCC   (phones: own batteries, not wired)
        │
        └──► 20 k ─┬─ 10 k ── GND     (battery monitor → GPIO 36)
                   └──► ESP32 GPIO 36

 ALL grounds joined: battery −, both drivers, XL4015, UBEC, ESP32, servos, sensors.
```

### Power rules
1. **Set the XL4015 to 6.0 V with the multimeter BEFORE plugging in any servo.** A buck left at a high setting will kill all four servos.
2. Check the 5 V UBEC output with the multimeter before connecting the ESP32.
3. **Common ground everywhere.** Most "it twitches randomly" bugs are a missing ground.
4. Capacitors: 1000 µF across the battery near the drivers, 1000 µF across the 6 V servo rail, 0.1 µF across each motor's terminals (solder on the motor), 0.1 µF at each DRV8833 VM.
5. Use **18 AWG** for battery → fuse → switch → drivers/regulators. 22 AWG / jumpers for signals.
6. DRV8833 VM max is 10.8 V; our battery maxes at 8.4 V, so it's safe. If your DRV8833 board has an **SLP / EEP / nSLEEP** pin, tie it **high** (to 3.3 V) or the driver stays asleep.
7. Charge only with the 8.4 V 2S charger. Never leave it charging unattended.
8. Power budget ≈ 8–9 W total → ≈ 2 hours on the 2500 mAh pack.
9. The XL4015 needs some headroom above 6 V. Below ≈ 7.0 V battery, check the servo rail is still near 6 V; if it sags, recharge.

---

## 5. Pin map (already in the firmware; do not change without telling Member 4)

| Signal | ESP32 GPIO | Notes |
|---|---|---|
| FL motor IN1 / IN2 | 25 / 26 | DRV8833 #1, channel A |
| FR motor IN1 / IN2 | 27 / 14 | DRV8833 #1, channel B |
| RL motor IN1 / IN2 | 32 / 33 | DRV8833 #2, channel A |
| RR motor IN1 / IN2 | 4 / 13 | DRV8833 #2, channel B |
| Servo FL / FR / RL / RR (signal) | 5 / 16 / 17 / 15 | Power from the 6 V rail, **not** from the ESP32. GPIO 5 & 15 are boot pins: a single twitch at power-on is normal. |
| Encoder FL / FR / RL / RR (LM393 D0) | 34 / 35 / 39 / 23 | Power the LM393 boards from **3.3 V**. 34/35/39 are input-only (fine). |
| HC-SR04 TRIG | 18 | Direct. |
| HC-SR04 ECHO | 19 | **Through a divider: ECHO → 1 k → GPIO 19, GPIO 19 → 2 k → GND** (2 k = two 1 k in series). 5 V straight in damages the ESP32. HC-SR04 VCC = 5 V. |
| MPU6050 SDA / SCL | 21 / 22 | VCC 3.3 V. Mount flat, firmly, near the centre. |
| Sync LED | 2 | Add a bright LED (+ ~220 Ω) facing the cameras. |
| Status LED | 12 | GPIO 12 → 220 Ω → LED +, LED − → **GND** (never to 3.3 V: GPIO 12 must be low at power-on). Steady = laptop connected, blinking = not connected. Place it where people see it but the phones do not. |
| Battery monitor | 36 | Divider: 20 k (two 10 k) from battery+ to pin, 10 k from pin to GND. |

Every usable pin is now used. If you need another signal, ask before using anything.

### Wiring rules
- **Steering loop:** every wire going to a wheel module (motor, encoder) needs a **loose loop for ±90° of steering**, zip-tied to the fork. Test by turning each wheel by hand fully left and right.
- Route wires **above the deck** or along the deck edges, away from the 70 mm steering circles.
- Use spiral wrap for the bundles, heat-shrink on every solder joint, hot glue as strain relief on connectors.
- Build a **perfboard power board** on the lower deck: fuse in, screw terminals out, the bulk caps, the two dividers (ECHO and battery).
- Label both ends of every wire with tape (FL, FR, RL, RR, 6 V, 5 V, BAT).
- Socket the ESP32 in female headers so it can be swapped.

---

## 6. Cameras (mechanical + power side)

The cameras are **two Android phones** running IP Webcam (decided 10 Dec 2026). No Tapo cameras.
- Take the phones out of their cases. Clamp both on the bar in **landscape, the same way round** (both lenses at the same end), **level with each other, lenses pointing the same way**, tilted ≈ 10° down. Lens-to-lens spacing then ≈ one phone length, **15–17 cm** (allowed 10–20 cm).
- Clamp them **rigidly** (screw-mount clamps bolted to the bar, lock-nuts). **If either phone moves or is removed after calibration, stereo calibration must be redone** (about an hour).
- Nothing (bar, clamp jaws, cables, the rover body) may appear in either picture.
- Measure and record the **lens-centre to lens-centre distance** (the baseline) with a ruler (section 9).
- Power: none from the rover. Charge both phones fully before each session.
- Phone settings (Tejal): same Wi-Fi as the laptop, 1920 × 1080, main 1× lens, focus + exposure + white balance locked, stabilisation and HDR off.

---

## 7. Build order

1. **Receive and test parts** (section 8, step 1). Return anything dead.
2. **Draw, cut and drill** the housings, risers and pivot block (MDF, cut at a local shop), the forks (aluminium angle) and the rear beam (aluminium strip). Cut the MDF decks at the same shop. Make one trial fork from scrap first.
3. **Assemble the 4 wheel modules** on the bench (motor + wheel + encoder disc + LM393 in the fork; bearing + bolt into the housing; servo in the housing). **Centre each servo (90°) before fitting the horn**, so the wheel points straight ahead.
4. **Lower deck:** front modules on risers, rear modules on the rocking beam + pivot block. Check the rear beam rocks freely and all 4 wheels steer ±90° without hitting anything.
5. **Power board:** fuse, switch, caps, regulators. Set XL4015 to 6.0 V. Check 5 V UBEC. **No ESP32 or servos connected yet.**
6. **Upper deck** on standoffs: ESP32 (in headers), MPU6050, battery monitor wires.
7. **Signal wiring** per section 5, one wheel at a time, testing as you go.
8. **Camera post, struts and bar**, then the two phone clamps.
9. **Outer body/cover.**
10. **Final bring-up** (section 8) with Member 4 present.

---

## 8. Bring-up tests (do these in order, write the results down)

| # | Test | Pass when |
|---|---|---|
| 1 | Each part on arrival: motor on a 5 V supply spins; servo sweeps with a tester or ESP32; ESP32 flashes the blink sketch; HC-SR04 reads a distance; MPU6050 found at I²C address 0x68 | All work |
| 2 | Power board, **nothing connected**: battery → fuse → switch → rails | 6.0 V (±0.1) on servo rail, 5.0 V on 5 V rail, battery voltage on driver VM |
| 3 | Short check with multimeter (continuity) between each rail and GND, power OFF | No short anywhere |
| 4 | ESP32 on 5 V rail, flash the rover firmware | Telemetry appears on the laptop |
| 5 | Measure **one motor's stall current** (hold the wheel briefly) | Under ≈ 1.2 A (DRV8833 limit per channel) |
| 6 | Each motor forward/backward from the laptop | Correct wheel, correct direction (else set `INVERT_xx`) |
| 7 | Each servo to 0°, +45°, −45° | Correct wheel, correct way (else `SERVO_DIR_xx`), straight at 0° (else `TRIM_xx`) |
| 8 | Each encoder: turn the wheel by hand one revolution | Count = number of disc slots (firmware expects 20) |
| 9 | HC-SR04: hand at 15 cm / 50 cm / 1 m | Distances read within ≈ 2 cm |
| 10 | MPU6050: tilt the rover left, right, nose up | Roll/pitch change sign correctly; turning left makes heading go up (else `GYRO_SIGN -1`) |
| 11 | Battery monitor (if fitted) | Matches the multimeter within 0.1 V |
| 12 | Drive on the floor: forward, spin, crab | Rover moves smoothly, no wheel drags, wires don't snag at ±90° |
| 13 | Ultrasonic safety stop: drive slowly at a wall | Stops before 20 cm |
| 14 | 30-minute run | Nothing loose or hot (touch-test the drivers and XL4015) |

---

## 9. Measurements to hand to the software team

Fill this in and send it to Member 4; it goes straight into `config.h` and `config.yaml`.

| Measurement | Firmware/config name | Value |
|---|---|---|
| Front axle to rear axle, wheel centres (mm) | `WHEELBASE_M` | |
| Left to right wheel centres (mm) | `TRACK_WIDTH_M` | |
| Wheel diameter, measured (mm) | `WHEEL_DIAMETER_M` | |
| Slots in encoder disc | `ENC_PULSES_PER_REV` | |
| Motors that spin backwards | `INVERT_FL/FR/RL/RR` | |
| Servos that turn the wrong way | `SERVO_DIR_FL/FR/RL/RR` | |
| Servo trim to point straight (°) | `TRIM_FL/FR/RL/RR` | |
| Camera baseline, lens to lens (mm) | `measured_baseline_mm` | |
| Lens height above floor (mm) | camera `height_m` | |
| Camera tilt down (°) | camera `pitch_deg` | |
| HC-SR04 height above floor (mm) | ultrasonic `height_m` | |
| MPU6050 upside down? | `ACCEL_Z_SIGN` | |
| All-up mass (g) | (report) | |
| Motor stall current (A) | (report) | |

---

## 10. Safety checklist

- [ ] 3 A fuse fitted right after the battery
- [ ] Rear power switch cuts everything
- [ ] XL4015 measured at 6.0 V before servos were connected
- [ ] HC-SR04 ECHO goes through the 1 k / 2 k divider
- [ ] No bare wire ends; heat-shrink on all joints
- [ ] Battery strapped low and central; never charged unattended
- [ ] Wheels lifted off the table for the first motor tests
- [ ] Rover never left powered and unattended (autonomy starts after 15 s with no human command once armed)

---

## 11. Known risks

| Risk | What to do |
|---|---|
| A borrowed phone has to go back | Agree with the owners that the phones stay for the whole project (to 30 Dec); a swapped phone means recalibrating. |
| BO motors are plastic-gear; ramp limit ≈ 15° at 1.2 kg, ≈ 7° at 2 kg | Fine for stop-and-shoot mapping. Metal 1:90 TT motors (₹159–399 each) are the upgrade if budget allows. |
| Servo current peaks | Firmware already staggers steering; keep the 1000 µF cap on the 6 V rail. |
| Frame cost | MDF + aluminium + clamps + shop cutting ≈ ₹650, replacing the ₹400 of 3D prints and the separate deck sheets in the V3 list; net change is small. |
| Wires snagging during steering | Loose loops + spiral wrap; test ±90° on every wheel before the first drive. |
| Phones shifting on bumps | Short post, struts, rigid clamps, lock-nuts. Re-check alignment after every rough test. |

---

## 12. Your deliverables (tick when done)

- [ ] All parts ordered; receipts saved; "Paid" column filled in the V3 sheet
- [ ] 1:1 drawings / templates in `04_Design & Architecture/Drawings/`
- [ ] Frame and 4 steering modules built
- [ ] Power board built and measured
- [ ] Full wiring per section 5, labelled
- [ ] Camera bar and both phone clamps mounted rigidly
- [ ] Outer body/cover fitted
- [ ] Bring-up tests 1–14 passed (results written down)
- [ ] Section 9 measurements sent to Member 4
- [ ] Photos of the build (each stage) in `06_Progress Documentation/` for the report

**Questions about pins, firmware or anything software:** ask Member 4 before changing anything.
