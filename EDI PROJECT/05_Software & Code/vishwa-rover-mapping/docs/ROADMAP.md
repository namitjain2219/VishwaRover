# Vishwa Rover: complete task-wise roadmap

> **Hardware changed (26 Dec 2026).** Pins, motors, servos, wheel sensor and tilt sensor below are out of date where they differ from [wiring_dec2026.md](wiring_dec2026.md).

**Goal:** an accurate, precise, working rover that drives safely (by hand or by itself), sees with 2 Wi-Fi cameras, and builds a correct 3D map + floor plan of a room, with numbers that prove the accuracy.

**Locked decisions:** ESP32 drives only · laptop does all heavy work · cameras = 2 Android phones running IP Webcam, HTTP video over Wi-Fi (decided 10 Dec 2026; replaces the Tapo C120 plan in Phase 4.1 below) · 4WD + 4-wheel steering, 2× DRV8833 · budget < ₹10,000 · no onboard computer.

**How to read this:** phases run in order, but the **3 tracks** run in parallel:
- **Track A, rover & motion** (now): hardware, ESP32, safety, autonomy, motion calibration
- **Track B, cameras & depth** (when the cameras arrive, but code can start earlier)
- **Track C, mapping & product**: point clouds, pose, map, dashboard, innovations, validation

Each task has: **What** · **Steps** · **Who** (M1–M5; M4 = you) · **Needs** · **Done when** · ⏱ rough time.
Status: ✅ done · 🟡 code written, untested · ⬜ not started.

**Git rule:** after every task, commit + push (see the end of this file).

---

## Phase 0: Foundations
| # | Task | Status |
|---|---|---|
| 0.1 | Project folder + structure | ✅ |
| 0.2 | Python libraries installed (`requirements.txt`) | ✅ |
| 0.3 | Arduino CLI + ESP32 core 4.0.0 installed (on D:) | ✅ |
| 0.4 | Firmware compiles | ✅ |
| 0.5 | Code on GitHub (`member4-safety-autonomy` branch) | ✅ (merge the PR) |
| 0.6 | Camera passwords → `secrets.yaml` (git-ignored) | ✅ |

**0.6 Camera secrets file.** What: keep RTSP usernames/passwords out of GitHub. Steps: create `secrets.yaml` (ignored) + `secrets_example.yaml` (uploaded) → `config.py` merges them. Who: M4. Done when: `git status` never shows real passwords. ⏱ 30 min.

---

## Phase 1: Hardware bring-up (Track A, whole team)

**1.1 Pin map sign-off.** What: one table of every wire. Steps: M4 prints `config.h` pins → M2 confirms motor driver, ultrasonic, battery pins → M5 confirms encoders (34, 35) and MPU6050 (21, 22) → write the final table in the repo README. Who: M2, M5, M4. Done when: all agree, no pin used twice, no boot pins (0, 2*, 12, 15) misused. ⏱ 1 h. (*GPIO 2 = on-board LED, OK as an output.)

**1.2 Power check.** What: make sure nothing browns out. Steps: measure the 2S pack (7.4–8.4 V) → 5 V UBEC (logic) and 6 V UBEC (motors) under load → common ground everywhere → check the camera power supply plan with M3. Who: M2. Done when: the ESP32 never resets when the motors start at full speed. ⏱ 2 h.

**1.3 Sensor wiring.** Steps: HC-SR04 ECHO through a 1k/2k divider → LM393 encoders powered from **3.3 V** (or level-shifted) → MPU6050 on 3.3 V, SDA 21 / SCL 22 → optional battery divider 20k/10k to GPIO 36. Who: M5 (+M4 for the ultrasonic). Done when: a multimeter shows no pin above 3.3 V. ⏱ 2 h.

**1.4 First flash.** Steps: Arduino IDE/CLI → board *ESP32 Dev Module* → upload → Serial Monitor at 115200 shows `ready`, `gyro: OK`, `encoders: ON`. Who: M4. Done when: telemetry `T,...` lines stream. ⏱ 30 min.

