# Vishwa Rover – Complete Project Analysis

> This document summarises everything understood from all project files and the latest handoff brief.

---

## 1. What Is This Project, Really?

**Vishwa Rover** is a low-cost, Wi-Fi-controlled ground rover being built as a college EDI project. It is **not** just a remote-controlled robot. The central technical ambition is:

> Build a rover that can explore an unknown environment wirelessly, capture stereo video feeds, and generate a **3D map** of the environment — all using a connected laptop for processing — for under ₹10,000.

The application domain is **search-and-rescue, confined-space inspection, and hazardous-environment exploration**.

---

## 2. The Two Layers of the Project

The documentation reveals the project has evolved through **two overlapping conceptual threads**:

### Thread A — Vishwa Rover (Current V1 Focus)
The core deliverable: a physical rover with two wireless cameras that streams live video to a laptop, which then reconstructs a 3D point cloud of the environment using stereo vision.

### Thread B — TRN Rover (Earlier Research Direction)
An earlier concept (documented in `TRN_Rover_Project_Document.txt` and `trn_rover_project_notes.txt`) explored **Terrain-Relative Navigation** — matching a downward camera view to a stored map to correct dead-reckoning drift. This was inspired by NASA/ISRO planetary rovers (Perseverance, Chandrayaan-3).

**Current Status:** The master handoff brief (`Vishwa_Rover_Master_Project_Context.md`) establishes **Thread A (Vishwa Rover)** as the primary direction. The TRN ideas (trust gate, EKF, map matching) are research context and possible future extensions.

---

## 3. The Core Engineering Question

> **"Can we develop a reliable, affordable, wireless stereo-vision rover that explores an environment and generates a useful 3D representation using a laptop for all computational processing, while keeping the complete V1 hardware cost below ₹10,000?"**

---

## 4. Confirmed Architecture (V1)

```
┌─────────────────────────────────────────┐
│              LAPTOP                     │
│  - Receives both Wi-Fi camera streams   │
│  - Stereo calibration                   │
│  - Depth estimation                     │
│  - 3D point cloud generation            │
│  - Visualization & data storage         │
│  - Sends movement commands to ESP32     │
└───────────────┬─────────────────────────┘
                │ Wi-Fi / USB Serial
                │
┌───────────────▼─────────────────────────┐
│           ESP32 (on rover)              │
│  - Motor control (TB6612FNG driver)     │
│  - Wheel encoder reading                │
│  - MPU6050 IMU                          │
│  - HC-SR04 ultrasonic obstacle stop     │
│  - Receives movement commands           │
└───────────────┬─────────────────────────┘
                │
      ┌─────────┴─────────┐
      │                   │
   Left Motor         Right Motor
   (2WD differential drive)

Two Wireless Cameras ──Wi-Fi──► Laptop
(Stereo pair, forward-facing, fixed mount)
```

**Key rule:** The ESP32 does NOT do 3D reconstruction. The laptop does ALL heavy computation.

---

## 5. Strict V1 Constraints (Must Not Be Violated)

| # | Constraint |
|---|---|
| 1 | Complete V1 cost **< ₹10,000** (target ~₹8,000, ₹2,000 contingency) |
| 2 | Cameras must be **wireless** (Wi-Fi streaming to laptop) |
| 3 | **No USB camera data connection** to laptop |
| 4 | **No Raspberry Pi, Radxa, or dedicated onboard computer** in V1 |
| 5 | ESP32 handles movement only — not vision processing |
| 6 | Laptop handles all storage — no rover-side storage |
| 7 | Camera arrangement is **fixed and forward-facing** (no 360° rotating mount) |
| 8 | Do not sacrifice the 3D-mapping goal to save money on cameras |
| 9 | Verify every component spec/price before recommending it |

---

## 6. Camera System — The Biggest Open Question

### What is decided:
- **Two wireless cameras** arranged as a **stereo pair**
- Target: **720p+, 30 FPS**, Wi-Fi streaming
- Must be better than ESP32-CAM quality
- Both cameras must be accessible **simultaneously** on the laptop

### What is NOT yet decided:
- The **exact camera model** — TP-Link Tapo C120 was discussed as a candidate but **not approved** (only does ~20 FPS, falls short of 30 FPS target)

### Critical verification needed before purchase:
- RTSP/ONVIF stream support on exact firmware version
- Simultaneous dual-stream access from laptop
- Actual FPS under streaming mode (spec vs reality)
- Stereo synchronization behaviour
- Latency and frame drop characteristics
- Full cost for a pair + accessories

> [!WARNING]
> A camera that supports Wi-Fi is **not automatically suitable for stereo vision**. Synchronization of independent Wi-Fi cameras is a key unsolved risk.

---

## 7. Hardware Components (Registered/Planned)

| Component | Purpose |
|---|---|
| ESP32 WROOM-32 | Main controller: motors, sensors, comms |
| 2× TT DC geared motors | Differential drive (2WD) |
| TB6612FNG motor driver | Drive the two motors |
| 2× LM393 encoder sets | Wheel odometry |
| MPU6050 IMU | Angular velocity + acceleration |
| HC-SR04 ultrasonic | Front obstacle detection → stop trigger |
| 2× Wireless cameras (TBD) | Stereo vision pair |
| Battery + BMS + buck converter | Power |
| Chassis + mounting hardware | Mechanical structure |
| Laptop | All vision/mapping computation |

**Earlier budget estimate:** ~₹8,052 + 10% contingency = ~₹8,857 *(not verified — must recheck)*

---

## 8. Software Stack

