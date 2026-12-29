# Phase 4: Camera capture: logic, algorithms, how to use

Status: **code written + tested in simulation (14 automated tests pass)**.

> **Update (10 Dec 2026):** the cameras are two **Android phones running IP Webcam**, not Tapo C120s. Both phones stream to the laptop; `cameras.left_source / right_source` in `config.yaml` hold their `http://<ip>:8080/video` addresses (no secrets.yaml needed). The Tapo set-up steps below are kept for reference only. Phone set-up checklist: `03_Component Selection/Vishwa_Rover_Components_and_Project_Goal.pdf`, Part C4.

| File | Roadmap task | Job |
|---|---|---|
| `capture/camera.py` | 4.2 | One background thread per camera, true capture timestamps, auto-reconnect |
| `capture/stereo_pair.py` | 4.3 | Left + right pairing (live), and best still + sharp pair after a stop |
| `capture/sync_test.py` | 4.4 | LED blink test: delay of each camera + left-right sync error |
| `capture/record_run.py` | 4.5 | Stop-and-shoot recorder: move → stop → verified pair → save |
| `capture/preview.py` | 4.1 / 4.6 | Live view of both cameras with FPS, gap, sharpness and level guides |
| `capture/sim.py` | — | Simulator: fake cameras (known delays) + fake rover, so everything runs without hardware |
| `tests/test_capture.py` | — | 14 tests: `python -m pytest` |

---

## 1. The problems we are solving
1. **Stale frames.** OpenCV queues RTSP frames. Reading slowly means looking at the past, sometimes by seconds.
2. **Unknown delay.** A Wi-Fi camera's picture arrives about 150–400 ms after it was taken, and the delay jumps around.
3. **Two cameras, not in sync.** Left and right take pictures at different moments (tens to hundreds of ms apart). If the rover moves in between, stereo depth is wrong.
4. **Unreliable streams.** Wi-Fi drops, a camera reboots, a decoder freezes on one picture.
5. **Blurry or moving pictures.** A photo taken while the rover still shakes ruins the map.

## 2. Algorithms (and where they come from)

### 2a. Threaded reader (camera.py)
- A thread calls `grab()` non-stop and keeps only the last 8 frames. Any user always gets "now".
- RTSP opened with low-delay FFmpeg options (`fflags=nobuffer`, `flags=low_delay`) over **TCP**. UDP is a bit faster, but lost packets give grey or smeared frames on Wi-Fi, which is bad for mapping. You can switch in `config.yaml` (`rtsp_transport`).
- **Open/read timeouts** (8 s) so a dead camera can't hang the program.
- **Reconnect with back-off** (0.5 → 1 → 2 … → 10 s) after 5 failed reads, no frame for `stale_s`, or a **frozen picture** (byte-identical frames for `stale_s`; a live sensor always has some noise).
- Video files play at their real speed and loop, for development without cameras.

