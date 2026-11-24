# Vishwa Rover — 7-Day Procurement & Task Plan
Group 04, CS-F · v2, 24 Nov 2026: independent-work version · Day 1 = Wed 25 Nov, Day 7 = Tue 1 Dec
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
⚠️ **No file links the names to member numbers.** The members are Namit Jain (16), Viraj Nandanwar (17), Tejal Narkhede (18), Mahesh Navle (19) and Navneet Garg (20). Fill this in before sharing.

| # | Name | Domain |
|---|---|---|
| M1 | ______ | Mechanical: chassis, camera bar, fasteners, test arena |
| M2 | ______ | Embedded & power: ESP32, TB6612FNG, 2S pack, charger, 2× UBEC, switch/fuse |
| M3 | ______ | Cameras & Wi-Fi: 2× Tapo C120, network, camera harness, checkerboard |
| M4 | ______ | 3D mapping & laptop software + HC-SR04 ultrasonic stop* |
| M5 | ______ | IMU, encoders, interface parts, pin map, integration & test plan |

*The role list puts the HC-SR04 under M5. The 16 Nov Design Note gives it to M4, and this plan keeps it with M4.

## How this plan keeps everyone independent
Every cross-member value is **frozen on Day 1** in the table below, and taken from the existing project docs. Nobody waits for anyone else. If someone finds a value is wrong, they post it and the owner updates the table, but everyone keeps working on the frozen value until Day 7.
The BOM isn't collected by one person. **Each member fills in their own rows** of `03_Component Selection/BOM_V2.xlsx` (same columns as V1). It is reviewed together on Day 7.

**Day-1 freeze table** (posted in the group and saved as `01_Project Planning/Interface_Freeze.md`)
| Shared item | Frozen value (source) | Owner if it changes |
|---|---|---|
| Motors / wheels | Standard yellow TT gear motor 3–6 V, 65 mm wheel, 20-slot encoder disc (BOM V1 kit, Design Note) | M1 |
| Pin map | Motor 25/26/27 + 14/32/33, STBY 4, encoders 34/35, IMU 21/22, HC-SR04 18/39 (Component List PDF) | M5 |
| Power rails | Rail 1 = 5 V 3 A (ESP32, sensors, both cameras); Rail 2 = 6 V 3 A (motors) (BOM V1) | M2 |
| Telemetry / command / heartbeat format | As in M4's Software Architecture doc, p. 4–5 | M4 |
| Units / frames | cm, degrees on the wire; x forward, y left, CCW positive; home (0,0,0) | M4 |
| Network | One 2.4 GHz network; ports: RTSP 554, telemetry UDP 5005, commands UDP 5006, heartbeat UDP 5007 (ports chosen on Day 1, change only by M3) | M3 |
| Camera mount | Bar has **slotted holes** so any camera ≤ 100 mm wide fits; baseline adjustable 8–12 cm | M1 |
| Budget | Whole rover < ₹10,000, laptop excluded | All |

---

## D. Member-wise tasks (WhatsApp-ready, ~16 h each, no blocking dependencies)

### 🔧 M1 — Mechanical & Hardware (~16 h)
1. **[High, 3 h]** **Chassis.** Compare the BOM V1 kit (Voltomni, ₹329) with ≥ 2 other kits that match the frozen motor/wheel/disc spec. For each, record plate size, motor type, wheel Ø, disc slots, caster and price + link. **Done when:** a table with one choice and its link is posted.
2. **[High, 4 h]** **Camera bar drawing.** An aluminium strip with slotted holes for an 8–12 cm baseline, 20–30 cm high, tilted ~15° down, and no plastic clips. Get a fabrication quote from a local shop. **Done when:** a dimensioned drawing and the quote are posted.
3. **[Med, 3 h]** **Rover top-view layout.** Find each part's dimensions yourself from the BOM V1 listings. Place the battery, ESP32, driver, 2× UBEC, breadboard, HC-SR04 (front centre, 5–10 cm high) and the camera bar, with the weight over the drive wheels. **Done when:** the sketch is posted.
4. **[Med, 2 h]** **Fastener list** with counts and prices: M3 standoffs, screws, nuts, cable ties, battery strap, rubber feet. **Done when:** the rows are added to BOM_V2.
5. **[Med, 3 h]** **Test arena + overhead camera stand design.** A 1.0 × 0.8 m board with textured and featureless zones, a stand that holds a phone/camera straight down over the arena, and a material list with cost. **Done when:** the drawing and cost are posted.
6. **[Low, 1 h]** **Assembly checklist:** wheel Ø measured with calipers, wheelbase measured, bar flex test.

