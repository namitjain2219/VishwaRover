# Vishwa Rover — 3D Mapping Domain: Research, State of the Art & Roadmap

> Your domain: **3D Mapping + Software for a low-cost GPS-independent rover**
> This document explains what has already been researched, what the gap is, how the technology works, and your exact roadmap.

---

## 1. What "3D Mapping" Means in This Project

Your rover must do **three connected things** as it moves through an unknown environment:

| Question | Technical Name | What it means |
|---|---|---|
| **Where am I?** | Localization | Estimate the rover's position and heading |
| **What is around me?** | Mapping | Build a 3D model of the environment |
| **Have I been here before?** | Loop Closure / Re-localization | Recognize a revisited place and correct drift |

The challenge: **all three must happen simultaneously, without GPS, with cheap hardware, under ₹10,000.**

This is the classic **SLAM problem** — Simultaneous Localization And Mapping.

---

## 2. The Research Landscape — What Already Exists

### 2.1 Flight-Proven Systems (The Gold Standard)

These are real systems that actually flew on space missions. Your project is **inspired by** these — not claiming to replicate them.

| System | Mission | What it did | Similarity to your project |
|---|---|---|---|
| **Lander Vision System (LVS)** | NASA Mars 2020 / Perseverance (2021) | Matched descent camera images to pre-stored orbital maps (HiRISE) to find position within 40 m. Perseverance landed within **5 m** of LVS target. | Same core idea: match camera view to a reference map to fix position |
| **AutoNav** | NASA Perseverance | Onboard path planning — rover drives itself without waiting for Earth commands | Future extension of your project |
| **Visual Odometry** | NASA MER Spirit & Opportunity, Curiosity, Perseverance | Used camera frames to detect wheel slip and correct motion estimates | Your stereo cameras do visual odometry |
| **LPDC** | ISRO Chandrayaan-3 Lander (2023) | Matched descent images to onboard Moon reference map for latitude/longitude fix | Same principle, different scale |
| **AEGIS** | NASA Curiosity & Perseverance | Rover autonomously selects rock targets for its laser without Earth commands | Out of scope for V1 |

> [!NOTE]
> These systems ran on **dedicated hardware** with **orbital-quality maps** and **flight-qualified computers**. Your rover demonstrates the **same principle** at student scale — that is a legitimate and respected project framing.

---

### 2.2 Academic Research Directly Relevant to Your Domain

#### A. Visual SLAM — The Core Technology

**Paper 1 — The Visual SLAM Review (Your primary reference)**
> Bala, Adeshina & Aibinu (2022), *"Advances in Visual Simultaneous Localisation and Mapping Techniques for Autonomous Vehicles: A Review,"* Sensors, 22(22), 8943.
> DOI: https://doi.org/10.3390/s22228943

**What it teaches you:**
- Visual SLAM is not one algorithm — it is a pipeline: image sensing → feature tracking → pose estimation → loop detection → map construction
- Two main approaches: **feature-based** (ORB, SIFT — fast, needs texture) and **direct** (uses all pixels — better in low texture, slower)
- Trade-offs between accuracy, speed, and robustness

---

**Paper 2 — Orchard Mapping with EKF Fusion**
> Shalal, Low, McCarthy & Hancock (2015), *"Orchard mapping and mobile robot localisation using on-board camera and laser scanner data fusion – Part B,"* Computers and Electronics in Agriculture, 119, 267–278.
> DOI: https://doi.org/10.1016/j.compag.2015.09.026

**What it teaches you:**
- Build a map of **stable features** in the environment, then re-observe them to correct position drift
- Fuse camera + wheel odometry + IMU using an **Extended Kalman Filter (EKF)**
- Wheel odometry alone drifts; sensor fusion reduces it
- Always evaluate against an **independent ground truth**

---

**Paper 3 — Visual SLAM for Planetary Rover Mapping**
> *"Visual SLAM-Based Robotic Mapping Method for Planetary Construction"* (2021)
> https://www.mdpi.com/1424-8220/21/22/7715

**What it teaches you:**
- Stereo imagery + visual SLAM creates useful 3D terrain maps in unstructured, planetary-like environments
- Discusses stereo depth trade-offs in homogeneous terrain (low texture = hard problem)
- Directly relevant to your two-camera forward-facing setup

---

**Paper 4 — NASA Planetary Rover Localization Within Orbital Maps**
> NASA NTRS: https://ntrs.nasa.gov/citations/20190001760

**What it teaches you:**
- Combines stereo visual odometry + 3D terrain matching + horizon matching against orbital terrain maps
- Showed **reduced localization error** compared to wheel odometry alone
- Lesson for your project: implement **local SLAM with revisit-based loop closure first** — orbital map matching is a later research extension

