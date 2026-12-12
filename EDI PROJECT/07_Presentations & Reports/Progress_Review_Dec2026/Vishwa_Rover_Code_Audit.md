# Vishwa Rover: Code Audit

**Date:** 11 Dec 2026  ·  **Repo:** `namitjain2219/VishwaRover`, branch `member4-phases-6-14` (19 commits, latest `61dfbfa`)  ·  **Code folder:** `EDI PROJECT/05_Software & Code/vishwa-rover-mapping/`

## Rules used

- Code that exists is not counted as working.
- **Verified** means a run was observed: an automated test, a simulator run, or a hardware check written down in the project docs.
- **Implemented** means the code is written but has not been checked on real hardware or real data.
- No test results, wiring or achievements are invented.

## 1. Summary

| Area | Language | Lines | Tests | Status (11 Dec) |
|---|---|---|---|---|
| `firmware/rover_esp32/` | C++ (Arduino) | 1,412 | none | Compiles and is uploaded. Boot and telemetry checked on the board (9–10 Dec). Motors, servos and sensors are not wired, so no motion test. |
| `capture/` | Python | 1,597 | 14 | Both phones streamed to the laptop on 10 Dec. Sync test and 10-minute stability test still to do. |
| `calibration/` | Python | 1,173 | 11 | Checked on synthetic images only: 0.13 px chessboard, 0.33 px ChArUco. |
| `depth/` | Python | 429 | 8 | Checked in the simulator only: median error 0.62 % with the default recipe. |
| `mapping/` | Python | 1,763 + `navigator.py` | 12 + 6 | Checked in the simulator only. No real map yet. |
| `sensors/` | Python | 660 | covered through mapping/sim | Link code parses 7/20/25/33-field telemetry. The explorer is the ultrasonic spin-scan. |
| `simworld/` | Python | 280 | used by the tests | Working simulator: fake room, fake rover, ground truth. |
| `common/` | Python | 220 | used by the tests | Config loader and geometry helpers. |
| `start.py` | Python | — | — | Menu for every tool (26 items after this audit). |
| `dashboard/` | — | 0 | — | **Not started.** Planned for 21 Dec. |

**Test suite:** 51 of 51 passed on 11 Dec 2026, in 1056 s. The original 45 tests also passed before any change (188.9 s).

**Overall:** the code is clean and consistent, and its comments describe what it actually does. The 33-field telemetry format is the same in `comms.h` and `sensors/rover_link.py`. The biggest gaps are integration and hardware, not code quality.

## 2. Module by module

### firmware/rover_esp32 (C++, ESP32)
- **Why C++:** it needs a hard real-time 50 Hz loop on a microcontroller, and safety must keep running when the laptop fails.
- **Responsibility:** drive 4 BO motors through 2× DRV8833, and 4-wheel steering with 4× MG90S. It reads the HC-SR04, MPU-6050 and 4× LM393 sensors, keeps wheel odometry, applies safety rules, runs the modes (MANUAL, EXPLORE, RETURN_HOME, PARKED) and does breadcrumb return-home.
- **Inputs:** text commands over USB serial or Wi-Fi UDP port 4210: `M S T G X Y Z E R H P PT PG PD D V C A O K L Q`.
- **Outputs:** motor PWM, servo PWM, and 33 comma-separated telemetry fields at 10 Hz.
- **Safety logic:**

| Condition | Action |
|---|---|
| Obstacle under 20 cm | STOP |
| Obstacle under 45 cm | SLOW (5 cm hysteresis) |
| 3 missed sonar readings | FAULT |
| Tilt over 25° | Park autonomy |
| No command for 500 ms | Watchdog stop |
| Laptop link lost for 1.5 s | Stop |
| 15 s idle while armed (`Y1`) | Explore up to 10 m and 5 min, then return home |
| Human input | Always takes over |

- **Dependencies:** Arduino ESP32 core, built with arduino-cli.
- **Hardware assumptions:**
  - Pins in `config.h` are marked **PROPOSAL – confirm with M2/M5**.
  - `WHEELBASE` and `TRACK` (0.18 m) are design values.
  - `BATTERY_ENABLED 0`.
- **Status:** implemented. Only boot and telemetry are verified.
- **Recommendations:** after the motion tests, commit the measured wheel diameter and turn gains. Turn on battery sensing once the 20k/10k divider is fitted.

