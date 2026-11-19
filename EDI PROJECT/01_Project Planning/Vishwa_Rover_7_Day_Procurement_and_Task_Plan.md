# Vishwa Rover — 7-Day Procurement & Task Plan
Group 04, CS-F · Prepared 19 Nov 2026 · Day 1 = Thu 20 Nov, Day 7 = Wed 26 Nov
Goal: by Day 7 the BOM is frozen and ready to order, and all work that doesn't need hardware is done.

---

## A. What the project is
A 2WD differential-drive rover. An ESP32 drives the motors and reads the encoders, IMU and ultrasonic sensor, then sends timestamped UDP telemetry. Two Wi-Fi cameras (Tapo C120 is the candidate) stream RTSP to a laptop. The laptop does everything heavy: stereo calibration, depth (StereoSGBM + WLS), point clouds (Open3D), ICP scan alignment, the **trust filter**, the 3D map / 2D grid, and logging.
The cameras are not synchronised, so V1 maps **stop-and-go**: drive 20–30 cm, stop, capture, align, check trust, then fuse.
The trust filter is the project's own contribution. It accepts an ICP pose only if fitness ≥ ~0.6, RMSE ≤ ~2 cm, and it differs from the wheel/IMU prediction by ≤ 15 cm / 10°.
Validation: a 1.0 × 0.8 m arena with an overhead ArUco camera as ground truth, and ≥ 10 runs per comparison.

## B. Latest decisions (source of truth: Mapping Design Note, BOM V1 xlsx, MSR deck, all dated 16–17 Nov)
**Final (locked):** ESP32 does control only · laptop does all processing · no onboard computer · wireless cameras only · budget **< ₹10,000** without the laptop · stop-and-go stereo · 2WD + caster.
**Superseded:** ₹8,000 budget (Component List PDF, 25 Oct), ₹12,000 (Review 1 report), USB webcams + USB extensions, ESP32-CAM, rocker-bogie, the 18650 shield, the terrain-mat/ESP32-CAM plan (Discussion Notes, 17 Oct), and the old role split in the Step-by-Step Plan (29 Oct).
**Still pending:** Tapo C120 confirmation · TB6612FNG vs real motor stall current · encoder disc fit · battery/charger connector · 5 V rail current budget · main mapping core (Open3D ICP vs RTAB-Map) · guide's approval of stop-and-go, of the trust filter as the contribution, and of the ₹10k budget.

**Document hierarchy**
- Latest: `Vishwa_Rover_EDI_Mid_Semester_Review_Block_Diagram.pdf` (17 Nov), `BOM_and_Provisional_Quotation_V1.xlsx`, `Mapping_Design_Note_StopAndGo_Stereo.pdf`, `Member 4 Docs/*` (16 Nov)
- Supporting: Handoff & Status Record (12 Nov), Master Context Brief, Hardware/Power Architecture txt, Review 1 report (pin map and test plan are still valid)
- Superseded: Component List & Budget Summary PDF, Step-by-Step Task Plan, Discussion Notes, Registration Form budget (₹8k), the Refined/Updated MSR copies, and `_Archive/`

## C. Team & domains
⚠️ **No file links the names to member numbers.** The members are Namit Jain (16), Viraj Nandanwar (17), Tejal Narkhede (18), Mahesh Navle (19) and Navneet Garg (20). Fill in the name column before sharing.

| # | Name | Domain |
|---|---|---|
| M1 | ______ | Mechanical: chassis, camera bar, fasteners |
| M2 | ______ | Embedded & power: ESP32, TB6612FNG, 2S pack, charger, 2× UBEC, switch/fuse |
| M3 | ______ | Cameras & Wi-Fi: 2× Tapo C120, router/hotspot, camera power harness, checkerboard |
| M4 | ______ | 3D mapping & software (laptop) + HC-SR04 ultrasonic stop* |
| M5 | ______ | IMU, LM393 encoders, level-shift/filter parts, prototyping supplies, integration & testing |