**1.5 Physical measurements.** Steps: wheel diameter (calipers or tape over 10 turns ÷ 10π), left-right wheel centre distance, encoder slots → put them in `config.h`. Who: M1. Done when: the numbers are in `config.h` and committed. ⏱ 30 min.

**1.6 Mount check.** Steps: HC-SR04 at the front centre, 10–15 cm high, facing straight. MPU6050 flat, near the centre, foam-taped against vibration. Camera bar rigid (no wobble). Who: M1. Done when: shaking the rover doesn't move any sensor. ⏱ 1 h.

---

## Phase 2: Safety + motion testing (Track A) · all 🟡 code ready
Follow `docs/phase6_ultrasonic_safety.md` §8 and `docs/autonomy.md` §7.

| # | Test | Done when |
|---|---|---|
| 2.1 | Ultrasonic bench (`ultrasonic_monitor`): states switch at 45/20/25 cm | 5/5 correct |
| 2.2 | Accuracy at 20/50/100/150 cm | error ≤ 2 cm |
| 2.3 | Unplug ECHO → FAULT | within 0.3 s |
| 2.4 | Wheels in the air: W + hand → slow → stop; S still reverses | ✓ |
| 2.5 | Watchdog: close the program / pull USB → stop | within 0.5 s |
| 2.6 | E-stop latch, R release | ✓ |
| 2.7 | On the floor: stop distance from a wall at 3 speeds × 5 runs | always ≥ 10 cm gap |
| 2.8 | Stuck: hold a wheel → `STUCK!`, motors rest 1 s | ✓ |
| 2.9 | Battery reading vs multimeter (if fitted) | ± 0.1 V |
| 2.10 | Wi-Fi mode (`transport: udp`) works like USB; RSSI shown | ✓ |
Who: M4 + M5 (testing lead). ⏱ 1–2 days. Output: test table for the report.

---

## Phase 3: Motion calibration = "training" the rover (Track A)
See `docs/mapping_system.md` §10a.

| # | Task | Steps | Done when |
|---|---|---|---|
| 3.1 | Distance calibration | `D 200` on a tape 3× → adjust `WHEEL_DIAMETER_M` | reports 2.00 m ± 2 cm |
| 3.2 | Gyro sign + bias | turn left by hand → heading increases; leave still 1 min → drift < 1° | ✓ |
| 3.3 | Minimum PWM | raise until it just moves → set `TURN_MIN_PWM`, `DRIVE_MIN_PWM` | turns/moves never stall |
| 3.4 | Turn accuracy | `T 90` ×5 each way, measure → tune `TURN_KP` / `TURN_TOL_DEG` | ± 3° |
| 3.5 | Straight drive | `D 100` ×5, measure sideways drift → tune `HEADING_KP` | ≤ 3 cm sideways per metre |
| 3.6 | Odometry square test | drive a 2 × 2 m square (`D 200`, `T 90` ×4) | end gap ≤ 3% of 8 m (24 cm) |
| 3.7 | Return-home test | drive 5–10 m by hand, arm, pull Wi-Fi → it comes home | ≤ 30 cm from start, 5 runs |
| 3.8 | Explorer test (spin-scan) | 3 × 3 m test course, 5 runs | no collisions, covers ≥ 60% |
Who: M4 + M5. ⏱ 2–3 days. Output: final numbers committed in `config.h`, plus a results table.

---

## Phase 4: Camera capture (Track B) · 🟡 code for 4.2–4.5 written + simulation-tested (see `docs/phase4_capture.md`), hardware tests pending

**4.1 Camera setup.** Who: M3. Steps: Tapo app → create a camera account → enable RTSP → fixed IP for each camera on the router (DHCP reservation) → note `stream1` (high quality) and `stream2` (low quality) URLs → put them in `secrets.yaml`. Done when: VLC plays both streams. ⏱ 1 h.

