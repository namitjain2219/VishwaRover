# Vishwa Rover: Architecture (V1, as of 11 Dec 2026)

> Diagrams in the deck: slides 7 (system), 9 (hardware connections), 10 (wireless cameras), 12 (mapping data flow), 15 (autonomy flowchart), 17 (software) and 22 (V1 vs V2).
> All rover renders are labelled *Proposed Conceptual Design — Subject to Hardware Integration*.

## 1. System
```
 Phone L ─┐  HTTP MJPEG over Wi-Fi (dashed = wireless)
 Phone R ─┼──────────────► LAPTOP (Python): capture → calibration → depth → mapping/trust → floor plan → navigator
          │                    │  commands (PT/PD/M/S/E/H…)   ▲ telemetry 33 fields @10 Hz
          │                    ▼  USB serial / Wi-Fi UDP 4210 │
          └────────────── ESP32 (C++ 50 Hz): safety · odometry · modes · breadcrumb return
                               │ PWM            ▲ GPIO / I²C
                     2× DRV8833 → 4 BO motors   HC-SR04 · MPU-6050 · 4× LM393
                     4× MG90S steering
```
- **V1 constraints:**
  - No onboard computer.
  - The laptop does all the 3D work.
  - The cameras are wireless.
  - Nothing is stored on the rover.
  - The ESP32 stays safe on its own if the laptop link is lost.

## 2. Power (from the components doc, 10 Dec)
- 2S 7.4 V 2500 mAh battery → 3 A fuse → switch → power bus.
- The bus feeds three things:
  - DRV8833 VM (motors)
  - XL4015 set to 6.0 V (servos)
  - UBEC 5 V (ESP32 VIN and HC-SR04)
- The ESP32 3.3 V output feeds the MPU-6050 and the LM393s.
- The phones run on their own batteries.

## 3. Signal pins (firmware `config.h`, every one marked PROPOSAL, not yet wired)

| Device | Interface | GPIO |
|---|---|---|
| DRV8833 motors FL/FR/RL/RR | PWM | 25/26 · 27/14 · 32/33 · 4/13 |
| MG90S servos FL/FR/RL/RR | PWM | 5 · 16 · 17 · 15 |
| LM393 encoders | GPIO in | 34 · 35 · 39 · 23 |
| HC-SR04 | GPIO | TRIG 18 · ECHO 19 (1k/2k divider) |
| MPU-6050 | I²C 0x68 | SDA 21 · SCL 22 |
| Sync LED | GPIO | 2 |
| Battery sense | ADC | 36 (20k/10k divider; disabled in firmware) |

## 4. Software modules
- **Laptop**, in `05_Software & Code/vishwa-rover-mapping/`:
  - `capture/`
  - `calibration/`
  - `depth/`
  - `mapping/`: build_map, trust, floorplan, navigator
  - `sensors/`: rover_link, auto_explore
  - `simworld/`
  - `common/`
  - `start.py`
  - `tests/`
- **Firmware**, in `firmware/rover_esp32/`:
  - `rover_esp32.ino`
  - `config.h`
  - `comms.h`
  - `net.h`
  - `autonomy.h`

## 5. Data flow, one stop
1. The rover stops and the laptop takes a left/right pair with timestamps.
2. Rectify, then compute depth with SGBM, CLAHE, the left/right check and the WLS filter.
3. Turn depth into a point cloud.
4. Estimate the pose: ORB visual odometry first, refined by capped ICP, with wheel odometry and the gyro as the prior.
5. Trust check: accept, downweight or reject the frame.
6. Look for a loop closure and, if found, optimise the pose graph.
7. Fuse into the TSDF to build the mesh, and update the 5 cm occupancy grid.
8. Find frontiers and pick a goal.
9. Plan with A*, simplify the path, then split it into `PT`/`PD` moves.
10. Send the moves to the ESP32 and read telemetry back.

## 6. Control priority
E-stop > ESP32 safety rules > human input > laptop autonomy > ESP32 breadcrumb return when the link is lost.

## 7. V1 vs V2 (V2 is a proposal)

| | V1 | V2 (proposed) |
|---|---|---|
| Compute | Laptop | Onboard computer (Jetson / Pi 5 class) |
| Cameras | 2 phones over Wi-Fi | Wired stereo pair with hardware sync |
| Mapping | Stop-and-go | Continuous |
| Range | Within laptop Wi-Fi | Fully onboard; Wi-Fi only for monitoring |
| Code | Python modules | Same modules, moved unchanged |