| Layer | Tool |
|---|---|
| Vision & calibration | Python + OpenCV |
| Stereo correspondence | OpenCV StereoSGBM / BM |
| Depth & point cloud | OpenCV + Open3D or PCL |
| SLAM (future) | RTAB-Map (first choice), ORB-SLAM3 (later comparison) |
| ESP32 firmware | Arduino/PlatformIO (C/C++) |
| Communication | Wi-Fi (cameras → laptop), USB Serial or Wi-Fi (ESP32 ↔ laptop) |

---

## 9. Research / Technical Contribution Requirement

This is a **research project**, not just a build project. The team must:

1. Study existing stereo-vision and 3D-reconstruction methods
2. Identify their **limitations** in low-cost wireless setups
3. Propose and **experimentally validate** a meaningful improvement

**Candidate research directions** (not confirmed solutions):
- Confidence-based depth filtering
- Robust disparity estimation under noise
- Stereo calibration consistency improvement
- Low-light performance enhancement
- Adaptive matching for dynamic scenes

> [!IMPORTANT]
> No algorithm can be claimed as a contribution until it has been **implemented AND tested against a baseline**. The project must produce measurable, comparable results.

---

## 10. Development Stages (In Order)

```mermaid
flowchart TD
    A["1. Finalize & procure hardware"] --> B["2. Assemble rover + ESP32 motor control"]
    B --> C["3. Establish wireless camera connectivity"]
    C --> D["4. Receive both streams on laptop simultaneously"]
    D --> E["5. Test latency, FPS, synchronization"]
    E --> F["6. Stereo camera calibration"]
    F --> G["7. Implement stereo depth estimation"]
    G --> H["8. Generate & visualize 3D point cloud"]
    H --> I["9. Research contribution / accuracy improvement"]
    I --> J["10. Integrate movement + cameras + mapping"]
    J --> K["11. Experiments & documented results"]
```

---

## 11. Key Technical Risks

| Risk | Why It Matters |
|---|---|
| **Stereo synchronization** | Independent Wi-Fi cameras may not capture matching frames at the same moment → corrupted depth maps |
| **Camera calibration stability** | Cameras must stay rigidly mounted; any shift invalidates calibration |
| **Wi-Fi latency & frame drops** | Both streams must be stable enough for mapping |
| **Depth accuracy validation** | A point cloud can be generated and still be wrong; must test against known distances |
| **Mapping continuity** | Single-frame depth ≠ globally consistent 3D map; may need visual odometry or SLAM |
| **Power/electrical compatibility** | Stall current, driver ratings, battery voltage, electrical noise — all unverified |
| **Budget completeness** | Earlier estimate may be missing connectors, shipping, mounts, etc. |

---

## 12. The TRN / Navigation Research Thread (Background Context)

The earlier research thread explored **Terrain-Relative Navigation** (TRN) — directly inspired by NASA Perseverance and Chandrayaan-3 landers. Key ideas from this thread that may inform the final project:

- **Trust Gate:** Every visual localization fix gets a trust score based on match quality, geometric consistency, and agreement with odometry/IMU prediction. Suspicious fixes are rejected.
- **Extended Kalman Filter (EKF):** Fuses encoder + IMU dead-reckoning with visual corrections.
- **Operating Envelope:** Measure how performance degrades as a function of speed, lighting, and terrain texture.

The `updated Architecture and tech stack.txt` describes the **final system vision**: an autonomous rover that localizes itself, maintains a map, plans safe routes, and can return to its starting point. The V1 prototype is explicitly framed as a **budget-constrained validation stage** toward that autonomous system.

---

## 13. Version Roadmap

| Version | Description |
|---|---|
| **V1 (Current)** | Two wireless stereo cameras + ESP32 movement + laptop-only processing. No onboard computer. Full hardware < ₹10,000. |
| **V2 (Future)** | Onboard computer (e.g., Raspberry Pi or similar) for independent mapping + navigation. Laptop becomes optional monitor only. |

---

## 14. What Needs to Happen Next (Per Master Brief)

> [!IMPORTANT]
> **Before buying any hardware**, prove the wireless stereo-vision feasibility first.

1. Identify camera pairs that genuinely meet the 720p / 30 FPS / simultaneous-stream / stereo-suitability requirements
2. Verify dual-stream access works on a laptop
3. Measure actual latency, FPS, and synchronization behaviour
4. Run a stereo calibration test and depth estimation prototype
5. Validate depth output against known physical distances
6. Only after this: freeze camera choice and finalize the hardware quotation

---

## 15. Summary of What Still Needs Decisions

| Item | Status |
|---|---|
| Camera model selection | ❌ Not decided — TP-Link Tapo C120 is a candidate, needs verification |
| Full hardware quotation | ❌ Earlier estimate (~₹8,857) is unverified — must recheck every line |
| Research contribution direction | ❌ Several candidates, none chosen or validated |
| Communication protocol (ESP32 ↔ laptop) | ❌ Command format not finalized |
| Stereo SLAM framework | ❌ RTAB-Map recommended first, but not yet set up |
| Stereo calibration approach | ❌ Planned but not implemented |
| Budget completeness check | ❌ Connectors, shipping, mounts may be missing from estimate |

---

## 16. What Is Already Confirmed/Registered

| Item | Status |
|---|---|
| ESP32 WROOM-32 as main controller | ✅ Registered |
| 2WD differential drive (TT motors + TB6612FNG) | ✅ Registered |
| LM393 wheel encoders | ✅ Registered |
| MPU6050 IMU | ✅ Registered |
| HC-SR04 ultrasonic sensor | ✅ Registered |
| Two 720p cameras as stereo pair | ✅ Architecture decided |
| Laptop for all computation | ✅ Confirmed constraint |
| Python + OpenCV as software stack | ✅ Agreed |
| RTAB-Map as first SLAM target | ✅ Recommended |
| Budget ceiling ₹10,000 | ✅ Hard constraint |