**4.2 `capture/camera.py`: threaded reader.** Who: M4. What: each camera runs in its own thread, always keeping only the **newest** frame plus its laptop timestamp, with auto-reconnect if the stream drops. Done when: 10 min without freezing; FPS printed. ⏱ 3 h.

**4.3 `capture/stereo_pair.py`: pairing.** What: give "the left + right frames closest in time" and their time gap. Done when: pairs are returned with a gap number. ⏱ 2 h.

**4.4 Delay + sync measurement (LED test).** What: `capture/sync_test.py` sends `L 5`, records both streams, finds the LED blink frames, and prints the camera delay and left-right sync error. Uses `RoverLink.sync_clock()` to align the clocks. Done when: you know the delay (ms) and sync error (ms) of each stream. ⏱ 4 h.

**4.5 Stop-and-shoot recorder.** What: `capture/record_run.py` runs the loop: `D 30` → wait for stop → wait 0.3 s → grab a pair taken **after** the stop → save `left_####.png`, `right_####.png`, `poses.csv` (x, y, heading, time, ultrasonic), `telemetry.csv`. A turn plan (e.g. `T 30` every 4 steps) gives side views. Done when: a 20-stop run saves cleanly to `data/run_<date>_<place>/`. ⏱ 1 day.

**4.6 Mount the cameras on the bar.** Who: M1 + M3. Steps: rigid, parallel, same height, 10–20 cm apart, both level, cables strain-relieved. Done when: the baseline is measured and the mount can't twist. ⏱ 2 h.

**Before the cameras arrive:** develop 4.2–4.5 with the laptop webcam or a video file (`left_source: 0`). Develop depth code with a free stereo sample image pair (e.g. a Middlebury pair, a few MB) when you have Wi-Fi.

---

## Phase 5: Stereo calibration (Track B) · 🟡 code for 5.1–5.5 written + tested on synthetic photos (see `docs/phase5_calibration.md`), real calibration pending

**5.1 Checkerboard.** Who: M3. Steps: print a 9×6 inner-corner board, 25 mm squares, glued **flat** on hard board → measure a square with a ruler. ⏱ 30 min.

**5.2 `calibration/capture_pairs.py`.** Who: M4. What: live view that auto-saves a pair when **both** cameras see the board (keep the board still, rover still). Aim for 30 pairs: near, far, tilted, all corners of the image. ⏱ 3 h.

**5.3 `calibration/calibrate.py`.** Steps: find corners → mono calibration for each camera → stereo calibration (baseline, rotation) → rectification maps → save `stereo_params.yml` + a report (reprojection error, baseline). Done when: error < 0.5 px **and** the computed baseline ≈ the tape-measured one (± 3 mm). ⏱ 4 h.

**5.4 `calibration/check_rectify.py`.** What: shows the rectified pair with horizontal lines. Done when: the same features sit on the same line (± 1 px). ⏱ 1 h.

**5.5 Recalibration routine.** What: a 5-min check (photograph the board once, compare). Done when: the team knows when to redo it (after any bump). ⏱ 1 h.

---

## Phase 6: Depth (Track B) · 🟡 6.1–6.3, 6.5 written + accuracy-tested on the simulated room (`depth/`, see `docs/phase8_mapping.md`); 6.4 benchmark tool ready

**6.1 `depth/stereo_depth.py`.** What: rectify → SGBM → disparity → depth in metres. ⏱ 4 h.

**6.2 `depth/tune_sgbm.py`: slider tool.** What: OpenCV sliders for block size, number of disparities, uniqueness, speckle settings, on saved pairs. Save the best values to `config.yaml`. ⏱ 3 h.

**6.3 Filters.** Steps: CLAHE (same on both, clipLimit 2.0, tile 8×8) → left-right check → WLS filter (`opencv-contrib`) → speckle removal → range limit 0.3–4 m. ⏱ 4 h.

