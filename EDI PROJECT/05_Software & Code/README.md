# 05_Software & Code

This directory is designated for all firmware and software codebase modules for the **Vishwa Rover** project.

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