### ⚡ M2 — Embedded Systems & Power (~16 h)
1. **[High, 3 h]** **Driver check.** Find the stall current of a standard TT motor (datasheet or seller, with source) and compare it with the TB6612FNG rating (1.2 A continuous / 3.2 A peak per channel). If it's marginal, propose one alternative. **Done when:** a written verdict with its source is posted.
2. **[High, 3 h]** **Power budget.** Look up the current of every load yourself, including the Tapo C120's rated power from TP-Link's spec. Check each rail against 3 A and the total against the battery's 5 A. Estimate runtime. **Done when:** the table is posted with pass/fail for each rail.
3. **[High, 2 h]** **Battery/charger check:** connector types, BMS, 8.4 V CC/CV match, plus one fallback (2× 18650 + BMS). **Done when:** it is confirmed in writing.
4. **[High, 3 h]** **Power + wiring schematic:** battery → switch → fuse → UBECs → loads, common ground, 470–1000 µF on the motor supply, and the frozen pin map. **Done when:** the schematic PDF is posted.
5. **[Med, 1 h]** **Switch, fuse (rating) and power wire** selection. **Done when:** the rows are added to BOM_V2.
6. **[Med, 4 h]** **ESP32 firmware skeleton** written against the frozen formats: UDP commands, JSON reply, 0.5 s timeout → stop, encoder-move/PID placeholders, telemetry sender. **Done when:** it compiles and is pushed to `05_Software & Code/esp32_firmware/`.

### 📷 M3 — Camera & Wireless (~16 h)
1. **[High, 3 h]** **Tapo C120 verification** from official TP-Link pages: local RTSP without the cloud, stream1/2 resolution and fps, IR/night mode forced off, size and weight. **Done when:** a spec sheet with source links is posted.
2. **[High, 3 h]** **Sellers:** ≥ 3, each with checkout price incl. GST and shipping, warranty and hardware version. Check whether the ₹2,099 listing is genuine. **Done when:** the table is posted and BOM_V2 rows filled.
3. **[High, 2 h]** **Wireless alternative** (e.g. two Android phones with an IP-webcam app, or another RTSP camera), compared on cost, RTSP, exposure lock and power. Not USB webcams: they break the wireless-only rule. **Done when:** a recommendation is posted.
4. **[High, 3 h]** **RTSP capture script** (Python + OpenCV): one thread per stream, keeps only the newest frame, reconnects after 2 s with no frames, and logs timestamps and dropped frames. Test it now with your phone running an IP-webcam app. **Done when:** the script is pushed to `05_Software & Code/vision_and_slam/camera_stream/` with a 1-min test log.
5. **[Med, 2 h]** **Network sheet:** router vs hotspot, static IP plan, frozen ports, RTSP URL format.
6. **[Med, 2 h]** **Camera power harness + checkerboard spec** (8×6 inner corners, square size in mm, matte, rigid board), priced in BOM_V2.
7. **[Low, 1 h]** **Camera acceptance test** for when the first unit arrives. Rule: buy one camera first, and buy the second only after it passes.

### 🖥️ M4 — 3D Mapping & Software (~16 h)
1. **[High, 2 h]** **Laptop check + setup:** RAM ≥ 8 GB, 2.4 GHz Wi-Fi, a Python 3.11 venv with opencv-contrib, open3d, numpy, scipy, pyyaml, matplotlib and pytest, plus `requirements.txt` in the repo.
2. **[High, 2 h]** **HC-SR04:** choose between HC-SR04 and HC-SR04P (3.3 V), give 2 links, fill the BOM_V2 row, and write a standalone, non-blocking `.ino` module (ISR, 5-sample median, 15/25 cm hysteresis) that M2 merges later, after hardware arrives.
3. **[High, 2 h]** **`config.yaml` + `schemas.py`** implementing the frozen formats (field names, types, units).
4. **[High, 4.5 h]** **Stereo pipeline on public data** (Middlebury/KITTI pairs): rectify → CLAHE → SGBM + WLS → mask → point cloud → filter. **Done when:** it outputs a `.ply` and the valid-pixel %.
5. **[High, 4.5 h]** **ICP + trust filter on synthetic clouds:** 3 gates. Injected false jumps must be rejected and normal steps accepted, checked with pytest.
6. **[Med, 1 h]** **Mapping core recommendation** for the guide: Open3D ICP vs RTAB-Map, with reasons.

