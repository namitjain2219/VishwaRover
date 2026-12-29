# Build the Vishwa Rover live dashboard

Work in this folder: `C:\Users\saf\.graphify\repos\namitjain2219\VishwaRover\EDI PROJECT\05_Software & Code\vishwa-rover-mapping`

Build one web page, running on my laptop, where I can drive the rover, watch **both cameras live**, and see the map. It is for the project demo: a judge should understand within a few seconds what the rover sees, where it is, and how far its map can be trusted.

Before writing code, read `docs/ARCHITECTURE.md`, `docs/ROADMAP.md` (Phase 10), `docs/wiring_dec2026.md` (current hardware and real test results; it wins where documents disagree), `docs/autonomy.md`, and the modules named below. Then tell me your plan in a few lines and start.

## The system
- **Rover:** ESP32, four driven and steered wheels, one front ultrasonic sensor, a gyro/tilt sensor, and one wheel magnet for distance. It talks to the laptop over USB or Wi-Fi (UDP), about 10 messages a second.
- **Cameras:** two Android phones running IP Webcam, left and right, sending video over Wi-Fi. Their addresses are in `config.yaml`.
- **Laptop:** Windows 11, Python 3.11. FastAPI, uvicorn, websockets, OpenCV and Open3D are already installed.

## Reuse this code, do not rewrite it
| Need | Use |
|---|---|
| Rover link, telemetry, commands | `sensors/rover_link.py`: `RoverLink`, `Telemetry` |
| Two cameras with reconnect, FPS and paired frames | `capture/stereo_pair.py`: `StereoCamera`; `capture/camera.py`: `CameraStream` |
| Fake rover and fake cameras | `capture/sim.py`: `FakeRover`, `SimCapture` |
| Exploring | `sensors/auto_explore.py`: `Explorer` |
| Recording a mapping run | `capture/record_run.py`: `RunRecorder` |
| Depth picture | `depth/stereo_depth.py`: `StereoDepth`, `colour_depth` |
| Building the map | `mapping/build_map.py`: `build` |
| Floor plan, routes | `mapping/floorplan.py`, `mapping/navigator.py` |

A finished map in `results/<run>/` holds `floorplan.png`, `floorplan_grid.npy`, `map_cloud.ply`, `map_mesh.ply`, `trust_cloud.ply`, `frames.csv` and `report.json`. A simulated example is already there.

## What the dashboard must have

### 1. Needed for the demo
1. **Both camera feeds live at the same time,** left and right, side by side, equal size and labelled. Each shows its own FPS, and its own LIVE / RECONNECTING / OFFLINE state. If one phone drops, the other keeps playing and a frozen picture is never presented as live. Click a feed to enlarge it. Show the time gap between the left and right frames.
2. **STOP button,** always visible, plus the Space key. It sends the emergency stop, which stays on until I press a separate Release button.
3. **Status bar:** connection, Wi-Fi signal, mode (MANUAL / EXPLORE / HOME / PARKED), and path state (CLEAR / SLOW / STOP / FAULT). A lost connection must be impossible to miss.
4. **Rover numbers:** distance ahead, position, heading, distance from home, tilt, and warnings for stuck, tilt alarm, failed move and needs help.
5. **Driving:** hold-to-drive buttons and keyboard, speed control, measured moves (for example 30 cm, 90°).
6. **Autonomy:** arm / disarm, the countdown before it starts by itself, Explore, Return home, Set home here.
7. **Map area, the largest part of the page:** before a map exists, the rover's live position, heading, travelled path and home on a metric grid. After a run, the floor plan with free / blocked / unknown areas.
8. **Record run and Build map** buttons with progress, and a readable error if either fails.
9. **Event log** in plain words with times, such as "Box at 18 cm, rover stopped".

### 2. Makes the project stronger
10. Live depth view beside the cameras.
11. 3D view of a finished map in the page.
12. **Trust colours**, our own idea: green = accepted, yellow = less trusted, red = rejected, with counts and the reasons from `frames.csv`.
13. Measure between two points on the floor plan, in centimetres.
14. Replay of a saved run: both camera pictures, position and events, with play / pause / scrub.

