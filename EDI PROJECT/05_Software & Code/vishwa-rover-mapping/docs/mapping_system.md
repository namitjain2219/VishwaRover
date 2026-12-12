# How the Vishwa Rover 3D mapping system works (explained simply, in depth)

> **One-line idea:** the rover sees the world with **two eyes** (2 Wi-Fi cameras), works out **how far** everything is, remembers **where it was standing** when it looked, and keeps adding what it sees into **one big 3D model**, like a person walking through a dark room with a torch and building a picture in their head.

Everything heavy runs on the **laptop**. The **ESP32** only drives, keeps the rover safe, and reports *how far it moved and how much it turned*.

---

## 0. The whole pipeline on one page

```
 ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
 │ 1. CAPTURE   │──►│ 2. CALIBRATE │──►│ 3. DEPTH     │──►│ 4. 3D POINTS │
 │ 2 cameras,   │   │ fix lens     │   │ compare L/R  │   │ every pixel  │
 │ same moment  │   │ bend, line   │   │ → distance   │   │ → (X, Y, Z)  │
 └──────────────┘   │ up the rows  │   │ per pixel    │   │ + colour     │
                    └──────────────┘   └──────────────┘   └──────┬───────┘
                                                                 │
 ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────▼───────┐
 │ 8. OUTPUTS   │◄──│ 7. FIX DRIFT │◄──│ 6. TRUST +   │◄──│ 5. WHERE AM I│
 │ 3D map, floor│   │ "I've been   │   │ BUILD MAP    │   │ wheels+gyro  │
 │ plan, measure│   │ here before" │   │ keep good    │   │ guess, then  │
 │ change detect│   │ → correct    │   │ frames, fuse │   │ camera+shape │
 └──────────────┘   └──────────────┘   └──────────────┘   │ matching     │
                                                          └──────────────┘
   ESP32 (always): drives, safety stop, encoders + gyro → "moved 0.30 m, turned 12°"
```

There are **two speeds** of mapping:
- **Live map (during the run):** small images, fast, a bit rough. Good for watching and for steering.
- **Final map (after the run):** we re-process the saved recording at full quality. It's slower but much more accurate. This is what goes in the report and demo.

---

## 1. CAPTURE: getting two pictures at the same moment

### Why two cameras?
Hold a finger in front of your face. Close your left eye, then your right eye. The finger **jumps sideways**. A near finger jumps a lot; a far wall hardly jumps. Your brain uses this jump to judge distance. Our two cameras do exactly the same. The jump is called **disparity**.

### The problem with Wi-Fi cameras
Our two Android phones (IP Webcam; earlier plan: Tapo C120s over RTSP) send video over Wi-Fi. That causes three problems:

| Problem | What it means | Our fix |
|---|---|---|
| **Not in sync** | The left and right pictures may be taken ~30–150 ms apart. If the rover is moving, the "jump" is then partly caused by motion, which gives **wrong depth** | **Stop-and-shoot:** move 20–30 cm (`D 30`), stop, take the pair, repeat. When the rover stands still, sync doesn't matter |
| **Delay** | Pictures arrive 0.2–1 s late | Every frame gets a timestamp. The **LED blink test** (`L 5`) and **clock sync** (`Q`) measure the delay exactly |
| **Compression** | Wi-Fi video is compressed (H.264), which blurs fine texture | Use the high-quality stream for the stills we map with, and the low-quality stream only for live viewing |

### How the LED sync test works
1. Both cameras look at the ESP32's LED.
2. The laptop sends `L 5`. The ESP32 blinks 5 times and reports the **exact time** of each blink (`B,<ms>`).
3. The laptop finds the frame where the LED lights up in the **left** video and in the **right** video.
4. The difference in time is the **sync error** between the cameras. The difference from the ESP32's time is the **camera delay**.
5. `Q` (clock sync) lines up the ESP32 clock with the laptop clock, so wheel/gyro data and camera frames can be matched to the millisecond.

### The stop-and-shoot loop (the main way we'll map)
```
repeat:
   laptop → ESP32: "D 30"              (drive exactly 30 cm, gyro keeps it straight)
   wait until telemetry says driving = 0
   wait 0.3 s                          (let shaking stop)
   grab the next LEFT + RIGHT frame whose timestamps are AFTER the stop
   save: left.png, right.png, rover pose (x, y, heading), time, ultrasonic distance
   every few steps: "T 30" turn in place, to also look sideways
```

---

## 2. CALIBRATION: teaching the software the exact shape of its eyes

Every camera lens **bends** the picture a little (straight lines look slightly curved at the edges). We also need to know **exactly** how far apart the two cameras are and whether one is tilted.