**6.4 Accuracy test.** Steps: box at 1.0 / 1.5 / 2.0 / 3.0 m (tape), 5 pairs each, for **A** raw / **B** CLAHE / **C** CLAHE + WLS. Record error %, valid %, time per frame. Done when: the best version is chosen by the numbers (target ≤ 2% at ≤ 3 m). ⏱ 1 day.

**6.5 Ultrasonic cross-check.** What: project the ultrasonic beam into the image, compare with stereo depth there, and log the difference per frame (used by the trust filter + innovations). Done when: the difference is logged in each run. ⏱ 3 h.

---

## Phase 7: Point clouds (Track C) · 🟡 done in simulation (`mapping/cloud.py`, `mapping/view_map.py`)

**7.1 `mapping/cloud.py`.** What: depth + colour → Open3D point cloud, with range limits, voxel down-sampling (1–2 cm) and outlier removal. ⏱ 3 h.
**7.2 Viewer.** What: open one frame's cloud and check that the room shape looks right. Done when: a box looks like a box, a wall is flat. ⏱ 1 h.

---

## Phase 8: Pose + map building (Track C), the core · 🟡 all of 8.R1–8.R3 and 8.1–8.10 written + tested on a simulated run; real runs pending

> **Decision (26 Nov): build BOTH engines, then pick.** Path R (RTAB-Map) comes first, to get a working, proven map fast. Path O (our own Open3D pipeline, 8.1–8.8) comes second. Both read the **same run folders** from `record_run.py`. On the Phase 13 test course we measure both (room size, wall straightness, drift, time) and keep the more accurate one. Our own parts (stop-and-shoot, trust filter, floor plan, measuring, trust colours) are used with whichever engine wins.

### Path R: RTAB-Map (do first). RTAB-Map 0.24.2 is installed at `D:\RTABMap`
**8.R1 Export a run in KITTI format.** RTAB-Map's command-line tool `rtabmap-kitti_dataset` reads this standard stereo layout. What: `mapping/rtabmap_export.py <run>` → `image_0/` + `image_1/` (rectified left/right, from the Phase 5 calibration; `--color` uses `image_2/` + `image_3/`), `calib.txt` (rectified projection matrices P0/P1 = focal length, centre, baseline), `times.txt` (capture times). The rover's wheel/gyro poses go alongside for comparison. The **trust-filter pre-filter** drops blurry / not-still / pose-moved pairs first. Done when: a simulated run exports and RTAB-Map accepts it. ⏱ 1 day.
**8.R2 Run RTAB-Map from our code.** What: `D:\RTABMap\bin\rtabmap-kitti_dataset.exe --output <out> --color <export>` does its own stereo depth, visual odometry and loop closure → `rtabmap.db`. Done when: a recorded room gives a map with no doubled walls. ⏱ 1 day.
**8.R3 Get the results back.** What: `rtabmap-export.exe --cloud --mesh --poses rtabmap.db` → `.ply` + poses → our floor plan (8.7), measuring tool and trust colours run on it. `RTABMap.exe` / `rtabmap-databaseViewer.exe` let you inspect a map by hand. ⏱ 4 h.
**8.R4 Tune.** What: RTAB-Map settings (feature type, stereo matching, loop-closure strictness) using recorded runs. Save the chosen settings file in the repo. ⏱ 1 day.

### Path O: our own Open3D pipeline (second)
**8.1 Data loader.** What: read a saved run (frames + poses + telemetry) and match each frame with the rover pose at the same time (clock-synced). ⏱ 2 h.

**8.2 Wheel/gyro pose → camera pose.** What: add the fixed offset from the rover centre to the camera (measure it: forward, up, sideways). ⏱ 2 h.

**8.3 Visual odometry (ORB).** What: match features between frames → movement estimate. Done when: on a straight 2 m run it agrees with the tape ± 5%. ⏱ 1 day.

