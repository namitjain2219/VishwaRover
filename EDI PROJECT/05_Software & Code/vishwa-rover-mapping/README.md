# Vishwa Rover: mapping & software (Member 4)

| Folder | What goes in it | Phase |
|---|---|---|
| `capture/` | 2 Wi-Fi cameras: reader, pairing, LED sync test, stop-and-shoot recorder, simulator | 4 |
| `calibration/` | printable board, guided capture, stereo calibration, health check, `stereo_params.yml` | 5 |
| `depth/` | disparity, depth, CLAHE, WLS | 3 |
| `mapping/` | point clouds, ICP, trust filter, map matching | 4, 5, 8 |
| `sensors/` | ESP32 link, ultrasonic monitor, keyboard drive | 6 |
| `firmware/rover_esp32/` | ESP32 Arduino code (motors + safety stop) | 6 |
| `common/` | shared helpers (config loader) | all |
| `data/` | recordings and logs (not shared on Git) | all |
| `results/` | maps, screenshots, result tables | 7, 9 |
| `docs/` | notes and logic explanations | all |

All settings are in **`config.yaml`**.

## First-time setup
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Phase 6 quick start
1. Arduino IDE → install "esp32 by Espressif" (Boards Manager) → board **ESP32 Dev Module**.
2. Open `firmware/rover_esp32/rover_esp32.ino` and upload. (Optional Wi-Fi: copy `secrets_example.h` to `secrets.h` and fill it in.)
3. Close the Arduino Serial Monitor (it blocks the port). Set `serial_port` in `config.yaml`.
4. Run from this folder (only one at a time, since they share the COM port):
   - `python -m sensors.ultrasonic_monitor` to see distance + safety state
   - `python -m sensors.drive_keyboard` is the control station: hold W/A/S/D to drive, Y to arm autonomy
   - `python -m sensors.auto_explore` is the same station, but it starts exploring at once

Firmware files are in `firmware/rover_esp32/` (start with `config.h`).

Full logic, wiring and test list: [docs/phase6_ultrasonic_safety.md](docs/phase6_ultrasonic_safety.md)
Autonomy (15-second rule, explore, return home): [docs/autonomy.md](docs/autonomy.md)
How 3D mapping works + training/calibration: [docs/mapping_system.md](docs/mapping_system.md)
Full task-wise roadmap: [docs/ROADMAP.md](docs/ROADMAP.md)
Phase 4 camera capture: [docs/phase4_capture.md](docs/phase4_capture.md)
Phase 5 stereo calibration: [docs/phase5_calibration.md](docs/phase5_calibration.md)

Tests (no hardware needed): `python -m pytest`
