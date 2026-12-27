# Vishwa Rover: software architecture

> **Hardware changed (26 Dec 2026).** Pins, motors, servos, wheel sensor and tilt sensor below are out of date where they differ from [wiring_dec2026.md](wiring_dec2026.md).

```
      ┌──────────── ROVER (ESP32, firmware/) ────────────┐          ┌──────────── LAPTOP (Python) ─────────────────────────────┐
      │ 4 wheel modules: BO motor + MG90S servo + encoder│  USB /   │ sensors/   drive, autonomy, ultrasonic monitor           │
      │ safety stop (HC-SR04), tilt stop (MPU6050)       │◄────────►│ capture/   2 Wi-Fi cameras, stop-and-shoot recorder      │
      │ odometry: 4 encoders + gyro -> x, y, heading     │ Wi-Fi UDP│ calibration/  checkerboard -> stereo_params.yml          │
      │ autonomy: 15 s rule, explore, return home        │          │ depth/     two pictures -> distance of every pixel       │
      └──────────────────────────────────────────────────┘          │ mapping/   frames -> poses -> trust -> 3D map + floor plan│
      2x Android phone (IP Webcam) ── HTTP video over Wi-Fi ───────►│ simworld/  fake 3D room + fake runs with the true answer │
                                                                    └──────────────────────────────────────────────────────────┘
```

## Data flow (one mapping session)
```
record_run.py ──► run folder ──► build_map.py
 (D 30, stop,      left/right PNG    1 depth  (depth/stereo_depth.py)
  photo, repeat)   poses.csv         2 cloud  (mapping/cloud.py)
                   telemetry.csv     3 guess  wheels + visual odometry (mapping/visual_odometry.py)
                   meta.json         4 fit    ICP (mapping/icp.py)
                                     5 trust  accept / downweight / reject (mapping/trust.py)
                                     6 loops  keyframes + pose graph (mapping/loop_closure.py)
                                     7 fuse   TSDF (mapping/tsdf.py)
                                     8 plan   occupancy grid, frontiers, A* (mapping/floorplan.py)
                                  ──► results/<run>/ map_mesh.ply map_cloud.ply trust_cloud.ply floorplan.png frames.csv report.json
```

## Folder tree
```
vishwa-rover-mapping/
├── START.bat · start.py            numbered menu for every tool
├── config.yaml                     ALL settings (nothing hard-coded)
├── secrets_example.yaml            copy to secrets.yaml (camera passwords, never uploaded)
├── requirements.txt · pytest.ini · README.md · .gitignore
├── common/
│   ├── config.py                   reads config.yaml + secrets.yaml
│   └── geometry.py                 rover pose -> camera pose -> world (4x4 matrices)
├── firmware/rover_esp32/           ESP32 (Arduino)
│   ├── rover_esp32.ino             setup + 50 Hz control loop
│   ├── config.h                    pins + every tuning number
│   ├── wheels.h                    the 4 wheel modules (positions, outputs)
│   ├── motors.h                    commands -> 4 steering angles + 4 wheel speeds
│   ├── odometry.h                  4 encoders + steering + gyro -> pose, tilt
│   ├── ultrasonic.h · safety.h     distance -> CLEAR / SLOW / STOP / FAULT
│   ├── turn.h · straight.h         measured turns (spin, arc, orbit) + measured moves (any direction)
│   ├── autonomy.h                  15 s rule, explore, return home, geofence
│   ├── comms.h · net.h             commands in, telemetry out (USB + Wi-Fi UDP)
│   ├── extras.h                    LED sync, clock sync, battery, PID tuning
│   └── secrets_example.h           copy to secrets.h for Wi-Fi
├── dashboard/                      the live web page (docs/dashboard.md)
│   ├── server.py                   the program: page, live connection, saved maps (127.0.0.1 only)
│   ├── hub.py                      the one owner of the rover link: STOP, dead-man hold, autonomy, shared link
│   ├── video.py · jobs.py          newest-only pictures, depth · record + build
│   ├── library.py                  saved runs, floor plans, 3D maps, replay
│   ├── simulator.py                simulated rover (same rules as the firmware) + fast room pictures
│   └── static/                     the page itself: HTML, CSS, JavaScript, no internet needed
├── sensors/
│   ├── rover_link.py               the laptop side of the ESP32 protocol
│   ├── drive_keyboard.py           control station (WASD, crab, orbit, autonomy)
│   ├── auto_explore.py             laptop explorer (spin-scan)
│   └── ultrasonic_monitor.py       live distance + safety state
├── capture/
│   ├── camera.py                   threaded RTSP reader, timestamps, reconnect
│   ├── stereo_pair.py              pairs left/right frames by time
│   ├── preview.py · sync_test.py   live view · LED delay measurement
│   ├── record_run.py               stop-and-shoot recorder -> run folder
│   └── sim.py                      fake cameras + fake rover
├── calibration/
│   ├── boards.py · make_board.py   checkerboard / ChArUco + printable PDF
│   ├── capture_pairs.py            guided calibration photos
│   ├── calibrate.py                stereo calibration -> stereo_params.yml
│   ├── check_rectify.py            health check (rows still line up?)
│   ├── stereo_model.py             load/save/rectify with the calibration
│   └── synthetic.py                fake calibration photos with known answers
├── depth/
│   ├── stereo_depth.py             rectify -> CLAHE -> SGBM -> L/R check -> WLS -> metres
│   ├── tune_sgbm.py                slider tool, saves into config.yaml
│   ├── benchmark.py                raw vs CLAHE vs full recipe (Phase 6.4)
│   ├── ultrasonic_check.py         stereo vs HC-SR04
│   └── obstacles.py                depth -> blocked directions (wide obstacle view)
├── mapping/
│   ├── run_loader.py               read a run folder
│   ├── cloud.py                    depth -> clean point cloud
│   ├── visual_odometry.py          ORB features -> camera move
│   ├── icp.py                      fine shape fit, kept on the floor
│   ├── trust.py                    trust filter (our own idea)
│   ├── tsdf.py                     TSDF fusion -> surface (NumPy)
│   ├── loop_closure.py             keyframes, revisits, pose graph
│   ├── floorplan.py                occupancy grid, frontiers, A*
│   ├── navigator.py                A* path -> corners -> ESP32 PT/PD moves (home / frontier)
│   ├── build_map.py                ONE command: run -> all outputs
│   ├── rtabmap_export.py · rtabmap_run.py   Path R: RTAB-Map engine
│   ├── evaluate.py                 accuracy numbers, engine comparison
│   ├── view_map.py                 3D viewer + measuring tape
│   └── change_detect.py            two maps -> what moved
├── simworld/
│   ├── room.py                     ray-traced 3D room with true depth
│   └── make_run.py                 fake run with drifting odometry + ground truth
├── tests/                          45 automated tests (python -m pytest)
└── docs/                           every explanation in plain words
```

## What is NOT in the code (needs the real rover)
- Pin wiring and device names: `firmware/rover_esp32/config.h` (pins), `secrets.h` (Wi-Fi), `secrets.yaml` (camera IPs + account).
- Measured numbers: wheel diameter, steering trims, camera mount (`config.yaml → mapping.camera_mount`), calibration photos.