**8.4 ICP refinement.** What: Open3D point-to-plane ICP, starting from the wheel/gyro (or VO) guess. Log fitness and RMSE. ⏱ 4 h.

**8.5 Trust filter v1.** What: score each frame (ICP fitness/RMSE, wheel-vs-ICP agreement, valid depth %, blur, ultrasonic agreement, taken-after-stop) → accept / down-weight / reject. Thresholds in `config.yaml`. Done when: on a run with known bad frames, they get rejected. ⏱ 1 day.

**8.6 TSDF fusion → 3D map.** What: Open3D `ScalableTSDFVolume`, 1–2 cm voxels, weight = trust → mesh + point cloud `.ply`. ⏱ 4 h.

**8.7 Occupancy grid → floor plan.** What: top-view 5 cm grid (free / blocked / unknown) → PNG with a scale bar. ⏱ 4 h.

**8.8 Loop closure + pose graph.** What: keyframes every 0.5 m → detect revisits → Open3D pose-graph optimisation → rebuild the map. Done when: one lap of a room shows **no doubled walls**. ⏱ 2 days.

**8.9 Head-to-head comparison.** What: run Path R and Path O on the same 5 recordings of the test course, then compare room size error, wall straightness, drift (start vs end) and processing time. Keep the winner as the default, and write the comparison table for the report. ⏱ 1 day.

**8.10 One-command pipeline.** What: `python -m mapping.build_map <run folder> --engine rtabmap|open3d` → all outputs in `results/run_xxx/`. ⏱ 3 h.

---

## Phase 9: Camera-based navigation (Track A+C)

**9.1 Wide obstacle view.** What: depth image → "blocked" columns over the whole camera width → explorer uses this instead of the slow spin-scan. Ultrasonic stays as the last safety layer. ⏱ 1 day.
**9.2 Frontier exploration.** What: the explorer drives to the nearest free-unknown edge on the occupancy grid; the map is complete when no frontiers are left. ⏱ 2 days.
**9.3 Map-based return home.** What: A* path on the grid instead of breadcrumbs (breadcrumbs stay as the backup when the link is lost). ⏱ 1 day.
**9.4 Click-to-go (stretch).** What: click on the floor plan → the rover drives there. ⏱ 1 day.

---

## Phase 10: Dashboard + black box (Track C)
**10.1 Live dashboard.** 🟡 Built, works in the simulator, readings, STOP and one phone checked with the real rover (27 Dec), driving from the page not yet. One page on the laptop (menu 27, simulator 28): both cameras, depth, drive + STOP, autonomy, live position, record, build, 2D/3D map with trust colours, measuring. How it works + first hardware test: [dashboard.md](dashboard.md).
**10.2 Black box.** 🟡 Every recorded run is saved (4.5) and can be replayed on the same page: both pictures, position, events. Only recorded runs; free driving is not recorded.
Laptop and projector only (decided Dec 2026): no phone view for the judges.

---

## Phase 11: Map matching + change detection (Track C)
**11.1** Map the same room twice → global registration + ICP to line up the maps. ⏱ 4 h.
**11.2** Colour the points that changed (> 5 cm) red → "what moved" image. ⏱ 3 h.

---

## Phase 12: Innovations (pick with the team, after Phase 8 works)
| # | Innovation | Needs | ⏱ |
|---|---|---|---|
| 12.1 | Trust-coloured map (green/yellow/red) | 8.5 | 2 h |
| 12.2 | Measuring tape in the map | 8.6 | 3 h |
| 12.3 | ArUco home marker, so return home is precise | 4.x | 4 h |
| 12.4 | Three-way depth (stereo + Depth Anything + ultrasonic) | 6.x, ~100 MB model | 2 days |
| 12.5 | Self-learning trust model (scikit-learn) | 10+ recorded runs | 2 days |
| 12.6 | Self-calibration (row-drift check + auto-correct) | 5.x | 2 days |
| 12.7 | "Ask your map" (CLIP) or photoreal twin (Gaussian splatting on Colab) | Phase 8 | 2–3 days |
| 12.8 | Glass/invisible obstacle marking (ultrasonic yes, stereo no) | 6.5 | 4 h |
| 12.9 | Auto mission report (PDF) | 8.10 | 1 day |

