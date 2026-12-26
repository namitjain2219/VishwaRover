# 4-wheel drive + 4-wheel steering (chassis V2)

> **Hardware changed (26 Dec 2026).** Pins, motors, servos, wheel sensor and tilt sensor below are out of date where they differ from [wiring_dec2026.md](wiring_dec2026.md).

The rover now has **four identical wheel modules** at the corners of a 180 x 180 mm square.
Each module = 1 dual-shaft 100 RPM BO motor (3-12 V, plastic gears, via a DRV8833) + 1 MG90S steering servo + 1 LM393 slot encoder.
Expect about 0.15 m/s top speed on 65 mm wheels and slopes up to about 15 deg (the plastic motors are rated 0.35 kg-cm).
Full design, drawings, budget and shopping list: `03_Component Selection/Vishwa_Rover_Chassis_Design.html`.

## What it can do
| Move | Command | Keyboard (`python -m sensors.drive_keyboard`) |
|---|---|---|
| Forward / back | `M l r`, `D cm` | hold W / S, F / B = 30 cm |
| Spin on the spot (about the centre, under the cameras) | `T deg` (+ = left) | hold A / D, Z / C = 90 deg |
| Crab sideways / any direction, body keeps facing forwards | `V fwd side turn`, `C deg cm` (0 fwd, 90 left, -90 right) | hold J / K, N / M = 20 cm |
| Tight arc (front + rear wheels steer opposite ways) | `A radius_cm deg` | - |
| Orbit a point ahead, cameras keep facing it (3D scanning) | `O radius_cm deg` (+ deg = slides right) | O = 45 deg around 50 cm |
| Steering trim check (all wheels held at one angle) | `K deg`, `K` = off | T |

## How the firmware does it (`firmware/rover_esp32`)
* Everything above `motors.h` (keyboard, turns, measured moves, autonomy, return home, the explorer) still speaks
  **left / right** (`L`, `R`), plus an optional **side** part from a human. `motors.h` converts:
  `fwd = (L+R)/2`, `turn = (L-R)/2` (+ = right), and for each wheel at (x, y):
  `wx = fwd + turn*y/r`, `wy = side - turn*x/r` -> steering angle `atan2(wy, wx)`, speed `|(wx, wy)|`.
  Angles outside the servo's +-90 deg are flipped by 180 deg with the wheel driven backwards; the flip
  nearest to the current angle is chosen, so wheels never swing round needlessly.
* Servos move at most `STEER_SLEW_DEG` per tick (spreads current peaks on the 6 V UBEC). While any wheel is more than
  `STEER_HOLD_DEG` from its target the motors wait (+ `STEER_SETTLE_MS`), so tyres are never dragged sideways.
* `odometry.h` turns 4 encoder counts + 4 steering angles into a body move (dx, dy, dtheta) by least squares;
  the gyro still owns the heading. The accelerometer now gives roll / pitch / tilt.
* `MOTOR_MAX_PWM` is 255 (full duty): the DRV8833s run straight off the 2S battery (8.4 V full) and the BO motors
  are 3-12 V parts. If you ever fit 3-6 V TT motors instead, set it back to 180 (about 6 V).

## Safety (rough ground)
* **Tilt:** above `TILT_STOP_DEG` (25 deg) autonomy parks and asks for help; a human can still creep at
  `TILT_HUMAN_MAX_PWM` to drive back down. Clears below `TILT_CLEAR_DEG`.
* **Blind directions:** the HC-SR04 only looks forward. Sideways moves are human-only and capped at `CRAB_MAX_PWM`;
  autonomy never sends them. A measured crab with a forward component still stops for obstacles.
* **Stuck wheels:** the stall check now watches all 4 wheels.

## Telemetry (33 fields)
The old 25 fields are unchanged (older laptop code keeps working), then:
`roll, pitch, tiltAlarm, steerFL, steerFR, steerRL, steerRR, steerBusy`.
`outL` / `outR` now mean "the stronger wheel on that side" (both 0 = not moving, as `record_run.py` expects).
Log roll / pitch with every stop-and-shoot photo so maps can be levelled on slopes.

## Pins (proposal - confirm with Member 2 / 5)
| Signal | GPIO |
|---|---|
| Motor IN1/IN2 FL, FR, RL, RR | 25/26, 27/14, 32/33, 4/13 |
| Servos FL, FR, RL, RR | 5, 16, 17, 15 |
| Encoders FL, FR, RL, RR | 34, 35, 39, 23 |
| HC-SR04 TRIG / ECHO | 18 / 19 |
| MPU6050 SDA / SCL | 21 / 22 |
| Sync LED / battery monitor | 2 / 36 |

## Status
Compiles for the ESP32 (core 4.0.0) in all three variants (Wi-Fi, USB only, no encoders/gyro) with `-Wall -Wextra`
and no warnings. Laptop tests pass (25). **Not yet run on hardware.** First bench steps:
1. `K 0` and set the four trims; check `+` angles turn each wheel's front to the left.
2. Wheels off the ground: `M 120 120`, `V 0 100 0`, `T 90` - check every wheel's angle and direction (`INVERT_*`).
3. On the floor: 2 m straight, 5-turn spin, 1 m crab calibration (`docs/mapping_system.md` section 10a).