*The role list puts the HC-SR04 under M5. The 16 Nov Design Note and the M4 ultrasonic doc give it to M4. This plan keeps it with M4. Confirm this in the Day 1 meeting.

---

## D. Member-wise tasks (WhatsApp-ready)

### 🔧 M1 — Mechanical & Hardware
**Objective:** Freeze the chassis and a rigid camera-bar design so the parts can be ordered and fabricated.
1. **[High, 3 h, Day 1–2]** Pick the chassis. Compare the BOM V1 kit (Voltomni, ₹329) with ≥ 2 other 2WD acrylic kits. For each, record: plate size, motor type (TT 3–6 V), wheel Ø (BOM assumes 65 mm), encoder discs included (Y/N, slot count), caster type, and price + link. Recommend one. **Done when:** a comparison table with one choice and its link is posted.
2. **[High, 4 h, Day 2–4]** Draw the camera bar (paper/CAD, dimensioned). It must have an aluminium strip, a **8–12 cm baseline** with holes for 3 positions, a height of 20–30 cm, a ~15° downward tilt, and no plastic clips. Get C120 mounting dimensions from M3. Get a fabrication quote from a local shop. **Done when:** a PDF/photo drawing with a bill of the bar parts and a quote (₹) is posted.
3. **[Med, 3 h, Day 3–5]** Do a top-view layout sketch of the rover. Show where the battery, ESP32, driver, 2× UBEC, breadboard, HC-SR04 (front centre, 5–10 cm high, below the bar), and the camera bar sit. Mark the centre of mass over the drive wheels. **Done when:** the sketch is checked by M2 and M5.
4. **[Med, 2 h, Day 4–5]** Write the fastener list with counts: M3 standoffs (length), screws, nuts, cable ties, battery strap, rubber feet. Replace the ₹500 "allowance" line with real prices. **Done when:** the list is merged into the BOM.
5. **[Low, 2 h, Day 6]** Write an assembly sequence and mechanical test checklist: wheel Ø measured with calipers, bar flex test, wheelbase measured.
**Depends on:** M3 (camera size/weight), M2 (battery size).

### ⚡ M2 — Embedded Systems & Motor Control
**Objective:** Verify every power/driver rating and freeze the electrical design.
1. **[High, 3 h, Day 1–2]** Check the motor driver. Find the stall current of the chosen TT motor (seller, datasheet, or a typical figure with its source). Compare it with the TB6612FNG rating (1.2 A continuous / 3.2 A peak per channel). If it's marginal, list one alternative driver with its specs and price. **Done when:** a written verdict "TB6612FNG OK / replace with X" is posted, with its source.
2. **[High, 3 h, Day 1–3]** Do the power budget. Make a table of the current for each load on each rail: Rail 1 (5 V) = 2× C120 (figure from M3) + ESP32 (~250 mA peak Wi-Fi) + HC-SR04 + IMU + encoders; Rail 2 (6 V) = 2 motors at stall. Check each total against the UBEC 3 A rating, and the battery total against its 5 A max discharge. Estimate runtime from 5000 mAh. **Done when:** the table is posted with pass/fail for each rail.
3. **[High, 2 h, Day 2–3]** Check battery and charger compatibility: connector type (pack output and charger plug), BMS present, 8.4 V CC/CV match. Find one cheaper fallback (2× 18650 + 2S holder + BMS). **Done when:** connector types are confirmed in writing and any adapter is added to the BOM.
4. **[High, 3 h, Day 3–4]** Draw the power and wiring schematic (Fritzing/KiCad/hand-drawn). It covers: battery → switch → fuse (rating chosen) → 2 UBECs; the common ground; 470–1000 µF across the motor supply; and the ESP32/TB6612 pins from the frozen pin map (PWMA/AIN1/AIN2 = 25/26/27, PWMB/BIN1/BIN2 = 14/32/33, STBY = 4). **Done when:** the schematic PDF is posted and reviewed by M5.
5. **[Med, 4 h, Day 4–6]** Write firmware without hardware (it must compile in Arduino IDE/PlatformIO). Include: UDP command receive (`move dist_cm`, `turn deg`, `stop`) with JSON reply, the 0.5 s command timeout → stop, the encoder-target move skeleton with PID placeholders, and the telemetry packet format from the M4 architecture doc. **Done when:** the sketch compiles and is pushed to `05_Software & Code/esp32_firmware/`.
**Depends on:** M3 (camera current), M1 (motor model), M5 (sensor pins/current).

