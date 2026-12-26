# Autonomy: the 15-second rule, explore, return home

> **Hardware changed (26 Dec 2026).** Pins, motors, servos, wheel sensor and tilt sensor below are out of date where they differ from [wiring_dec2026.md](wiring_dec2026.md).

**Rule decided by the team:** if no human command arrives for **15 s**, the rover acts on its own. It **explores within 10 m** of its start, or **returns to the start**. Whenever a human sends a command again, the rover **follows the human immediately**.

## 1. Who controls the rover (priority, top wins)
```
1. EMERGENCY STOP  (E)                      - everything stops, autonomy disarmed
2. SAFETY LAYER    (ESP32, always)          - ultrasonic stop/slow, stuck pause, watchdog, ramp
3. HUMAN           (M / S / T from keys)    - instantly takes control from any mode
4. LAPTOP EXPLORER (P / PT, EXPLORE mode)   - only when no human for 15 s and laptop connected
5. ESP32 RETURN-HOME                        - only when the laptop is gone, or exploring is over
```
The safety layer sits *under* levels 3–5. Nobody, not even a human, can drive forward into an obstacle.

## 2. Modes (on the ESP32)
```
                    any human key (M/S/T) ─────────────────────────────┐
                                                                       ▼
 ┌────────┐ 15 s no human + laptop OK  ┌─────────┐               ┌─────────┐
 │ MANUAL │ ─────────────────────────► │ EXPLORE │               │ MANUAL  │
 └────────┘                            └─────────┘               └─────────┘
     │ 15 s no human + link LOST          │ link lost / > 10 m /
     │                                    │ > 5 min / explorer done (PG)
     ▼                                    ▼
 ┌─────────────┐  reached home  ┌────────┐
 │ RETURN_HOME │ ─────────────► │ PARKED │  waits for a human
 └─────────────┘  or gave up    └────────┘  (needHelp = true if it gave up)
```

| Mode | Who drives | Leaves when |
|---|---|---|
| MANUAL | human (M/S/T) | armed and 15 s with no human → EXPLORE (laptop OK) or RETURN_HOME (link lost) |
| EXPLORE | laptop explorer (P/PT) | human key → MANUAL · link lost, > 10 m, > 5 min, or "PG" → RETURN_HOME |
| RETURN_HOME | ESP32 itself | human key → MANUAL · home reached → PARKED · 4 failed detours → PARKED + needHelp |
| PARKED | nobody | human key → MANUAL |

**Two kinds of "silence" (the key trick):**
- When the human is idle, the laptop still sends `H` (heartbeat) 10×/s. The ESP32 knows the laptop is there, so it **explores** (and the laptop can map).
- If even `H` stops for 1.5 s, the **link is lost**. Exploring without the laptop is useless (no mapping), so after the 15 s the rover **comes home**, which usually also brings it back into Wi-Fi range.

**Arming:** the 15-second rule only works after a human sends `Y1` (key **Y**, or `arm_on_start: true` in `config.yaml`). The ESP32 boots **disarmed**, so a rover that was just switched on never drives off by itself. Quitting the control station normally sends `Y0` (disarm). A **crash or Wi-Fi loss** leaves it armed, which is exactly when return-home is wanted.

## 3. Algorithms

### 3a. Mode manager (ESP32, every 20 ms)
```
if E-stop: motors 0
MANUAL:
   drive = human command if newer than 0.5 s, else 0      (watchdog)
   if armed and no human command for 15 s:
        if link lost      → RETURN_HOME
        elif sensor OK    → EXPLORE
EXPLORE:
   if link lost or home distance > 10 m or 5 min passed → RETURN_HOME
   drive = explorer command if newer than 0.5 s, else 0
RETURN_HOME: follow breadcrumbs (3c)
PARKED: motors 0
→ then driveMotors(): speed cap 140 (when not MANUAL) → safety → stuck pause → ramp
```

### 3b. Position tracking (ESP32, every 20 ms)
```
pulses since last tick → distance per wheel = pulses × π × wheel diameter / 20
   (LM393 can't tell direction → use the sign of the motor command)
heading change = gyro Z rate × dt      (gyro is far better than wheels on a skid-steer)
   (no gyro → (right − left) / track width)
x += distance × cos(heading),   y += distance × sin(heading)
gyro bias: measured for ~1 s at power-on (KEEP STILL), re-learned whenever parked > 1 s
```

### 3c. Breadcrumb trail + return home
```
RECORD (all modes except RETURN_HOME):
   every 0.5 m driven → save (x, y)
   back within 0.4 m of an older crumb → delete the loop in between (shorter way home)
   back near home → clear the trail
   300 crumbs full → keep every 2nd one

FOLLOW the trail backwards:
   target = newest crumb (or home when none left)
   reached (< 0.25 m) → pop it, next target;  no crumbs + at home → PARKED
   facing more than 25° away → spin towards it
   else drive at 140 with steering = 2 × angle error
   blocked (STOP/FAULT/stuck) → WAIT 3 s (a person may walk past)
      still blocked → DETOUR: back 20 cm → turn +45° / −45° / +90° / −90° → forward 50 cm → aim again
      more than 4 detours for one crumb → PARKED + needHelp
```