---

## Phase 13: Validation: prove it's accurate (whole team)
**13.1 Test course.** 3 × 3 m, 3 boxes of known size, one plain wall, one glass/mirror, tape marks. Photograph it and measure everything (the ground truth).
**13.2 Run matrix.** 5 runs × (bright / dim light) × (manual / autonomous), all recorded.
**13.3 Metrics table.**

| Metric | Target |
|---|---|
| Depth error 1–3 m | ≤ 2% |
| Room dimension error | ≤ 3–5 cm |
| Wall straightness | ≤ 2 cm / 3 m |
| Odometry drift | ≤ 3% |
| Return-home error | ≤ 30 cm (≤ 5 cm with ArUco) |
| Safety stop gap | ≥ 10 cm, 100% of runs |
| Map coverage (auto) | ≥ 80% of the course |
| Processing time | ≤ 2 s / frame |

**13.4 Fix + repeat.** Anything below target → find the cause in the recordings → tune → re-run.

---

## Phase 14: Report + demo
**14.1** Report sections: problem, design, block diagram, algorithms (copy from the docs), calibration, results tables, limits, future work.
**14.2** Demo script (5 min): safety stop live → manual drive → arm → autonomy explores → pull Wi-Fi → comes home → show 3D map + floor plan + measurement checked with a tape → change detection.
**14.3** Backup: a recorded video + saved maps, in case the live demo fails.
**14.4** Rehearse 3 times with the whole team.

---

## Suggested timeline (adjust to your deadline)
| Week | Track A (rover) | Track B (cameras) | Track C (mapping) |
|---|---|---|---|
| 1 | 1.1–1.6 bring-up | 0.6, 4.2–4.3 with webcam | 7.1 on sample stereo pair |
| 2 | 2.x safety tests | 4.1, 4.6 cameras arrive + mount | 6.1–6.2 on sample pair |
| 3 | 3.x motion calibration | 4.4 sync test, 5.x calibration | 6.3 filters |
| 4 | 3.6–3.8 | 4.5 recorder | 6.4–6.5 depth tests |
| 5 | (support) | first recorded runs | 8.1–8.4 pose |
| 6 | | | 8.5–8.7 trust + map |
| 7 | 9.1 wide view | | 8.8 loop closure, 8.10 |
| 8 | 9.2–9.3 | | 10.x dashboard |
| 9 | | | 11.x + 12.1–12.3 |
| 10–11 | | | 12.x chosen innovations |
| 12 | 13.x validation (all) | | |
| 13 | 14.x report + demo | | |

## Biggest risks
| Risk | Effect | Plan |
|---|---|---|
| Wi-Fi cameras out of sync | Wrong depth while moving | Stop-and-shoot (built), LED sync test (built) |
| Camera bar flexes | Calibration breaks | Rigid mount (1.6, 4.6), recalibration check (5.5), self-calibration (12.6) |
| Odometry drift | Map bends, return home misses | Gyro + ICP + loop closure, ArUco home |
| Blank walls | Depth holes | Leave unknown, three-way depth (12.4) |
| Low laptop speed | Slow map | Live = low-res, final = offline re-processing |
| Cameras' power on the rover | Cameras switch off | Plan the supply with M3 + M2 early (1.2) |
| C: drive nearly full | Installs fail | Tools on D:, keep `data/` recordings on D: |

## After every task: push to GitHub
In `Desktop\VishwaRover-repo`:
```
git add .
git commit -m "what you finished, e.g. 'Phase 5.3: stereo calibration script'"
git push
```