---

#### B. Ground-Texture Localization (The Closest Research Area)

This is an established research field: using a **downward-facing camera** to match what it sees to a stored reference map of the ground.

| Research | What it does | Relevance |
|---|---|---|
| **Micro-GPS** (Princeton, Zhang et al., ICRA 2019, arXiv:1710.10687) | Downward camera locates ground patch in a precomputed map — millimetre accuracy indoors. Uses LED ring for consistent lighting. | Closest academic match to the TRN rover concept |
| **HD Ground** (Schmid et al., Hamburg, ICRA 2022) | Benchmarks global, prior-pose, and relative ground-texture localization | Benchmark dataset and methods |
| **Ground Texture Survey** (Schmid et al., arXiv:2002.11948) | Surveys feature detectors/descriptors for ground-texture localization — SIFT performs well under viewpoint/time changes | Which matcher to use |
| **Navy RISE Lab** (ground-texture-slam, GitHub) | Monocular ground-texture SLAM | Open-source reference |

**Key finding from the research:** The stored-map + downward-camera idea is **already established**. Your contribution must come from **what you measure and how the system handles failure** — not from the concept itself.

---

#### C. EKF Filtering and Fault Detection

| Research | What it does | Relevance |
|---|---|---|
| **Trawny, Mourikis, Roumeliotis et al., JFR 2007** | Vision-aided inertial navigation using mapped landmarks in an EKF — tested in parachute drop | Closest algorithmic match to EKF fusion design |
| **Mourikis et al., IEEE Trans. Robotics 2009** | Vision-aided inertial navigation for spacecraft descent and landing | EKF design reference |
| **Arana, Hafez, Joerger, Spenko** | Integrity monitoring for Kalman filter localization — innovation-based fault detection | The "trust gate" concept has academic grounding |
| **Sinopoli et al., IEEE TAC 2004** | Kalman filtering with intermittent observations — critical fix rate for bounded error | How often the rover needs a good map fix |

---

### 2.3 Open-Source Tools Already Available

| Tool | What it does | Your use |
|---|---|---|
| **RTAB-Map** | Real-time appearance-based mapping, stereo SLAM, loop closure, 3D map | **Primary SLAM tool** for your project |
| **ORB-SLAM3** | Feature-based visual/visual-inertial/stereo SLAM | Later comparison against RTAB-Map |
| **OpenCV** | Camera calibration, stereo rectification, disparity (StereoSGBM), depth, point cloud | Core image processing |
| **robot_localization** (ROS) | EKF/UKF sensor fusion | EKF reference implementation |
| **Open3D** | 3D point cloud visualization and processing | Visualize your maps |

---

## 3. What the Research Says Is Not Yet Solved (Open Problems in Your Domain)

These are the **gaps your project can address** — the honest, defensible research angles:

| Open Problem | Severity | Can Your Project Help? |
|---|---|---|
| **1. Stereo synchronization on cheap hardware** — independent cameras don't capture matching frames at the same instant | High | ✅ Yes — measure timing skew and its effect on depth |
| **2. Wireless latency + frame drops** — Wi-Fi streaming creates variable delays | High | ✅ Yes — measure and timestamp frames, handle late fixes in EKF |
| **3. Low-texture terrain failure** — featureless surfaces break feature matching | High | ✅ Yes — test with deliberately low-texture areas, build a confidence gate |
| **4. Lighting change robustness** — features that worked under one light fail under another | High | ✅ Yes — compare ORB vs SIFT under different lighting |
| **5. When to trust a visual correction** — a confident match can still be wrong | Critical | ✅ Yes — this is your **main research contribution** (the trust/confidence gate) |
| **6. Depth validation** — a point cloud can be generated but still be inaccurate | High | ✅ Yes — validate depth against known physical distances |
| **7. Mapping vs reconstruction** — single-frame depth ≠ globally consistent 3D map | High | ✅ Yes — SLAM with loop closure addresses this |
| **8. Cross-modal matching** (orbital map → ground view) | Critical | ❌ Out of scope for V1 (no orbital maps available) |
| **9. Wheel slip on soft terrain** | High | ⚠️ Limited — hard floor doesn't reproduce regolith |

---

## 4. The Technical Stack — How It All Connects