### 2b. True capture time: passive timestamp correction (Olson, IROS 2010)
Every frame has a camera timestamp (pts, from the camera's own clock) and an arrival time (laptop clock):
```
arrival − pts = clock_offset + fixed_delay + random_extra (≥ 0)
```
The **minimum** of (arrival − pts) over the last 300 frames has almost no random part. So:
```
t_capture = pts + min(arrival − pts) − remaining_fixed_delay
```
`remaining_fixed_delay` is measured by the LED test (2d). Result: timestamps accurate to a few ms, even when Wi-Fi jitter is 50+ ms. (In the unit test: mean error < 5 ms with 40 ms random jitter.)
If a source has no usable pts (some webcams), we fall back to `arrival − measured_average_delay`.
Until the LED test is run, a **safe default of 0.3 s** is assumed. Too big only makes stop-and-shoot wait a little longer; too small could let in a frame taken while moving.

### 2c. Pairing (stereo_pair.py)
- **Live (`latest_pair`):** the newest frame of one camera with the frame of the other camera closest in time. The gap (ms) is reported.
- **Mapping (`wait_pair_after(t)`):** waits for 3+ frames per camera *captured after t*, then per camera picks the frame that is
  1. **still**: mean brightness change to its neighbour frame ≤ 4 grey levels (noise is ~1–3; motion is much more), and
  2. **sharpest**: highest **variance of the Laplacian** (Pech-Pacheco et al., ICPR 2000; compared in Pertuz et al., Pattern Recognition 2013).

  When the rover stands still, the left/right gap doesn't matter, so the best picture from each camera is chosen independently.

### 2d. LED sync test (sync_test.py): flash-based sync (Shrestha et al., ACM MM 2006) with our own LED
1. **Clock sync** (`Q` command, NTP-style ping-pong, keeps the fastest reply): ESP32 time → laptop time.
2. Record small greyscale copies of **every** frame from both cameras.
3. `L 5`: the ESP32 blinks 5× (100 ms on / 400 ms off) and reports each exact ON time (`B,ms`).
4. **Finds the LED by itself.** The spot where brightness jumps most (95th percentile − median over time). Up to 5 candidate spots are scored by how well their blinks match the ESP32's list, so a person walking past doesn't fool it.
5. Blink seen at the **midpoint** between the last dark and first lit frame. This removes frame-rounding bias on average; with 5 blinks the error is ± a few ms.
6. Delay = seen − ON time, averaged. **Sync error = left delay − right delay.** Saved to `calibration/camera_timing.yaml` and used automatically from then on.

Simulator check: true delays 180 / 260 ms → measured **176 / 261 ms**, sync error −85 ms (true −80).

### 2e. Stop-and-shoot recorder (record_run.py): how the Mars rovers did it (Maimone, Cheng & Matthies, J. Field Robotics 2007)
```
photo 0 at the start
repeat N steps:
   move: "D 30" (gyro holds the heading), every 4th step "T 30" instead (side views)
   wait: ESP32 says not driving, not turning, motors 0 - twice in a row  -> t_stop
   wait settle 0.3 s
   pair = best still + sharp pair CAPTURED after t_stop + 0.3 s          (checks 1-3)
   check the rover's pose didn't change during the shot (< 1 cm, < 0.5°) (check 4)
   save left/right PNG + a row in poses.csv
   blocked move -> next step turns (other way if a turn failed); 3 failures in a row -> stop
```
Safety details: autonomy is disarmed at the start (the 15-s rule can't start mid-run), heartbeats keep the link alive, and Ctrl+C always stops the rover. An unexpected error still saves `summary.json`.

## 3. Output of a run
`D:\VishwaRover-data\run_<date>_<time>_<place>\` (falls back to `data\` if there is no D:):

| File | Content |
|---|---|
| `left_0000.png`, `right_0000.png`, … | Lossless full-quality stills |
| `poses.csv` | idx, step, command, move_ok, t_stop, t_left, t_right, gap_ms, x, y, heading, ultrasonic, safety, sharpness, change, still, pose_stable, file names |
| `telemetry.csv` | Every ESP32 status message (with laptop-clock time) |
| `meta.json` | Settings, camera stats, delays used, clock offset, git commit (**no passwords**) |
| `summary.json` | Pairs, failed moves, not-still count, average gap and sharpness, duration |

About 5–10 MB per pair at 2K, so a 20-step run is about 200 MB. That's why it goes to D:.

---

## 4. Task 4.1: camera setup guide (Member 3)
1. Install the **Tapo** app → add both C120s → name them **Left** and **Right**.
2. Camera Settings → **Advanced Settings → Camera Account** → create a username and password (the same for both). This is **not** your TP-Link login.
3. Router admin page → **DHCP reservation** → give each camera a fixed IP (e.g. `192.168.1.101` left, `.102` right).
4. Test in **VLC** → Media → Open Network Stream:
   `rtsp://USER:PASS@192.168.1.101:554/stream1` (full quality) and `.../stream2` (low quality). Both cameras, both streams.
5. In the project folder: copy `secrets_example.yaml` → `secrets.yaml`, fill in user, password and the two IPs.
6. Run `python -m capture.preview`. Both pictures should show with FPS numbers.
7. Tips: turn **off** the camera's privacy mode and motion-tracking/patrol (the C120 is fixed, but check pan/tilt-style settings), and switch night vision to **off** for daylight tests (IR switching changes the picture).

**Done when:** VLC plays all 4 URLs and `preview` shows both cameras.

## 5. Task 4.6: mounting guide (Members 1 + 3)
- **Rigid bar** (metal or thick acrylic), cameras bolted or clamped, **no wobble** when you tap it.
- **Parallel** lenses facing the same way, **level**, best at the **same height**. Use `preview` with guides (key **G**): with lenses at the same height, the same object sits on the same guide line in both pictures.
- **One lens higher than the other** (two different phones side by side) is allowed: the calibration measures it and the depth step corrects it. Keep it below about a quarter of the sideways lens distance, and always smaller than that distance. A spacer under the lower phone removes it.
- **Phone upside down or on its side:** set `cameras.left_rotate` / `right_rotate` in `config.yaml` until both pictures are upright. Both phones must send the same picture size (1280x720). After moving a phone, take new calibration photos.
- **Baseline 10–20 cm** (lens centre to lens centre). Measure it with calipers or a ruler and write it down; calibration (Phase 5) should get the same number ± 3 mm.
- Cables tied down (strain relief) so they can't pull the cameras.
- **Done when:** the baseline is measured and tapping or shaking doesn't change the picture alignment.

## 6. How to run (with hardware)
```
python -m capture.preview                      # 1. both cameras live?
python -m capture.sync_test                    # 2. LED test (cameras look at the ESP32 LED)
python -m capture.sync_test --stream record    # 3. same for the full-quality stream
python -m capture.record_run --place lab --steps 20   # 4. record a mapping run
```
Without hardware: add `--simulate` to any of them. Cameras only, moved by hand: `record_run --no-rover --interval 3`.

## 7. Hardware test checklist (when the cameras arrive)
- [ ] 4.1 VLC plays all 4 streams; `preview` shows both
- [ ] 4.2 `preview` runs 10 min without freezing; pull a camera's power → it reconnects by itself
- [ ] 4.3 `preview` shows the left-right gap (write down the typical value)
- [ ] 4.4 `sync_test` finds 5/5 blinks on both cameras (preview + record stream); write down the delays and sync error
- [ ] 4.5 `record_run --steps 20` → 21 pairs, `still` = 1 and `pose_stable` = 1 on every row, PNGs sharp
- [ ] 4.6 baseline measured, mount rigid

If something fails: the error text says what's wrong (wrong IP/password, LED not in view, no telemetry…). The settings to adjust are in `config.yaml` → `cameras:` and `capture:`.

## References
- E. Olson, "A passive solution to the sensor synchronization problem," IEEE/RSJ IROS, 2010.
- P. Shrestha, H. Weda, M. Barbieri, D. Sekulovski, "Synchronization of multiple video recordings based on still camera flashes," ACM Multimedia, 2006.
- M. Maimone, Y. Cheng, L. Matthies, "Two years of visual odometry on the Mars Exploration Rovers," Journal of Field Robotics, 2007.
- J. L. Pech-Pacheco, G. Cristóbal, J. Chamorro-Martínez, J. Fernández-Valdivia, "Diatom autofocusing in brightfield microscopy: a comparative study," ICPR, 2000.
- S. Pertuz, D. Puig, M. A. Garcia, "Analysis of focus measure operators for shape-from-focus," Pattern Recognition, 2013.
- D. Mills et al., "Network Time Protocol Version 4," RFC 5905, 2010 (ping-pong clock sync idea).