### 3. Build only if I ask later
Click on the map to send the rover there; comparison of two maps of the same room.

**Not wanted:** a phone view for judges. Remove it from Phase 10 in `docs/ROADMAP.md`. The page only needs to work on a laptop screen or projector.

## Facts that are easy to get wrong
- **Only one program can hold the rover link.** The dashboard server owns it, so recording and exploring must share that one link instead of opening another.
- **Open each phone stream once** in the server and share its frames with the live view, depth and recorder. Send the browser reduced-size pictures and always the newest one, so delay does not build up. Recording still uses full-quality frames.
- **The server must not hide a dead browser.** The ESP32 stops the wheels when commands stop arriving, but a server that keeps sending would defeat that. If the page closes, freezes, loses focus or goes silent while I hold a drive button, the rover must stop. Only one browser tab may have control.
- **Autonomy starts disarmed** each time. It can move the rover about 15 seconds after I stop driving, so the page must make it obvious when it is armed.
- **The map is built after a run, not while driving** (about 46 s for the 27-frame example). Do not label it live.
- **Depth needs the calibration file** `calibration/stereo_params.yml`. The real cameras are not calibrated yet. Without it, show "Calibration needed" and keep everything else working.
- **No battery sensor is wired.** `battery_v = -1` means not fitted: show "Not fitted", never a guessed percentage.
- **The ultrasonic sensor only sees straight ahead.** Nothing senses the sides, the back or stairs. Show this near the reverse and sideways controls.
- The rover's distance estimate still needs an exact tape check, so label position as an estimate.
- Some comments in the code describe older hardware, such as a rover without a gyro.

## Rules
- Do not change the firmware or its safety behaviour. If the dashboard seems to need that, tell me first.
- Existing tools and commands must keep working.
- Add it to the `start.py` menu, with a real mode and a simulator mode. The simulator must run the whole page with no rover or phones, and be clearly marked SIMULATOR on screen.
- Serve it to this laptop only (`127.0.0.1`). It must work without internet, so keep fonts and scripts local.
- Put settings in `config.yaml`. Do not print or commit `secrets.yaml`, `secrets.h` or the phone addresses.
- Never show invented data. Missing values say why they are missing.
- Do not move the real rover, or commit or push, without asking me.

## Look
Choose a distinctive visual direction that suits a real rover control room, and use my installed design skills (start with `hallmark`). Reading it quickly comes first: large numbers, strong contrast on a projector, and red kept for stop and danger. Avoid the generic look of a grid of identical rounded cards. Status should never depend on colour alone.

Starting layout, which you may improve:

```
+----------------------------------------------------------------+
| Connection | Mode | Path state | Autonomy            [ STOP ]  |
+--------------------------------+-------------------------------+
|                                |  LEFT camera  | RIGHT camera  |
|  MAP                           |  live         | live          |
|  rover, path, home, rooms      +-------------------------------+
|  [Floor plan] [3D] [Trust]     |  Depth                        |
|                                +-------------------------------+
|                                |  Ahead | Heading | From home  |
+--------------------------------+-------------------------------+
| Drive | Explore | Home | Record | Build map | Replay | Events  |
+----------------------------------------------------------------+
```

## Done when
Part 1 works fully in the simulator before you start part 2. Check these in a real browser and show me screenshots:
- Both feeds play together. Stopping one leaves the other playing and marks the stopped one OFFLINE; it recovers when the feed returns.
- STOP works from the button and the keyboard, and driving stays blocked until Release.
- Closing the page while driving stops the simulated rover. Report the measured time.
- Losing the rover link shows a clear warning, and it reconnects by itself.
- A simulated run can be recorded, built and viewed from the page.
- It runs for 10 minutes without growing delay or memory use.
- The page fits 1366×768 and 1920×1080 without hiding STOP.
- Add automated tests for the safety behaviour, and run the existing tests.

At the end, tell me separately what was tested in the simulator, what was tested on real hardware, and what is untested. Give me the short steps for the first test with the real phones and rover, starting with its wheels off the floor.