We print a **checkerboard** with squares of known size (say 25 mm) and take about 25–30 photo pairs of it, held at different angles and distances. OpenCV finds the corners and solves for:

| What it finds | Plain meaning |
|---|---|
| **Focal length** (in pixels) | How "zoomed in" each camera is |
| **Image centre** | Where the lens really points (rarely the exact middle) |
| **Distortion** | How much the lens bends lines |
| **Rotation + baseline** between cameras | How the two cameras sit relative to each other. The baseline (distance apart) is the most important number for depth |

Then **rectification** straightens both images so that **any point appears on the same row** in the left and right image. This makes the search for "the same point" a simple left-right slide instead of a 2D hunt.

**Quality check:** the *reprojection error* is how far (in pixels) the software's predicted corners are from the real ones. We aim for **< 0.5 px**.
**Rule:** if anyone bumps or moves a camera on the bar, calibration is wrong and must be redone (or self-calibration corrects it later).

---

## 3. DEPTH: how far is every pixel?

### Finding the jump (disparity)
For each small patch in the left image, the computer **slides along the same row** of the right image and finds the best-matching patch. The slide distance in pixels is the **disparity d**. We use OpenCV's **SGBM** method, which also checks that neighbouring pixels give smooth, sensible answers.

### From jump to distance
```
            focal length (px) × baseline (m)
distance =  ────────────────────────────────
                    disparity (px)
```
Example: focal 1000 px, baseline 0.15 m, disparity 50 px → distance = 1000 × 0.15 / 50 = **3.0 m**.

### Why far things are less accurate
The matcher can be off by about ±0.5 px. The error grows with the **square** of the distance:

| Distance | Error (focal 1000 px, baseline 15 cm, ±0.5 px) |
|---|---|
| 0.5 m | ± 0.8 mm |
| 1 m | ± 3 mm |
| 2 m | ± 13 mm |
| 3 m | ± 30 mm |
| 5 m | ± 83 mm |

So: **we only trust depth up to about 3–4 m.** A bigger baseline means better far accuracy, but close objects then go out of view of one camera. Keep **10–20 cm** for rooms.

### Where stereo fails, and our fixes
| Fails on | Why | Fix |
|---|---|---|
| Plain white walls | Every patch looks the same, so there's nothing to match | Leave as "unknown"; AI depth fills it (innovation); ultrasonic checks straight ahead |
| Dark areas | Noise looks like texture | **CLAHE** (local contrast boost), same settings on both images |
| Shiny / glass | Reflections move with the viewpoint | Ultrasonic sees glass, so it's marked on the map |
| Repeating patterns (tiles, blinds) | Many equally good matches | Left-right consistency check: match L→R and R→L, keep only if they agree |
| Edges of objects | One camera sees behind the object, the other doesn't | **WLS filter** smooths the depth while keeping edges sharp |
| Speckles | Random wrong matches | Speckle filter removes small isolated blobs |

**Golden rule (from our AI plan):** depth is always computed from the **original calibrated images**. AI enhancement is only for looks and colours, never before matching.

### Ultrasonic cross-check
The HC-SR04 measures the distance straight ahead. The laptop looks up the stereo depth at the matching spot in the image. If they agree, trust goes up. If stereo is always off by the same %, we correct the scale. If they disagree wildly, that frame is suspicious.

---

## 4. 3D POINTS: turning a depth picture into a cloud of dots

Each pixel at column `u`, row `v` with depth `Z` becomes a 3D point:
```
X = (u − centre_u) × Z / focal        (left/right)
Y = (v − centre_v) × Z / focal        (up/down)
Z = depth                             (forward)
```
Each point also keeps the **colour** of its pixel. That gives a **point cloud**: a few hundred thousand coloured dots shaped like the room.

Cleaning:
- Drop points that are too near (< 0.3 m) or too far (> 4 m).
- **Voxel down-sampling:** keep one point per 1–2 cm cube, so the data is 10× smaller.
- **Outlier removal:** delete dots floating alone in the air.

---

## 5. WHERE AM I? (pose: position + direction)

To put each new cloud in the right place in the map, we must know **exactly where the rover was** when it took the picture. We use three layers, from rough to fine:

### Layer 1: wheels + gyro (from the ESP32) = the first guess
The encoders count wheel slots, so we know how far each wheel moved. The gyro measures turning. The ESP32 already calculates `x, y, heading` and sends it 10× per second. It's quick and always available, but it **drifts** (wheels slip, gyro slowly wanders), with about 2–5% error.