### 📷 M3 — Camera & Wireless Communication
**Objective:** Settle the camera decision. It is the biggest cost and the biggest risk.
1. **[High, 4 h, Day 1–2]** Verify the Tapo C120 from official TP-Link pages and support FAQs. Check: whether local RTSP works **without cloud/internet**, the stream1/stream2 resolution and fps, whether night/IR mode can be forced off, the power input (5 V, current draw in W/A), and mounting dimensions/weight. **Done when:** a one-page spec sheet with source links is posted, and the current figure goes to M2.
2. **[High, 3 h, Day 1–3]** Verify the price. Find ≥ 3 sellers with checkout price incl. GST and shipping, warranty and hardware version. Check whether the ₹2,099 Marketmix listing is genuine. **Done when:** a seller table is posted. If no legitimate seller is under ~₹2,500, raise it on Day 3.
3. **[High, 2 h, Day 2–3]** Compare ≥ 1 wireless alternative (e.g. two old Android phones with an IP-webcam app, which the Design Note suggests, or another RTSP camera). Compare on cost, RTSP support, exposure lock and power. ⚠️ The USB-webcam fallback in the role list breaks the wireless-only rule, so don't propose it unless the team formally reverses that rule. **Done when:** a comparison table with a recommendation is posted.
4. **[Med, 2 h, Day 3–4]** Plan the network: dedicated 2.4 GHz router vs phone hotspot, a static IP plan (cam L, cam R, ESP32, laptop), ports (RTSP 554, UDP telemetry/command ports agreed with M4), and the RTSP URL format. **Done when:** a network sheet is posted.
5. **[Med, 2 h, Day 4–5]** Specify the camera power harness: connector type on the C120, a USB cable from the 5 V UBEC (screw-terminal → USB-A female or direct), and lengths. Also the checkerboard: 8×6 inner corners, square size in mm, printed matte, mounted on foam board/acrylic. **Done when:** both lines are priced in the BOM.
6. **[Med, 2 h, Day 5–6]** Write the camera acceptance test for when 1 unit arrives: RTSP opens in VLC/OpenCV, delay measurement (phone stopwatch on screen), dropped frames over 5 min, focus/exposure stability. A purchase rule: **buy one camera first, buy the second only after it passes**.
**Depends on:** M1 (bar), M2 (rail), M4 (stream code).

### 🖥️ M4 — 3D Mapping & Software (+ ultrasonic)
**Objective:** Get the laptop pipeline running on recorded/synthetic data so it is ready the day the cameras arrive.
1. **[High, 2 h, Day 1]** Check the laptop: RAM (≥ 8 GB), CPU, free disk, 2.4 GHz Wi-Fi. Set up a Python 3.11 venv with opencv-contrib-python, open3d, numpy, scipy, pyyaml, matplotlib, pytest. **Done when:** `requirements.txt` is pushed and an import test passes.
2. **[High, 1 h, Day 1–2]** Finalise the ultrasonic part: HC-SR04 vs HC-SR04P (3.3 V, no divider needed). Give 2 seller links and prices. Pass the 1 kΩ/2 kΩ + 0.1 µF needs to M5. **Done when:** the model and link are in the BOM.
3. **[High, 4 h, Day 2–3]** Freeze the data contracts in `config.yaml` + `schemas.py`: telemetry, command/reply, heartbeat, scan `.npz` format, and units/frames (cm, deg, x forward, y left). Add a pytest that rejects missing/stale/duplicate/out-of-order packets. **Done when:** tests pass and M2 signs off on the packet fields.
4. **[High, 6 h, Day 3–5]** Build the stereo pipeline on public data (e.g. Middlebury/KITTI stereo pairs): rectify → CLAHE → StereoSGBM + WLS → confidence mask → point cloud → voxel/outlier filter. **Done when:** a script outputs a `.ply` and the valid-pixel % from a sample pair.
5. **[High, 5 h, Day 4–6]** Write ICP + the trust filter on synthetic clouds: Open3D point-to-plane ICP from a predicted pose, then the 3 gates (fitness, RMSE, pose difference). Add tests for injected false jumps (e.g. 40 cm / 30°), which must be rejected, and normal steps, which must be accepted. **Done when:** pytest passes and the accept/reject log is printed.
6. **[Med, 2 h, Day 5–6]** Recommend the mapping core (Open3D ICP vs RTAB-Map as main), with reasons, for the guide. Write the HC-SR04 firmware module (non-blocking ISR, median filter, 15/25 cm hysteresis) and hand it to M2 to merge. **Done when:** the note is posted and the `.ino` module compiles.
**Depends on:** M2 (telemetry fields), M3 (RTSP URL/ports).

