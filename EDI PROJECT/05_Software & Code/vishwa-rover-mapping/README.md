# Vishwa Rover: software (Member 4: mapping, cameras, safety)

The laptop + ESP32 software that **drives the rover safely**, **takes stereo photos with the 2 Android phones (IP Webcam over Wi-Fi)**, **calibrates them**, and **builds the 3D map + floor plan**.

---

## 🚀 Start here: one menu for everything
**Double-click `START.bat`** (or run `python start.py`). You get a numbered menu:

```
ROVER (ESP32)      1 ultrasonic monitor   2 control station (drive + autonomy)   3 explore now
CAMERAS            4 live preview   5 LED sync test   6 record a mapping run
CALIBRATION        7 printable board   8 guided calibration photos   9 re-calibrate   10 health check
DEPTH + 3D MAP     11 depth tuner   12 build map   13 view map   14 measure in the map
PRACTICE           15 run all tests   16-19 simulated preview / sync test / mapping run / calibration
                   20 simulated 3D-room run (true answer known)   21 depth benchmark
NAVIGATION         22 route home on a finished map   23 route to the nearest frontier
FOLDERS            24 recordings   25 docs   26 settings
DASHBOARD          27 live dashboard (real rover)   28 live dashboard, SIMULATOR
```
Every item says what it needs: `[no hardware]`, `[ESP32]`, `[cameras]`. **Items 11–21 and 28 work right now with no hardware** (built-in simulator).

---

## 🗺️ Where is what
```
vishwa-rover-mapping/
├── START.bat / start.py   ← THE MENU (start here)
├── config.yaml            ← ALL settings (COM port, camera settings, calibration board, ...)
├── secrets_example.yaml   ← copy to secrets.yaml + add camera passwords (never uploaded)
│
├── firmware/rover_esp32/  ← ESP32 code (Arduino). Upload rover_esp32.ino. Pins in config.h
├── sensors/               ← laptop ↔ ESP32: control station, explorer, ultrasonic monitor
├── capture/               ← the 2 Wi-Fi cameras: reader, preview, LED sync test, mapping recorder, simulator
├── calibration/           ← board PDF, guided photos, calibration, health check, stereo_params.yml
├── depth/                 ← distance of every pixel from the two pictures (+ tuner, benchmark)
├── mapping/               ← the 3D map: our pipeline + RTAB-Map, floor plan, viewer, change detection
├── dashboard/             ← one web page: drive, both cameras, map, record, replay (+ simulator)
├── simworld/              ← fake 3D room + fake runs WITH the true answer (accuracy tests)
├── common/                ← shared helpers (config.yaml, pose maths)
├── tests/                 ← automated tests (python -m pytest)
└── docs/                  ← every explanation, in plain words (list below)
```
Big files (photos, recordings) go to **`D:\VishwaRover-data`** (C: is full), not into GitHub.

---

## 🙋 "I want to …"
| I want to … | Do this | Read |
|---|---|---|
| put the code on the ESP32 | Arduino IDE → open `firmware/rover_esp32/rover_esp32.ino` → board *ESP32 Dev Module* → Upload | [phase6_ultrasonic_safety.md](docs/phase6_ultrasonic_safety.md) |
| test the ultrasonic safety stop | menu **1** | [phase6_ultrasonic_safety.md](docs/phase6_ultrasonic_safety.md) |
| drive the rover / try autonomy | menu **2** (hold W/A/S/D, Y = arm autonomy) | [autonomy.md](docs/autonomy.md) |
| do all of it on one page | menu **27** (practise first: menu **28**) | [dashboard.md](docs/dashboard.md) |
| connect the two phone cameras | IP Webcam on both phones → put `http://<phone-ip>:8080/video` in `config.yaml → cameras.left_source / right_source`, then menu **4** | [phase4_capture.md](docs/phase4_capture.md) |
| measure the camera delays | menu **5** (cameras looking at the ESP32 LED) | [phase4_capture.md](docs/phase4_capture.md) |
| calibrate the cameras | menu **7** (print the board), then **8** | [phase5_calibration.md](docs/phase5_calibration.md) |
| check the calibration is still good | menu **10** (before every mapping session) | [phase5_calibration.md](docs/phase5_calibration.md) |
| record a run for mapping | menu **6** | [phase4_capture.md](docs/phase4_capture.md) |
| build the 3D map of a run | menu **12** (or `python -m mapping.build_map <run>`) | [phase8_mapping.md](docs/phase8_mapping.md) |
| measure a door in the map | menu **14** | [phase8_mapping.md](docs/phase8_mapping.md) |
| practise without any hardware | menu **15–21** | — |
| understand how the 3D map is made | — | [mapping_system.md](docs/mapping_system.md) |
| see what's done and what's next | — | [ROADMAP.md](docs/ROADMAP.md) |

---

## 📚 Docs: suggested reading order
**Start here:** [docs/Vishwa_Rover_Explained.pdf](docs/Vishwa_Rover_Explained.pdf): the whole project in one book, with pictures, how to use each part, and its code explained in plain words.

1. [mapping_system.md](docs/mapping_system.md): the big picture, how the 3D map works, what "training" means
2. [ROADMAP.md](docs/ROADMAP.md): every task, phase by phase, who does what
3. [phase6_ultrasonic_safety.md](docs/phase6_ultrasonic_safety.md): safety stop, wiring, ESP32 logic
4. [autonomy.md](docs/autonomy.md): the 15-second rule, explore, return home
5. [phase4_capture.md](docs/phase4_capture.md): cameras, timing, stop-and-shoot recording
6. [phase5_calibration.md](docs/phase5_calibration.md): calibration step by step
7. [dashboard.md](docs/dashboard.md): the live page, its safety rules, first test with the real rover

---

## 📊 Status
| Phase | What | Status |
|---|---|---|
| 6 | ESP32 safety stop, motors, autonomy, extras | ✅ code done + compiles · ⏳ hardware test |
| 4 | Camera capture | ✅ code done + tested in simulator · ✅ both phones stream to the laptop (10 Dec) · ⏳ sync test + recording on the rover |
| 5 | Stereo calibration | ✅ code done + tested on synthetic photos · ⏳ needs mounted cameras |
| 6 (depth) | Distance from the two pictures | ✅ code done + accuracy-tested in the simulated room · ⏳ real pairs |
| 7–8 | Point clouds, poses, trust filter, TSDF map, loop closure, floor plan, RTAB-Map | ✅ code done + tested (map 5.5 cm path error vs 13.8 cm wheels, simulated room) · ⏳ real runs |
| 9–11 | Wide obstacle view, frontiers, A* path → PT/PD moves (`mapping/navigator.py`), measuring tape, change detection | ✅ building blocks + route planner done (tested on synthetic grids) · ⏳ wiring into live autonomy |

Full tree: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

---

## ⚙️ First-time setup (each laptop, once)
```
pip install -r requirements.txt
```
- **COM port** of the ESP32 → `config.yaml → rover.serial_port` (Device Manager → Ports).
- **Camera passwords** → copy `secrets_example.yaml` to `secrets.yaml` and fill it in.
- **Wi-Fi for the ESP32** (optional) → copy `firmware/rover_esp32/secrets_example.h` to `secrets.h`.
- **RTAB-Map** (for mapping, later) → unzip to `D:\RTABMap`, or change `mapping.rtabmap_bin` in `config.yaml`.

Only one program can talk to the ESP32 at a time (one COM port), so close one tool before opening another.