```mermaid
flowchart TD
    A["Left USB Camera"] --> C["Stereo Calibration\n(OpenCV - checkerboard)"]
    B["Right USB Camera"] --> C
    C --> D["Stereo Rectification"]
    D --> E["Disparity Map\n(OpenCV StereoSGBM)"]
    E --> F["Depth Map\nZ = f·B / d"]
    F --> G["3D Point Cloud\n(Open3D / PCL)"]
    G --> H["RTAB-Map Stereo SLAM\nTracking + Keyframes + Loop Closure"]
    H --> I["Visual Pose Estimate"]

    J["ESP32 Wheel Encoders"] --> K["Wheel Odometry\nΔs, Δθ from encoder counts"]
    L["MPU6050 IMU"] --> M["Angular velocity\nAcceleration"]

    K --> N["EKF Sensor Fusion"]
    M --> N
    I --> O["Confidence / Trust Gate\nIs this visual fix believable?"]
    O --> N
    N --> P["Fused Rover Pose\nx, y, θ + uncertainty"]
    P --> Q["3D Map + Trajectory\nVisualization Dashboard"]
    P --> R["Localization State\nGOOD / DEGRADED / LOST"]
```

---

## 5. Your Project's Specific Research Contribution

> [!IMPORTANT]
> The research says you cannot claim the stereo-SLAM architecture itself as new — it is established. Your contribution is in **how you handle failures and validate reliability on cheap hardware**.

### Your Defensible Research Claim:

> *"We developed a low-cost, GPS-independent stereo-vision rover mapping system that combines stereo visual SLAM with wheel odometry and inertial measurements, and uses explicit confidence checks to detect and reject unreliable localization corrections — measuring where and why the system fails on cheap wireless hardware."*

### The Confidence/Trust Gate — Your Core Contribution

This is a software module that scores every visual position correction before accepting it:

$$T = w_1 V + w_2 R + w_3 M$$

| Component | What it measures |
|---|---|
| **V — Visual quality** | Number of matched features, inlier ratio, reprojection error, image blur |
| **R — Geometric consistency** | Does the proposed correction satisfy stereo geometry? |
| **M — Motion consistency** | Does the visual correction agree with what encoders + IMU predicted? |

**Decision:** If $T$ is above your threshold → accept correction. If below → reject it, rely on prediction, grow uncertainty.

**What you measure:** Detection rate, false-alarm rate, error caused by an accepted wrong fix, error reduction with the gate vs without it.

---

## 6. Key Concepts You Need to Understand

### 6.1 Stereo Vision & Depth

Two cameras separated by a baseline $B$. For a rectified pair:

$$Z = \frac{f \cdot B}{d}$$

- $Z$ = depth to a point
- $f$ = focal length in pixels (from calibration)
- $B$ = distance between camera centres (baseline)
- $d$ = disparity (how many pixels the same point shifts between left and right image)

**Problem:** Depth error grows quadratically with distance. Invalid when disparity is near zero (distant or textureless regions). Must mask and filter.

### 6.2 Stereo SLAM (RTAB-Map)

RTAB-Map does:
1. Takes left + right rectified frames
2. Extracts features (ORB-based)
3. Tracks features across frames → **visual odometry**
4. Builds and maintains a **keyframe database**
5. When rover revisits a place → **loop closure** (corrects accumulated drift)
6. Outputs: **trajectory + 3D point-cloud map**

### 6.3 Sensor Fusion (EKF)

The Extended Kalman Filter maintains the rover's best estimate of position + heading, combining:
- **Prediction step:** Use wheel odometry + IMU to predict where the rover is now
- **Update step:** Use visual SLAM correction to reduce error

Outputs: estimated position with an **uncertainty ellipse** that grows when corrections are rejected.

### 6.4 Wheel Odometry

$$\Delta s = \frac{D_R + D_L}{2}, \quad \Delta\theta = \frac{D_R - D_L}{b}$$

Where $D_L$, $D_R$ = left/right wheel travel from encoder counts, $b$ = wheel separation.

**Problem:** Errors accumulate — wheel slip, uneven diameters, backlash. This is why visual corrections are needed.

---

## 7. Your Roadmap — Phase by Phase

```mermaid
flowchart LR
    P0["Phase 0\nSetup & Measurement\n(1 week)"] --> P1
    P1["Phase 1\nMotor + Sensor Data\n(1-2 weeks)"] --> P2
    P2["Phase 2\nStereo Camera\nCalibration + Depth\n(1-2 weeks)"] --> P3
    P3["Phase 3\nFirst Visual Map\nRTAB-Map\n(1-2 weeks)"] --> P4
    P4["Phase 4\nSensor Fusion\nEKF\n(1 week)"] --> P5
    P5["Phase 5\nConfidence Gate\n(Research Core)\n(1-2 weeks)"] --> P6
    P6["Phase 6\nFull Integration\n+ Experiments\n(2 weeks)"]
```

