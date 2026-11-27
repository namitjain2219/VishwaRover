# 05_Software & Code

This directory is designated for all firmware and software codebase modules for the **Vishwa Rover** project.

> ## 👉 The working code is in [`vishwa-rover-mapping/`](vishwa-rover-mapping/)
> Open its [README](vishwa-rover-mapping/README.md) for a "where is what" guide, or double-click **`vishwa-rover-mapping/START.bat`** for a menu of every tool (drive the rover, cameras, calibration, simulator).
>
> How the planned structure below maps to the real folders:
> | Planned | Real folder |
> |---|---|
> | `esp32_firmware/` (motor control, IMU, Wi-Fi telemetry) | `vishwa-rover-mapping/firmware/rover_esp32/` |
> | `vision_and_slam/camera_stream/` | `vishwa-rover-mapping/capture/` + `calibration/` |
> | `vision_and_slam/mapping/`, `trust_filter/` | `vishwa-rover-mapping/mapping/` (Phase 8, next) |
> | `tests_and_simulation/` | `vishwa-rover-mapping/tests/` + `capture/sim.py` + `calibration/synthetic.py` |
>
> *Note: the original plan said stereo **webcams**; the team later decided on 2× Tapo C120 **Wi-Fi** cameras (RTSP), and that's what the code uses.*

---

*(Original plan, kept for reference:)*

## Planned Software Structure

`
05_Software & Code/
├── esp32_firmware/         # Arduino / ESP-IDF C++ code for ESP32-WROOM-32
│   ├── motor_control/      # Differential drive PWM & encoder reading
│   ├── sensor_acquisition/ # MPU6050 IMU I2C interface & filtering
│   └── wifi_telemetry/     # WebSockets / UDP communication with ground laptop
├── vision_and_slam/        # Python modules running on ground workstation / laptop
│   ├── camera_stream/      # Stereo webcam capture & calibration
│   ├── feature_matching/   # SIFT / ORB feature extraction & cross-view matching
│   ├── mapping/            # 2D occupancy grid & 3D point cloud generation
│   └── trust_filter/       # Self-checked trust evaluation for visual pose updates
└── tests_and_simulation/   # Synthetic test scripts & bench-testing harnesses
`

## Hardware Interfaces & Stack
- **Microcontroller:** ESP32-WROOM-32 (Motor control, wheel odometry, IMU sensor fusion)
- **Host Processing:** Python 3.x with OpenCV, NumPy, SciPy (Vision processing, 3D mapping, Trust verification)