### Layer 2: visual odometry = "what moved in the picture?"
The software finds **ORB features**, distinctive little spots like corners and logos, in the old and new pictures. It matches them, and because we know their 3D positions (from depth), it calculates how the camera moved. This is usually better than wheels on carpet or when wheels slip.

### Layer 3: ICP shape matching = the fine fit
**ICP (Iterative Closest Point)** is like fitting two pieces of a jigsaw. It slides and rotates the new point cloud until its shape best fits the map so far. The wheel/gyro guess puts the piece **close to the right spot first**. That makes ICP fast and stops it snapping to a wrong fit.

Result: for every saved frame, a **pose** = where the camera was + which way it faced (in 3D).

---

## 6. TRUST FILTER: only good frames go into the map

This is **our own idea** and the heart of the project. Every frame gets a **trust score** from 0 to 1 before it's allowed into the map:

| Check | Good sign | Bad sign |
|---|---|---|
| ICP fit quality (*fitness*, *RMSE*) | Most points matched, small error | Few matches, big error |
| Agreement with wheels + gyro | ICP and wheels say the same movement (± few cm/°) | They disagree, so one of them is wrong |
| Valid depth % | > 50% of pixels have depth | Mostly holes (blank wall, dark) |
| Sharpness | Image is sharp | Motion blur (rover was still moving) |
| Ultrasonic agreement | Stereo ≈ ultrasonic ahead | Big mismatch |
| Sync check | Pair taken after a full stop | Pair taken while moving |

- Score **high** → add to the map normally.
- Score **medium** → add with **less weight** (counts less in averaging).
- Score **low** → **reject** the frame (but keep it in the recording for later analysis).

Later innovation: the rover **learns** these rules itself (see section 10).

---

## 7. BUILDING THE MAP

### 7a. The 3D map: TSDF fusion
Instead of just piling up dots (messy and huge), we use a **TSDF volume** (Open3D does this for us). Think of the room split into **tiny cubes** (1–2 cm). Every time a camera looks at a cube, the cube **votes**: "a surface is right here" or "I'm in front of / behind a surface".
- Many views **average out the noise**, so walls come out smooth and straight.
- A single wrong reading gets outvoted.
- At the end we extract a clean **coloured 3D surface (mesh)** and a point cloud (`.ply` files).

### 7b. The 2D floor map: occupancy grid (for driving)
From the same data we make a **top view** of 5 cm squares: **free** (white), **blocked** (black), **unknown** (grey). The rover uses this for:
- avoiding obstacles wider than the ultrasonic beam,
- choosing where to explore next (the edge between free and unknown is a **frontier**),
- planning a path home (better than the breadcrumb trail).

---

## 8. FIXING DRIFT: "I've been here before" (loop closure)

Even with good matching, small errors add up. After a lap around a room, the start and end may not meet (a wall appears doubled).

**Loop closure:** the software keeps "fingerprints" of key frames (*keyframes*, e.g. one every 0.5 m). When a new frame looks very similar to an old one, it realises *"I'm back where I started"*. Then a **pose graph optimiser** spreads the correction smoothly over the whole path, like straightening a bent necklace by pulling both ends. Open3D can do this, and **RTAB-Map** does it automatically (our baseline to compare against).

The same idea can recognise **home**: a printed **ArUco marker** at the start spot lets the rover know *exactly* where home is when it sees it again. That fixes return-home drift.

---

## 9. OUTPUTS

| Output | File / form | Use |
|---|---|---|
| Coloured 3D map | `results/map_*.ply` (mesh + point cloud) | Demo, report, viewing in Open3D/MeshLab |
| Floor plan | `results/floorplan_*.png` | Simple top view with a scale bar |
| Measuring tool | Click two points → distance | Door width, room size, checked against a tape |
| Trust-coloured map | Green / yellow / red points | Shows the trust filter working |
| Change detection | Two maps compared, changes in red | "What moved since last time?" |
| Run recording | `data/run_*/` frames + poses + telemetry | Re-process, debug, replay |

---

## 10. TRAINING: does the rover need training?

**Short answer: the core system needs NO machine-learning training.** Stereo depth, ICP and TSDF are **geometry** (maths), not AI. They work out of the box once **calibrated and tuned**. What we *do* need is **calibration + tuning**, which works like "training" for the hardware.