---

### Phase 0 — Define the System (Week 1)
**Goal:** Get everything measured and defined before writing a line of code.

| Task | Evidence of completion |
|---|---|
| Define coordinate axes: X=forward, Y=left, Z=up | Diagram on paper/doc |
| Measure wheel diameter, wheel track, encoder counts per rev | Hardware measurement sheet |
| Measure camera baseline (left-to-right optical centre distance) | Ruler measurement recorded |
| Design a repeatable test course | Floor plan sketch |
| Define ground-truth method (overhead camera + ArUco markers) | Setup working |

---

### Phase 1 — Make Rover Motion Data Trustworthy (Weeks 1-2)
**Goal:** Reliable, timestamped encoder + IMU data flowing from ESP32 to laptop.

| Task | Evidence of completion |
|---|---|
| Read both wheel encoder counts on ESP32 | Count changes correctly per wheel |
| Read MPU6050 at stable rate | Raw CSV log |
| Calibrate gyro bias (stationary reading) | Bias value documented |
| Implement differential-drive odometry | Estimated vs measured path comparison |
| Timestamped serial packets to laptop | Packet timing plot |
| Test: straight run, in-place rotation, square path | Plots + measured error |

**Do not proceed until:** Encoder counts are reliable and timestamps are consistent.

---

### Phase 2 — Stereo Camera Calibration and Depth (Weeks 2-3)
**Goal:** Valid stereo depth measurements with known error bounds.

| Task | Evidence of completion |
|---|---|
| Mount cameras rigidly on front-facing bracket | No flex, cameras cannot shift after calibration |
| Capture checkerboard image pairs (20+ poses) | Image set saved |
| Calibrate each camera's intrinsics (OpenCV) | Calibration YAML files |
| Stereo calibration (rotation, translation, baseline) | Stereo calibration file |
| Rectify images — verify corresponding rows | Rectified image pairs |
| Compute disparity (StereoSGBM) + depth | Live depth view |
| **Validate depth against known distances** | Depth validation table (e.g., box at 0.5m, 1m, 2m) |

**Key equation to verify:** $Z = \frac{f \cdot B}{d}$ — does your measured Z match the real distance?

---

### Phase 3 — First 3D Map with RTAB-Map (Weeks 3-4)
**Goal:** Rover moves through a room and generates a coherent 3D point-cloud map.

| Task | Evidence of completion |
|---|---|
| Install and configure RTAB-Map for stereo | Launches without error |
| Feed calibrated stereo stream into RTAB-Map | Real-time tracking starts |
| Generate first trajectory and 3D map | Screenshot/recording |
| Drive a loop — verify loop closure detects revisited place | Loop closure event visible in log |
| Save and reload a map | Map persists across restart |
| Record: frame rate, tracking losses, dropped frames | Performance metrics |

**This is your first real 3D map.** Inspect it — do walls, objects, floor appear in geometrically sensible positions?

---

### Phase 4 — Sensor Fusion with EKF (Week 4-5)
**Goal:** Combine encoder odometry + IMU + visual SLAM into one fused position estimate.

| Task | Evidence of completion |
|---|---|
| Convert encoder counts → odometry message | Consistent units (m, rad) |
| Convert IMU to correct frame and units | Calibrated + frame-aligned |
| Configure EKF (robot_localization or custom) | EKF state initializes and runs |
| Compare: wheel-only, wheel+IMU, visual-only, fused | Side-by-side trajectory plots |
| Test on straight runs, turns, wheel-slip scenario | Plots showing improvement |

**Key question:** Does the fused estimate perform better than any single sensor alone?

---

### Phase 5 — Confidence-Aware Localization (Weeks 5-6) — Your Research Core
**Goal:** Build and test the trust/confidence gate that decides whether to accept a visual correction.

| Task | Evidence of completion |
|---|---|
| Log per-frame: inlier count, inlier ratio, reprojection error, feature count, image blur | Log file with these metrics |
| Log: translation/rotation difference between visual update and encoder+IMU prediction | Motion consistency metric |
| Implement trust score $T = w_1V + w_2R + w_3M$ | Running computation |
| Implement accept/reject decision with threshold | Logged accept/reject events |
| Define system states: GOOD / DEGRADED / LOST | State machine running |
| **Test with deliberately bad conditions** (cover camera, low-texture area, sudden motion) | Rejection events logged correctly |
| **Baseline comparison:** with gate vs without gate | Position error comparison table |

**What "done" looks like:** You can show a log where the gate rejected a bad visual correction that would have caused position error — and that the filtered system performs measurably better than the unfiltered baseline.