### 🧪 M5 — Sensors, Integration & Testing
**Objective:** Finalise the sensor parts and own the integration and test plan.
1. **[High, 3 h, Day 1–2]** Check the IMU and encoders. MPU6050: pick the module (GY-521), confirm 3.3 V supply and I2C address 0x68, give 2 seller links. LM393 slot sensor: **check slot width against the encoder disc thickness from M1's chosen kit**, slots per disc → cm/tick for a 65 mm wheel, 3.3 V output OK for GPIO 34/35. **Done when:** a spec table with links is posted.
2. **[High, 2 h, Day 2–3]** Write the list of supporting parts with quantities: 1 kΩ/2 kΩ resistors, 1000 µF (≥ 16 V) + 0.1 µF capacitors, breadboard/perfboard, M-F/M-M jumpers, header pins. This replaces the missing lines in BOM V1 (see F). **Done when:** it is priced and merged.
3. **[High, 3 h, Day 3–4]** Build the master pin map and interface sheet. One table covering every signal: pin, voltage level, pull-ups, interrupt use. Cross-check that nothing clashes (encoders 34/35, IMU 21/22, US 18/39, motor 25/26/27/14/32/33/4). **Done when:** it is posted and approved by M2 and M4.
4. **[High, 3 h, Day 4–5]** **Consolidate the BOM** (BOM V2 xlsx). Merge all members' lines with model, specs, qty, checkout price incl. GST + shipping, link, compatibility status, and the total vs ₹10,000. **Done when:** BOM V2 is circulated by the evening of Day 5.
5. **[Med, 4 h, Day 5–7]** Write the integration and test plan for when parts arrive. Bench test order: power rails → ESP32 → motors → encoders → IMU → US → telemetry → cameras. Give each test a pass criterion (e.g. encoder repeatability ±1 tick over 10 runs, IMU 360° hand turn within ±5°). Also plan the arena (1.0 × 0.8 m) and the overhead ArUco camera setup. **Done when:** the plan PDF is posted.
**Depends on:** everyone's BOM lines by Day 4.

---

## E. 7-day roadmap
| Day | All members | Checkpoint |
|---|---|---|
| 1 (20 Nov) | Kick-off (30 min): assign names, settle HC-SR04 owner. M1 compares chassis; M2 checks motor/driver; M3 checks Tapo spec; M4 sets up laptop env; M5 checks IMU/encoders | Name table filled in |
| 2 | M1 picks chassis; M2 starts power budget (needs M3 current); M3 checks sellers; M4 settles US part; M5 checks encoder fit (needs M1 kit) | Each posts first findings |
| 3 | M1 camera bar; M2 battery/charger; M3 alternatives + **camera go/no-go**; M4 data contracts; M5 supporting parts list | **Review 1:** camera price and power budget pass/fail |
| 4 | Each member's domain BOM lines go to M5. M2 schematic; M3 network sheet; M4 stereo pipeline; M5 pin map | All BOM lines in by 8 pm |
| 5 | M5 issues BOM V2; M1 layout; M2 firmware; M3 harness + checkerboard; M4 ICP/trust filter | **Review 2:** BOM V2 total vs ₹10k |
| 6 | Fix BOM issues; M3 camera test procedure; M4 core recommendation; M5 test plan; M1 assembly checklist | Guide questions sent |
| 7 (26 Nov) | Final BOM approval, order **phase 1** (1 camera + everything else), push all docs/code | **Final review:** checklist (I) all ticked |