### capture/ (Python)
- **Files:** `camera.py` (threaded reader with a per-camera timestamp model), `stereo_pair.py`, `record_run.py` (stop-and-shoot recording), `sim.py` (fake cameras).
- **Inputs:** HTTP MJPEG from IP Webcam (`http://<phone-ip>:8080/video`). RTSP and USB also work.
- **Outputs:** timestamped left/right pairs and run folders.
- **Status:** streaming verified on 10 Dec. LED sync test (menu 5) still to do.
- **Recommendation:** reserve fixed DHCP addresses for both phones. Their IPs changed between networks.

### calibration/ (Python, OpenCV)
- Chessboard and ChArUco stereo calibration, rectification and a health check.
- **Synthetic results:**
  - fx error 0.2 %
  - baseline 150.0 mm
  - reprojection error 0.13 px
  - the health check flags a 0.34° bump as RECALIBRATE
- **Status:** implemented. Verified on synthetic images only.

### depth/stereo_depth.py (Python, OpenCV)
- Pipeline: rectified pair → CLAHE → SGBM → left/right check → WLS filter → texture mask → depth (Z = f·B/d).
- **Simulator results:**

| Recipe | Valid pixels | Median error | Time |
|---|---|---|---|
| Raw SGBM | 53 % | 0.68 % | 37 ms |
| + CLAHE | 53 % | 0.75 % | 30 ms |
| + left/right check + WLS (default) | 44 % | 0.62 % | 65 ms |

- **Changes made in this audit:** see the change log.

### mapping/ (Python, NumPy / SciPy / Open3D)
- **`build_map.py`:** depth to cloud, ORB visual odometry, capped ICP, trust filter, keyframe loop closure with a pose graph, then fusion with our own NumPy TSDF. The Open3D 0.20 TSDF returned empty, so it is not used.
- **`trust.py`:** accepts, downweights or rejects each frame.
- **`floorplan.py`:** 5 cm occupancy grid, frontiers, A* search.
- **`navigator.py` (new):** turns an A* path into firmware `PT`/`PD` moves.
- **Fresh simulator run, 11 Dec:**
  - 27 frames: 21 accepted, 6 downweighted, 0 rejected, 1 loop closure
  - 68,751 points and 312,788 triangles in 48.5 s
  - mean path error 5.5 cm, against 13.8 cm from wheels alone
- **Status:** implemented and verified in the simulator. No real-data map yet.
- **Recommendation (not changed):** `build_map` computes depth twice per frame, once for tracking and once for fusion. Caching it would save about 30–40 % of the time.

### sensors/ (Python)
- **`rover_link.py`:** serial or UDP link to the rover; parses telemetry.
- **`auto_explore.py`:** ultrasonic spin-scan explorer.
- **Status:** implemented. The live link was used for boot and telemetry only.
- **Gap:** map-based autonomy (frontier → A* → moves) is not yet part of the live loop. The navigator exists, but the dashboard that would run it does not.

### simworld/, common/, start.py
- **simworld/:** makes synthetic runs with ground truth.
- **common/config.py:** loads `config.yaml`.
- **start.py:** the menu; navigation items 22 and 23 were added in this audit.

## 3. Execution flow (planned V1 demo)
1. Phones stream video to the laptop.
2. The rover stops and the laptop takes a pair.
3. Depth, then a point cloud, then a pose update and the trust check.
4. The map is fused and the floor plan updated.
5. A goal is chosen: frontier or home.
6. A* plans a route and the navigator turns it into `PT`/`PD` commands.
7. The commands go to the ESP32 over UDP.
8. The ESP32 moves while applying its safety rules.
9. Telemetry comes back, and the loop repeats.

Steps 2–6 run in the simulator. The live loop (dashboard) and steps 7–8 on real hardware are **not yet done**.

## 4. Errors and stale items found
- Docs still described Tapo cameras, a TB6612 driver and TT motors. **Fixed.**
- The Member 4 Docs PDF gives the ultrasonic ECHO pin as GPIO 39; the firmware uses 19. The newer components doc agrees with the firmware. *The PDF was not edited.*
- `requirements.txt` had no pinned versions. Added `requirements-lock.txt`.
- `DepthSettings` passed in by a caller was changed in place, and the WLS filter was rebuilt on every frame. **Fixed.**
- A* had no closed set, so it re-expanded stale heap entries. **Fixed.**
- `config.yaml` has local uncommitted changes holding the phone IPs. **Left as is, on purpose.**

## 5. Assumptions not verified
- All GPIO assignments, the divider values, and the 0.18 m wheelbase and track.
- That the phones keep focus and exposure locked, and that stabilisation stays off.
- Wi-Fi range and latency in the test room.
- That the rover will weigh 2 kg or less, and that the battery lasts 30 minutes.
- Real depth accuracy with a phone baseline of about 16 cm.