---

### Phase 6 — Full Integration and Experiments (Weeks 6-8)
**Goal:** A complete working system with documented, reproducible experimental results.

| Experiment | Metric to measure |
|---|---|
| Straight-line run × 10 | Position error (cm) with and without map correction |
| Controlled turns | Heading error (degrees) |
| Loop (revisit start point) | Trajectory drift (cm) |
| Low-texture area | Tracking failure rate, confidence score distribution |
| Different lighting conditions | Fix success rate under each lighting condition |
| Camera briefly covered | Does LOST state trigger? Recovery time? |
| Wheel slip test | Odometry vs visual estimate divergence |

**All experiments:** minimum 5 runs per condition, report mean and spread.

---

## 8. What Your Final Demonstration Should Show

A strong demonstration has **three live traces on screen**:

```
Screen shows:
  1. Wheel-odometry-only path  →  drifts away from truth
  2. Fused SLAM path           →  stays close to ground truth
  3. Ground truth (ArUco overhead)  →  the reference

Plus: the confidence state (GOOD / DEGRADED / LOST)
Plus: the 3D point-cloud map updating in real time
```

Then: **deliberately introduce a bad condition** (cover the camera briefly) and show the LOST state trigger and recovery.

---

## 9. What You Must NOT Claim (Honesty Rules)

| Do NOT claim | Why |
|---|---|
| "We achieved GPS-level accuracy" | Ground truth from ArUco markers is only ~cm accurate itself |
| "Our algorithm is new" | SLAM + EKF fusion is established; your contribution is the measured confidence gate |
| "The rover works like Perseverance" | Perseverance has flight-qualified hardware, orbital maps, dedicated compute |
| "3D mapping is complete" | Until experiments validate it against known reference distances |
| "The system is fully autonomous" | V1 is teleoperated with laptop-side mapping, not autonomous navigation |

---

## 10. Papers Already Identified for Your Literature Review

| # | Paper | Year | Why It Matters |
|---|---|---|---|
| 1 | Bala et al., "Advances in Visual SLAM Techniques," Sensors | 2022 | Overall SLAM architecture review |
| 2 | Shalal et al., "Orchard mapping and localization," CEIA | 2015 | EKF fusion + landmark mapping principle |
| 3 | "Visual SLAM-Based Robotic Mapping for Planetary Construction," MDPI Sensors | 2021 | Stereo SLAM for planetary terrain |
| 4 | NASA NTRS 20190001760, "Planetary Rover Localization Within Orbital Maps" | 2019 | Stereo VO + terrain matching |
| 5 | Johnson et al., "Lander Vision System for Mars 2020," NASA NTRS 20190025658 | 2017 | Flight-proven TRN reference |
| 6 | Cheng et al., "Map Relative Localization System for Planetary Landing," JGCD | 2023 | Algorithmic reference for map matching |
| 7 | Trawny, Mourikis et al., "Vision-aided inertial navigation for pin-point landing," JFR | 2007 | EKF + vision fusion design |
| 8 | Zhang et al., "Robust Low-Cost Global Localization from Ground Texture" (Micro-GPS), ICRA | 2019 | Closest academic match to downward-camera localization |
| 9 | Schmid et al., "Ground Texture Feature Survey," arXiv:2002.11948 | 2020 | Feature matcher comparison |
| 10 | Arana et al., "Integrity monitoring for Kalman filter localization" | — | Trust gate academic grounding |
| 11 | Maimone, Cheng, Matthies, "Two Years of Visual Odometry on MER," JFR | 2007 | Visual odometry on real Mars rover |
| 12 | Sinopoli et al., "Kalman filtering with intermittent observations," IEEE TAC | 2004 | How often fixes are needed for bounded error |

---

## 11. Summary: What Makes Your Project Valuable

> [!TIP]
> The strongest project does NOT try to invent a new SLAM algorithm. It builds an honest, working system and **measures where it fails and why** — with real numbers, real experiments, and a real trust mechanism that provably helps.

**Your value is:**
1. ✅ A working stereo 3D mapping system on cheap hardware under ₹10,000
2. ✅ Measured confidence-aware correction — provable improvement over baseline
3. ✅ An honest characterization of where cheap wireless stereo fails (lighting, texture, sync)
4. ✅ Reproducible setup: code, calibration files, experiment logs, data

**One-line pitch:**  
*"We built a low-cost GPS-independent rover that maps its environment in 3D using stereo cameras, fuses multiple sensors with an EKF, and explicitly detects when its own localization cannot be trusted — then we measured where and why it fails."*