## F. Procurement checklist (from BOM V1, 12 Nov price snapshot — recheck before ordering)
| Component | Owner | Model | Key spec | Qty | Approx ₹ | Link | Status |
|---|---|---|---|---|---|---|---|
| Wi-Fi camera | M3 | TP-Link Tapo C120 | 4MP, H.264, ≤20 fps, 2.4 GHz, RTSP/ONVIF, 5 V | 2 | 2,099 ea (other seller 5,289) | Marketmix (in xlsx) | **Needs more research: price & RTSP unverified** |
| Chassis kit | M1 | 2WD acrylic kit | 2× TT 3–6 V, wheels, caster, encoder discs | 1 | 329 | Voltomni | Proposed |
| Camera bar + fasteners | M1 | Local fabrication | Al strip, 8–12 cm baseline | 1 | 500 (allowance) | — | **PENDING** quote |
| MCU | M2 | ESP32 DevKit V1 (WROOM-32) | Wi-Fi, 3.3 V logic | 1 | 419 | Robosix Lab | Proposed (fairly settled) |
| Motor driver | M2 | TB6612FNG | 1.2 A cont/ch | 1 | 139 | Robocraze | **PENDING** stall-current check |
| Battery | M2 | WATTNINE 7.4 V 5000 mAh 2S | BMS, 5 A max | 1 | 824 | Quartz | Proposed: check connector |
| Charger | M2 | WATTNINE 8.4 V 1.5 A CC/CV | — | 1 | 295 | Quartz | Proposed: check plug |
| UBEC | M2 | 5 V/6 V 3 A | Rail 1 5 V, Rail 2 6 V | 2 | 273 ea | Robodo | Proposed: check 5 V load |
| Switch, fuse, wire | M2 | — | — | 1 set | in allowance | — | **PENDING** |
| IMU | M5 | MPU6050 | I2C, 3.3 V | 1 | 141 | Robocraze | Proposed |
| Encoder sensor | M5 | LM393 slot module | slot width vs disc | 2 | 39 ea | RoboticsDNA | **PENDING** fit check |
| Ultrasonic | M4 | HC-SR04 (or HC-SR04P) | 5 V, 2–400 cm | 1 | 84 | Rytronics | Proposed |
| Resistors/caps | M5 | 1k/2k, 1000 µF, 0.1 µF | — | set | ~50–100* | — | **Missing from BOM V1** |
| Breadboard + jumpers | M5 | — | — | set | ~400–850* | — | **Missing from BOM V1** |
| Camera power harness | M3 | USB power cables | 5 V | 2 | ? | — | **Missing from BOM V1** |
| Checkerboard | M3 | 8×6 printed on rigid board | — | 1 | ? | — | **Missing from BOM V1** |
| Router | M3 | Phone hotspot / existing router | 2.4 GHz | — | 0 | — | Proposed |
| Shipping buffer | M5 | — | — | — | 500 | — | Allowance |

BOM V1 total: ₹8,053 + 10% = **₹8,858**. *The estimates for the missing lines come from the Design Note ranges. Adding them puts the build at ~₹9,300–9,800, leaving very little margin. **If the cameras cost more than ₹2,099 each, the build goes over ₹10k.**
**Shared parts (coordinate before ordering):** 5 V UBEC rail (M2 ↔ M3/M4/M5), chassis encoder discs (M1 ↔ M5), camera size (M3 ↔ M1), pin map (M2 ↔ M4 ↔ M5), telemetry format (M2 ↔ M4).