### 3d. Turn by X degrees (`T 90`, `PT -30`)
```
target = heading + X
every 20 ms: error = target − heading (shortest way)
   spin PWM = clamp(3 × |error|, 95, 140), direction = sign(error)
   |error| < 3° for 0.1 s → done
   longer than 6 s → give up, turnFailed (probably stuck)
```

### 3e. Stuck detection (needs encoders)
```
a wheel pushed with PWM ≥ 90 but no encoder pulse for 0.8 s → STUCK
→ motors rest 1 s (protects motors + battery), telemetry stuck = 1
→ explorer backs up and re-scans; return-home treats it as "blocked"
```

### 3f. Spin-scan explorer (laptop, `sensors/auto_explore.py`, 10×/s)
```
FORWARD at 120 → mark 0.5 m grid cells as visited
   STOP / stuck → BACKUP 0.8 s → SCAN
   near the 10 m edge and heading outward → SCAN
   straight for 8 s → SCAN (look for new areas)
SCAN: 12 × (turn 30°, wait 0.3 s, read distance)
CHOOSE: for each direction
   score = 0.4 × free distance (up to 2 m) + 0.6 × share of NEW cells along it − 0.6 if it leaves the circle
   all blocked → done;   3 scans in a row with no new cells → done
FACE the best direction → FORWARD
done or 5 min → send "PG" → ESP32 returns home
```

## 4. Taking control back
- Holding W/A/S/D sends `M` → instant MANUAL (within 20 ms).
- **Any other key** while the rover is autonomous first sends `S` (stop + MANUAL), then does its own job. The exceptions are X (explore) and G (go home), which are requests *for* autonomy.
- Releasing a drive key stops the rover after 0.7 s (hold-to-drive). The 15 s countdown then starts, shown on screen as *"autonomy in 12.3 s"*.
- **Reconnecting** (Wi-Fi comes back) does not take control by itself. The rover keeps going home until a human presses a key.

## 5. Messages (full list in `firmware/rover_esp32/comms.h`)
| From | Command | Meaning |
|---|---|---|
| human | `M l r` · `S` · `T deg` | drive · stop · turn by degrees (all take control back) |
| human | `G` · `X` · `Y1`/`Y0` · `Z` | go home · explore now · arm/disarm · set home here |
| human | `E` · `R` | emergency stop (also disarms) · release |
| laptop | `H` | heartbeat: alive, human idle |
| explorer | `P l r` · `PT deg` · `PG` | drive · turn · finished, go home (ignored outside EXPLORE) |
| explorer | `PD cm` | drive straight by distance (ignored outside EXPLORE) |
| human/tool | `D cm` · `L n` · `Q id` | drive straight exactly cm · blink sync LED n times (replies `B,ms`) · time sync (replies `q,id,ms`) |

Telemetry, 10×/s:
`T,ms,dist,state,outL,outR,estop,mode,x,y,heading,homeDist,armed,autoIn_s,turning,stuck,crumbs,gyroOk,needHelp,homeStep,rssi,battV,battLow,driving,moveFailed`

Extra autonomy rules: while exploring, **Wi-Fi weaker than -80 dBm for 3 s** or **battery critical (< 6.4 V for 5 s)** → return home. A critical battery also blocks new exploring.

## 6. Honest limits (put these in the report)
- **Drift:** encoders + gyro drift by about 2–5% of the distance driven. After 50 m of exploring, "home" can be off by 1–2 m. The trail-following and loop-cutting keep the return path short, which helps. Later fix: recognise the start spot with the camera (e.g. a printed ArUco marker) or use the laptop map.
- **One forward sensor:** obstacles at the side are not seen while turning. The cameras' depth will fix this.
- **Detours are simple** (try 45°/90° left/right). They're fine for chairs and boxes, but they can't escape a long U-shaped trap. Then it parks and asks for help.
- **Needs Member 5's encoders + MPU6050.** Without encoders there is no position, so no return home (it parks with needHelp instead). Without the gyro, turns use the wheels (less accurate on skid-steer).

## 7. Test plan (wheels in the air first, then on the floor)
1. Boot, Serial Monitor shows `gyro: OK`, `encoders: ON`. Spin the wheels by hand → x/y change.
2. `T 90` / `T -90` (keys Z/C) on the floor → measure the real angle 5 times.
3. Hold a wheel while driving → `STUCK!` within about 1 s, motors pause.
4. Press **Y** (armed), wait 15 s without keys → mode **EXPLORE**, explorer status updates.
5. Press any key during EXPLORE → **MANUAL** at once.
6. Drive 3 m away manually, arm, then pull the USB/Wi-Fi → after 15 s **HOME** → it comes back. Measure the error at the end.
7. Put a box on the trail while it returns → WAIT, then DETOUR, then it continues.
8. Box it in completely → **PARKED + needHelp** after 4 detours.