### 🧪 M5 — Sensors, Integration & Testing (~16 h)
1. **[High, 3 h]** **IMU + encoders.** MPU6050 (GY-521): 3.3 V, I2C 0x68, 2 links. LM393 slot sensor: slot width vs a standard TT 20-slot disc, cm/tick on a 65 mm wheel, 3.3 V output. **Done when:** the spec table and BOM_V2 rows are filled.
2. **[High, 2 h]** **Supporting parts** with quantities and prices: 1 kΩ/2 kΩ, 1000 µF ≥ 16 V, 0.1 µF, breadboard, jumpers, headers (all missing from BOM V1).
3. **[High, 2 h]** **Interface sheet:** for every signal, record pin, voltage level, pull-up and interrupt use, and check the frozen pin map for clashes.
4. **[Med, 2 h]** **Packet-validation test suite** (pytest) written from the frozen formats: malformed, stale (> 1 s), duplicate and out-of-order packets must be rejected. Push it to `05_Software & Code/tests_and_simulation/`.
5. **[Med, 4 h]** **Integration & test plan** for when parts arrive: bench order (power → ESP32 → motors → encoders → IMU → US → telemetry → cameras), with a pass criterion for each test.
6. **[Low, 2 h]** **Literature reconciliation:** merge the 15 / 20 / 25-paper matrices into one final matrix.
7. **[Low, 1 h]** **Day 1:** create the BOM_V2.xlsx template from V1. **Day 7:** check the total against ₹10,000.

---

## E. 7-day roadmap (restarted: Day 1 = Wed 25 Nov, Day 7 = Tue 1 Dec)
| Day | What happens | Meeting |
|---|---|---|
| 1 | **45-min kick-off:** fill in names, settle the HC-SR04 owner, post the freeze table. M5 shares the BOM_V2 template. Everyone starts task 1 | Kick-off |
| 2–6 | Everyone works through their own list in order. Nothing waits on another member | 9 pm: one-line WhatsApp status each (done / doing / blocked) |
| 4 | M3 posts the camera price verdict. It changes nobody's work, but it decides the Day 7 order | — |
| 6 | Every member's BOM_V2 rows filled, code pushed to GitHub | — |
| 7 | **Joint review (1 h):** check the BOM total, any freeze-table changes, the camera go/no-go. Place the **phase-1 order** (1 camera + everything else) | Final review |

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

## I. Accountability checklist (tick in the group each evening)
| Member | Deliverable | Due | ✔ |
|---|---|---|---|
| All | Names, HC-SR04 owner, freeze table | D1 | ☐ |
| M1 | Chassis choice | D2 | ☐ |
| M1 | Camera bar drawing + quote | D3 | ☐ |
| M1 | Layout | D4 | ☐ |
| M1 | Fasteners | D5 | ☐ |
| M1 | Arena + stand design | D6 | ☐ |
| M1 | Assembly checklist | D6 | ☐ |
| M2 | Driver verdict | D2 | ☐ |
| M2 | Power budget | D3 | ☐ |
| M2 | Battery check | D3 | ☐ |
| M2 | Schematic | D4 | ☐ |
| M2 | Switch/fuse rows | D5 | ☐ |
| M2 | Firmware skeleton compiles | D6 | ☐ |
| M3 | C120 spec sheet | D2 | ☐ |
| M3 | Sellers + verdict | D4 | ☐ |
| M3 | Alternative | D4 | ☐ |
| M3 | RTSP capture script + log | D5 | ☐ |
| M3 | Network sheet | D5 | ☐ |
| M3 | Harness + checkerboard | D6 | ☐ |
| M3 | Acceptance test | D6 | ☐ |
| M4 | Env + requirements | D1 | ☐ |
| M4 | HC-SR04 row + module | D2 | ☐ |
| M4 | Schemas | D3 | ☐ |
| M4 | Stereo `.ply` | D5 | ☐ |
| M4 | Trust-filter tests pass | D6 | ☐ |
| M4 | Core recommendation | D6 | ☐ |
| M5 | BOM_V2 template | D1 | ☐ |
| M5 | IMU/encoder table | D2 | ☐ |
| M5 | Supporting parts | D3 | ☐ |
| M5 | Interface sheet | D4 | ☐ |
| M5 | Packet tests | D5 | ☐ |
| M5 | Test plan | D6 | ☐ |
| M5 | Literature matrix | D6 | ☐ |
| All | BOM_V2 rows filled | D6 | ☐ |
| All | BOM approved, phase-1 order placed | D7 | ☐ |

*Files read: all 46 in `EDI Project` (research PDFs, first 2 pages only). The empty `Desktop\EDI PROJECT` folder was ignored. Image formulas in the BOM xlsx show `#NAME?` (they need internet), so the seller URLs were not extracted.*