### 10a. Calibration and tuning (REQUIRED, do once and re-check monthly)
| What | How (simple) | Where the number goes |
|---|---|---|
| Camera lenses + baseline | Checkerboard, 25–30 photo pairs (section 2) | `calibration/stereo_params.yml` |
| Wheel distance per encoder slot | Drive straight 2.00 m (tape), compare to what the rover reports, then adjust `WHEEL_DIAMETER_M` | `config.h` |
| Steering trims (4-wheel steering) | `K 0`: all wheels should point dead straight. Adjust `TRIM_FL/FR/RL/RR` until they do; flip `SERVO_DIR_*` if a wheel steers the wrong way | `config.h` |
| Wheelbase + track (for no-gyro turns) | Spin 5 full turns (`T 360` x5), compare to what the rover reports, then adjust `TRACK_WIDTH_M` / `WHEELBASE_M` | `config.h` |
| Sideways (crab) distance | `C -90 100` on tape, measure. Crab odometry slips more than forward - record the error for the trust filter | Report table |
| Gyro direction | Turn left by hand. If heading goes down, set `GYRO_SIGN -1` | `config.h` |
| Slowest spin / drive PWM | Raise PWM until the rover just moves, then add 10 | `TURN_MIN_PWM`, `DRIVE_MIN_PWM` |
| Turn accuracy | `T 90` five times, measure with a protractor/tape. Tune `TURN_KP`, `TURN_TOL_DEG` | `config.h` |
| Straight-line drive | `D 100`, measure sideways drift. Tune `HEADING_KP` | `config.h` |
| Ultrasonic | Object at 20/50/100/150 cm and compare. Note any fixed offset | Report table |
| Stop distance vs speed | Drive at a wall at each speed, measure where it stops. Raise `STOP_CM` if needed | `config.h` |
| Stereo matcher settings | A slider tool (Phase 3) to tune window size, disparity range, filters on recorded images | `config.yaml` |
| Trust filter thresholds | Look at good vs bad frames from recordings, then set the cut-offs | `config.yaml` |
| Battery voltage | Compare with a multimeter, then adjust `BATT_CAL` | `config.h` |

### 10b. Pre-trained AI models (OPTIONAL innovations: download, no training)
| Model | Job | Training? |
|---|---|---|
| Depth Anything V2 Small | Guesses depth on blank walls | **No**, use as is (we fix its scale with stereo) |
| YOLOv8n | Labels objects (chair, person) | **No** for common objects. Only fine-tune if we need custom objects (100–300 labelled photos) |
| CLIP | "Ask your map" text search | **No** |

### 10c. Our self-learning trust model (OPTIONAL innovation: real training, but small and easy)
1. **Collect:** drive 10–20 runs in different rooms, light and floors. The recorder saves every frame with its scores (fitness, valid %, blur, wheel agreement…).
2. **Label automatically:** the ultrasonic distance (and tape-measured test spots) tells us whether the stereo depth was right or wrong. No human labelling needed.
3. **Train:** a small model (logistic regression or random forest, `scikit-learn`, seconds on a laptop) learns *"which frames/pixels to trust"*.
4. **Test:** on runs it has **never seen**. Keep it only if the map gets better than with the hand-tuned filter (compare numbers).
5. **Use:** the model's score replaces the hand-made trust score.

### 10d. Data collection rules (for tuning and training)
- Save every run to `data/run_<date>_<place>/` with left/right frames, poses, telemetry, and a `notes.txt` (place, light, floor, what went wrong).
- Build a small **test course**: a 3 × 3 m area, 3 boxes of known size, one plain wall, one glass/mirror, tape marks for ground truth.
- Repeat each test **5 times**. One good run proves nothing.

---

## 11. How accurate can we get? (targets)

| Thing | Target | How we measure |
|---|---|---|
| Stereo depth 1–3 m | ≤ 2% error | Box at taped distances |
| Valid depth pixels | ≥ 60% in a normal room | Count in software |
| Room size in the map | ≤ 3–5 cm error over 4 m | Tape-measure the real room |
| Wall straightness | ≤ 2 cm bend over 3 m | Fit a plane to the wall points |
| Odometry drift (wheels+gyro) | ≤ 3% of distance | Drive a 2 × 2 m square, measure the end gap |
| Return-home error | ≤ 30 cm after a 20 m run (≤ 5 cm with ArUco) | Tape at the start spot |
| Safety stop | Stops ≥ 10 cm before an obstacle at full speed | Measure 5 times |
| Map speed (final) | ≤ 2 s per stop-and-shoot frame | Timer in code |

---

## 12. Software we use (all free, offline)
- **OpenCV**: camera capture, calibration, rectification, SGBM, WLS, ORB, CLAHE
- **Open3D**: point clouds, ICP, TSDF fusion, pose graph, 3D viewer
- **NumPy**: maths
- **RTAB-Map** (optional): ready-made mapping to compare against ours
- **Our code**: capture + sync, trust filter, recorder, explorer, ESP32 link
