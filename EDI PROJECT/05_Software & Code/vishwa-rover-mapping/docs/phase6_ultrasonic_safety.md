# Phase 6: Ultrasonic safety stop + ESP32 rover movement

Owner: Member 4. Work with Member 2 (ESP32, motor drivers, power) and Member 5 (level shifting, testing).

> **Update (Dec 2026):** the chassis is now 4WD + 4-wheel steering with **2× DRV8833** drivers, 4 BO motors and 4 MG90S servos. The TB6612FNG pins and wiring below are the older 2WD design; the current pins are in `firmware/rover_esp32/config.h` (ultrasonic TRIG 18, ECHO 19 via 1k/2k, unchanged) and `06_Progress Documentation/Vishwa_Rover_Wiring_Reference.pdf`.

## 1. Big picture: who does what

```
 LAPTOP (brain)                              ESP32 (reflexes)                  HARDWARE
 ----------------                            -------------------               ----------
 drive_keyboard.py  --"M 150 150" 10x/s-->   1. read command                   
 (later: mapping /                           2. read HC-SR04 (every 60 ms) <-- HC-SR04
  auto-navigation)                           3. decide safety state            
                                             4. limit forward speed            
 ultrasonic_monitor <-- "T,...,STOP,..." --  5. drive motors (50x/s)  ------>  TB6612FNG -> 2 motors
                       10x/s telemetry       6. send status back
```

**Main rule:** the laptop only *asks* for motion. The **ESP32 makes the final decision**, so the rover stops even when Wi-Fi drops or the laptop hangs.

## 2. Wiring

| HC-SR04 pin | Goes to |
|---|---|
| VCC | 5 V (logic UBEC) |
| GND | common GND (ESP32, UBECs, TB6612 all share ground) |
| TRIG | ESP32 GPIO 18 |
| ECHO | **voltage divider** → ESP32 GPIO 19 |

Voltage divider (ECHO outputs 5 V; the ESP32 only takes 3.3 V):
```
ECHO ──[ 1 kΩ ]──┬── GPIO 19
                 │
              [ 2 kΩ ]
                 │
                GND          → 5 V × 2/(1+2) = 3.3 V
```
(Member 5's level shifter can replace the divider.)

TB6612FNG pins (proposal, so confirm with Member 2): PWMA 25, AIN1 26, AIN2 27, PWMB 33, BIN1 32, BIN2 14, STBY 13, VM = 6 V motor UBEC, VCC = 3.3 V.
Mount the sensor at the front centre, facing straight ahead, about 10–15 cm above the floor so it doesn't "see" the ground.

## 3. How a distance is measured
1. ESP32 sends a 10 µs pulse on TRIG.
2. Sensor sends out sound and holds ECHO high until the echo comes back.
3. ECHO high time ÷ 58 = distance in cm (sound goes there and back).
4. The ESP32 uses an **interrupt** to note when ECHO goes up and down, so it **never sits waiting**. Motors keep updating.
5. One ping every **60 ms** (about 16 per second). Faster pings can catch old echoes.

### Cleaning the readings
- **Median of the last 3** readings: one random wrong value (e.g. 3 cm or 400 cm) gets ignored.
- Echo longer than 25 ms means nothing in front, recorded as 400 cm (safe).
- **No echo at all** for 3 pings in a row means the sensor is probably unplugged, so the state becomes **FAULT**.

## 4. Safety states

| State | Distance | Forward | Reverse / turning |
|---|---|---|---|
| CLEAR | > 45 cm | full speed | allowed |
| SLOW  | 20–45 cm | reduced: 35% at 20 cm, rising to 100% at 45 cm | allowed |
| STOP  | < 20 cm | **blocked** | allowed (so you can back out) |
| FAULT | sensor not answering | **blocked** | allowed |

- **Hysteresis:** after a STOP, forward is allowed again only beyond 25 cm (20 + 5). Without this, the rover would jitter stop/go/stop right at 20 cm.
- **Fail-safe start:** the rover boots in FAULT and stays there until the first good reading.

## 5. How motor commands are handled (every 20 ms)
1. Take the laptop's last command (left, right), each -255…255.
2. **Watchdog:** no command for 500 ms, or emergency stop latched, means target = 0, 0.
3. Split the command into a **forward part** = (L+R)/2 and a **turn part** = (L−R)/2.
4. If the forward part is positive, multiply it by the safety factor (1.0 / 0.35–1.0 / 0).
5. Recombine: L = forward + turn, R = forward − turn.
6. **Ramp:** speeding up is limited to +15 PWM per tick (0→255 in about 0.35 s, which protects gears and the battery). **Slowing and stopping happen instantly.**
7. Write to TB6612FNG. Speed 0 uses "short brake" (IN1 = IN2 = HIGH) so it stops fast instead of rolling.

Example: the laptop says `M 200 200` while the obstacle is at 30 cm (SLOW, factor ≈ 0.61) → the motors get ≈ 122 each. At 18 cm → 0, 0. Then `M -150 -150` (reverse) → allowed.

## 6. Messages
> Updated: autonomy added more commands and telemetry fields (turn, explore, go home, arm, heartbeat). See [autonomy.md](autonomy.md). The basic ones below are unchanged. One change: `drive_keyboard.py` is now **hold-to-drive**.

Laptop → ESP32 (text, one per line, same over USB and Wi-Fi UDP port 4210):

| Command | Meaning |
|---|---|
| `M <left> <right>` | drive, e.g. `M 150 150`. Must repeat ≥ 3×/s (laptop sends 10×/s) |
| `S` | normal stop |
| `E` | emergency stop, latched |
| `R` | release emergency stop |

ESP32 → laptop, 10×/s: `T,<ms>,<distance_cm>,<state>,<outLeft>,<outRight>,<estop>`
e.g. `T,15320,32.4,SLOW,98,98,0`. Member 5 can add IMU/encoder fields at the end.

## 7. Reaction time (for the report)
Worst case ≈ ping 60 ms + median delay about 60–120 ms + control tick 20 ms ≈ **0.2 s**.
At 0.3 m/s the rover moves about 6 cm in that time, so it stops at about 14 cm or more. If the rover is faster, raise `STOP_CM`.
HC-SR04 limits: soft things (cloth, foam) and surfaces at a sharp angle may not echo well. Note this as a limitation.

## 8. Test checklist (do in order)
- [ ] **Bench, sensor only (no motors):** flash the ESP32, run `python -m sensors.ultrasonic_monitor`, move a hand. The distance changes and the states switch at 45 / 20 / 25 cm.
- [ ] **Accuracy:** box at 20, 50, 100, 150 cm (tape measure), `--true-cm 50` etc. Error should be under 2 cm.
- [ ] **Fault:** unplug ECHO. The state becomes FAULT within about 0.2 s.
- [ ] **Wheels in the air:** run `python -m sensors.drive_keyboard`, press W, put a hand in front. Wheels slow, then stop. Press S (back), and they spin.
- [ ] **Watchdog:** while driving, close the script (or pull USB/Wi-Fi). Wheels stop within 0.5 s.
- [ ] **Emergency stop:** E stops and stays stopped. R releases.
- [ ] **On the floor:** drive slowly at a wall from 1 m and measure the stopping distance 5 times. Repeat at a higher speed.
- [ ] Record results in a table for the report.

## 9. Raspberry Pi later?
Nothing here changes. The safety logic stays on the ESP32. On a Pi, set `transport: serial` and `serial_port: /dev/ttyUSB0` in `config.yaml`.