## G. Ready by Day 7
BOM V2 approved with links and checkout prices · camera go/no-go decided · power schematic + power budget · pin map / interface sheet · camera bar drawing · data contracts + tests · stereo + trust-filter code running on sample data · ESP32 firmware skeleton compiles · test & integration plan · risk list · guide questions sent · phase-1 order placed.

## H. Risks & gaps → fixes
1. **Camera price/RTSP is unverified** (the build fails at ₹5,289/camera). Fix: M3 verifies by Day 3. Fallback: phones as IP cameras. Buy one camera first.
2. **No name ↔ member mapping** in any file. Fix: settle it in the Day 1 meeting.
3. **HC-SR04 owner conflict** (M4 vs M5). Fix: confirm on Day 1.
4. **The USB-webcam fallback in the role list breaks the locked wireless rule.** Fix: drop it unless the team reverses the rule.
5. **RTAB-Map/ROS/RViz in the role list vs the Open3D-ICP core in the Design Note.** RTAB-Map needs synchronised stereo. Fix: M4 writes a recommendation on Day 6, and the guide decides.
6. **Budget inconsistency** across documents (₹8k / ₹10k / ₹12k). Fix: get the guide to confirm ₹10k.
7. **"Live" in the registered title vs stop-and-go.** Fix: ask the guide.
8. **Literature count inconsistency:** the MSR deck says 20 papers, the 15-paper matrix has 15, and the "25_Completed" matrix has only 10 filled. Fix: one member (suggest M5) reconciles them into one matrix. Low priority.
9. **Unverified ratings:** motor stall current, Tapo current draw, battery connector, encoder fit. These are covered by the M2, M3 and M5 tasks.
10. **`05_Software & Code` is empty and there's no Git repo.** Fix: M4 creates a GitHub repo on Day 1.

**Must wait for hardware:** motor/encoder/IMU calibration, RTSP delay measurement, stereo calibration, depth vs tape tests, arena benchmarks.

## I. Accountability checklist
| Member | Deliverable | Due | ✔ |
|---|---|---|---|
| M1 | Chassis comparison + choice | D2 | ☐ |
| M1 | Camera bar drawing + quote | D4 | ☐ |
| M1 | Layout sketch, fastener list, assembly checklist | D6 | ☐ |
| M2 | Driver verdict | D2 | ☐ |
| M2 | Power budget table | D3 | ☐ |
| M2 | Battery/charger check | D3 | ☐ |
| M2 | Power schematic | D4 | ☐ |
| M2 | Firmware skeleton compiles | D6 | ☐ |
| M3 | C120 spec sheet + current | D2 | ☐ |
| M3 | Seller table + go/no-go | D3 | ☐ |
| M3 | Alternative comparison | D3 | ☐ |
| M3 | Network sheet | D4 | ☐ |
| M3 | Harness + checkerboard spec | D5 | ☐ |
| M3 | Camera acceptance test | D6 | ☐ |
| M4 | Env + repo | D1 | ☐ |
| M4 | US part | D2 | ☐ |
| M4 | Data contracts + tests | D3 | ☐ |
| M4 | Stereo pipeline `.ply` | D5 | ☐ |
| M4 | Trust filter tests pass | D6 | ☐ |
| M4 | Core recommendation + US firmware | D6 | ☐ |
| M5 | IMU/encoder table | D2 | ☐ |
| M5 | Supporting parts list | D3 | ☐ |
| M5 | Pin map | D4 | ☐ |
| M5 | **BOM V2** | D5 | ☐ |
| M5 | Integration & test plan | D7 | ☐ |
| All | BOM approved, phase-1 order placed | D7 | ☐ |

*Files read: all 46 in `EDI Project` (research PDFs, first 2 pages only). The empty `Desktop\EDI PROJECT` folder was ignored. Image formulas in the BOM xlsx show `#NAME?` (they need internet), so the seller URLs were not extracted.*
