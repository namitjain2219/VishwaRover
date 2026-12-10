# Vishwa Rover: camera requirements

> **Decision (10 Dec 2026): the rover uses two Android phones running the IP Webcam app as its stereo cameras. No Tapo or other Wi-Fi cameras will be bought.** Both phones were tested streaming to the laptop on 10 Dec. The requirements below still apply to the phones: lock focus, exposure and white balance; turn stabilisation and HDR off; use the main 1× lens at the same resolution on both; mount them rigidly (landscape, same way round, lenses 15–17 cm apart); keep them on the same Wi-Fi as the laptop. They run on their own batteries, so the power section (8) needs nothing from the rover. Why the motors can carry them, and what changed: `Vishwa_Rover_Components_and_Project_Goal.pdf`, Part C.

**What this is:** every technical requirement the rover's two cameras must meet for the 3D map and the project's other goals. It doesn't name a product. Any camera that passes is acceptable: a Wi-Fi camera, an Android phone, a USB webcam streamed through a phone, an ESP32-CAM-class board, or something else.

**Not a requirement:** being a "CCTV" or security camera. Cloud recording, motion alerts, night-vision marketing, two-way audio, weatherproofing and app features don't count for or against a camera.

**Where the numbers come from:** the project brief (`01_Project Planning/Vishwa_Rover_Master_Project_Context_Brief.md`), `docs/ROADMAP.md`, `docs/mapping_system.md`, `config.yaml`, the chassis design (`03_Component Selection/Vishwa_Rover_Chassis_Design.html`) and the V3 components list.

**Priority:** **MUST** = the camera is rejected if it fails · **SHOULD** = strongly wanted; a failure needs a written reason · **NICE** = a bonus.

---

## 1. What the cameras are for

| Goal | What it needs from the cameras | Where in the project |
|---|---|---|
| **3D map + floor plan of a room** (main goal) | Two cameras side by side (stereo), sharp stills at each stop, a stable calibration | Phases 4–8 |
| **Depth accuracy that can be proven with numbers** | Enough pixels, a fixed lens, matched images | Task 6.4: ≤ 2 % error at ≤ 3 m |
| Live view while driving | A smooth, low-delay stream | Menu 4, control station |
| Measuring camera delay (LED sync test) | The cameras can see the ESP32's LED; frame rate high enough to time the blink | Task 4.4, menu 5 |
| Stop-and-shoot recording | Fresh frames after the rover stops; reconnects by itself | Task 4.5, `capture/record_run.py` |
| Stereo vs ultrasonic cross-check | The cameras see the area the HC-SR04 points at | Task 6.5 |
| Wide obstacle view, frontiers, change detection, measuring tape | Depth maps from the same stereo pair | Phases 9–11 |

---

## 2. Project rules every camera option must respect

| ID | Requirement | Priority | Source |
|---|---|---|---|
| R-1 | **Two cameras** used together as a stereo pair, both usable at the same time | MUST | Brief §3 |
| R-2 | **Wireless:** pictures reach the laptop over Wi-Fi | MUST | Brief rule 3–4 |
| R-3 | **No USB data cable from the cameras to the laptop** | MUST | Brief rule 5 |
| R-4 | The laptop does all heavy processing; the rover has **no onboard computer** (a phone used only as a camera or streamer needs the mentor's written OK) | MUST | Roadmap locked decisions |
| R-5 | Whole rover, cameras included, **under ₹10,000**. The rest of the rover costs about ₹6,230 (V3 list), so the **pair plus its power and mounting parts must cost ≤ about ₹3,700** | MUST | Brief §7, V3 list |
| R-6 | Cameras face forward and are fixed. **No pan/tilt (PTZ) or motorised parts** | MUST | Brief rule 12 |
| R-7 | Prove one camera works (stream, settings, calibration) **before buying the second** | SHOULD | Brief "prove feasibility first" |

---

## 3. Image and optics (for 3D mapping)

### How much resolution is enough
Depth error grows with distance squared: **error ≈ Z² × 0.5 px ÷ (f × B)**, where Z = distance (m), B = spacing between the cameras (m), and f = focal length in pixels = (image width ÷ 2) ÷ tan(horizontal FOV ÷ 2).

Hitting the project target (**≤ 2 % at 3 m**, i.e. ≤ 6 cm) with B = 0.15 m needs **f ≥ 500 px**. Aim for **f ≥ 1,000 px** so there's margin for real-world losses (blur, compression, imperfect calibration).

| Image width × horizontal FOV | f (px) | Error at 3 m | Meets target? |
|---|---|---|---|
| 1280 px (720p) × 100° | ≈ 540 | ≈ 5.6 cm | Barely (no margin) |
| 1920 px (1080p) × 90° | ≈ 960 | ≈ 3.1 cm | ✅ Yes |
| 1920 px (1080p) × 70° | ≈ 1,370 | ≈ 2.2 cm | ✅ Comfortably |
| 2560 px (2K) × 103° | ≈ 1,020 | ≈ 3.0 cm | ✅ Yes |
| 4000 px (12 MP still) × 70° | ≈ 2,860 | ≈ 1.0 cm | ✅ Excellent |

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| I-1 | Resolution of the stream used for mapping **≥ 1280 × 720**; **1920 × 1080 or more** recommended | MUST (720p) / SHOULD (1080p) | Preview window (menu 4) shows the frame size |
| I-2 | **Focal length in pixels f ≥ 500 px** at the mapping resolution; ≥ 1,000 px recommended (use the table above, or read it from the calibration report) | MUST / SHOULD | `stereo_params.yml` after calibration |
| I-3 | Horizontal field of view **60–100°**. Wider than about 110° (fisheye) is allowed only with `calibration.model: rational` and costs accuracy | SHOULD | Spec sheet, or calibration |
| I-4 | **Fixed focus, or focus that can be locked.** Autofocus must be OFF while mapping | MUST | Lock it, take 10 frames moving close and far: the sharpness score must stay the same per distance |
| I-5 | **No optical image stabilisation (OIS)** and **no digital/electronic stabilisation** (both move or crop the image, which breaks calibration) | MUST (digital) / SHOULD (OIS) | Spec sheet; OIS can't be turned off, so prefer phones without it |
| I-6 | **Exposure, gain and white balance can be locked**, and set the same on both cameras | SHOULD | Lock them; the brightness of a still scene must not drift over 1 min |
| I-7 | **No hidden image changes:** HDR, "AI scene", beauty, auto-rotate, lens-distortion correction toggling on its own, digital zoom: all OFF or absent | MUST | Settings menu |
| I-8 | Both cameras **the same model** with the same settings (identical images match better) | SHOULD | — |
| I-9 | Picture still usable in normal indoor light (about 200–300 lux) without visible noise smearing fine texture | SHOULD | Preview indoors; the sharpness score stays stable |
| I-10 | Compression keeps fine texture: MJPEG/JPEG quality ≥ 85, or H.264 at ≥ 4 Mbps for 1080p | SHOULD | Zoom into a saved PNG: carpet or wood grain still visible |
| I-11 | Same resolution and settings used for **calibration and mapping** (calibration is only valid at the resolution it was made at) | MUST | Process rule |

---

## 4. Wireless streaming

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| W-1 | Each camera gives a **network stream OpenCV can open:** `rtsp://…` (H.264/H.265), `http://…` MJPEG, or an HTTP JPEG snapshot URL. This plugs straight into `cameras.left_source` / `right_source` in `config.yaml` | MUST | `python -m capture.preview` shows the picture |
| W-2 | **No mandatory cloud login or app-only viewing.** A local stream must work without internet | MUST | Unplug the router's internet; the stream still plays |
| W-3 | Works on **2.4 GHz Wi-Fi** (the ESP32 only speaks 2.4 GHz, and everything shares one network) | MUST | — |
| W-4 | **Both streams at once** on the same network without dropping: total bandwidth comfortably under what the network carries (about 2 × 4 Mbps H.264, or 2 × 10–15 Mbps MJPEG at reduced fps) | MUST | Menu 4 for 10 min: no freezes, low `reconn` count |
| W-5 | Works without a router if needed: can join a **phone hotspot** or travel router | SHOULD | Test with a hotspot |
| W-6 | Keeps a **fixed IP address** (DHCP reservation on the router, or static IP in the camera/app) | SHOULD | Same address after a reboot |
| W-7 | **Reconnects by itself** after Wi-Fi drops; our code reconnects after `stale_s` = 3 s | MUST | Turn Wi-Fi off/on: the picture returns within about 10 s |
| W-8 | **Range ≥ 15 m indoors** (explore radius `GEOFENCE_M` = 10 m plus margin), and the picture still arrives at the weak-signal limit | MUST | Walk the camera 15 m away through a door |
| W-9 | **Live-view delay ≤ 1 s** (frame `age` in the preview) | SHOULD | Menu 4 `age` value |
| W-10 | **Mapping stream frame rate ≥ 5 fps** (stop-and-shoot takes 3 frames after a 0.3 s settle and keeps the sharpest). **Live view ≥ 10 fps.** The brief's 30 fps target is NICE | MUST (5) / SHOULD (10) / NICE (30) | Menu 4 `fps` value |
| W-11 | A **second, lighter stream** (lower resolution) for live view while driving | NICE | `preview_stream` in `config.yaml` |
| W-12 | Login details stay out of GitHub (stored in `secrets.yaml`) | MUST | `git status` never shows them |

### 4a. Ways to make the camera wireless (all allowed if they pass W-1 to W-12)

| Way | Chain | Notes |
|---|---|---|
| Built-in Wi-Fi camera | Camera → Wi-Fi → laptop (RTSP) | Simplest. Check RTSP exists on that exact model and firmware |
| Android phone's own camera | Phone camera → app (e.g. IP Webcam) → Wi-Fi → laptop (HTTP MJPEG or JPEG) | Best image per rupee if the phones are free. Lock focus and exposure in the app |
| **USB webcam streamed through a phone** | Webcam → USB OTG cable → Android phone → USB-camera app with an IP/RTSP server → Wi-Fi → laptop | See 4b. Allowed: the USB link is camera-to-phone, not camera-to-laptop (R-3) |
| ESP32-CAM-class board | Camera chip → ESP32 → Wi-Fi → laptop (HTTP MJPEG or JPEG) | Cheap and light; the brief asks for better than a basic ESP32-CAM, so it needs the mentor's OK |

### 4b. Extra requirements for the USB webcam through a phone path

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| U-1 | The phone supports **USB OTG and USB video (UVC)** | MUST | Plug in the webcam with an OTG adapter; a USB-camera test app shows the picture |
| U-2 | The webcam is **UVC-compliant** (driverless) and outputs **MJPEG at ≥ 1280 × 720** (raw YUY2 at 1080p is too big for the phone to pass on smoothly) | MUST | Webcam spec, or the app's format list |
| U-3 | The phone app can **serve the webcam as a network stream** (HTTP MJPEG or RTSP) that passes W-1 | MUST | `python -m capture.preview` opens it |
| U-4 | The webcam allows **manual or locked focus and exposure** (many cheap webcams are fixed-focus, which is good) | MUST | App settings |
| U-5 | **Power:** the webcam draws about 0.25–0.5 A from the phone. The phone must run ≥ 60 min, or be charged while in OTG mode (OTG + charge Y-cable from the rover's 5 V rail) | MUST | 60-min streaming test |
| U-6 | The OTG cable and connector are **strain-relieved and can't unplug** on bumps | MUST | Shake test |
| U-7 | Two phones + two webcams, since each phone handles one webcam reliably | MUST | — |

> Note: if a phone is used anyway, its **own** rear camera is usually sharper than a budget webcam. Compare both before choosing.

---

## 5. Timing and synchronisation

The rover **stops before every photo** (`docs/mapping_system.md`), so the two cameras do **not** need to fire at exactly the same instant.

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| T-1 | Each frame can be **timestamped on arrival** at the laptop (our code does this; the camera must not deliver frames in bursts or out of order) | MUST | Menu 4: `age` rises and falls smoothly |
| T-2 | **Camera delay is stable:** varies by less than about ±100 ms during a session, so the LED sync test result stays valid | SHOULD | LED sync test (menu 5) run twice gives similar numbers |
| T-3 | Frame rate **≥ 10 fps** during the LED sync test, so one frame lasts ≤ 100 ms and the blink can be timed | SHOULD | Menu 5 |
| T-4 | No frame is older than the rover's stop: after a stop, a **fresh frame arrives within 1 s** | MUST | Stop-and-shoot run (menu 6) saves no blurred pairs |
| T-5 | Hardware-synchronised shutters | NICE | Not needed for stop-and-shoot |

---

## 6. Calibration and stability

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| C-1 | Stereo calibration reaches **reprojection error < 0.5 px** (`calibration.max_rms_px`) | MUST | Menu 8 → report |
| C-2 | After rectification the same point is on the same row within **0.5 px** (`max_row_error_px`) | MUST | Menu 10 health check |
| C-3 | The computed spacing matches the **ruler-measured spacing within ±3 mm** | MUST | Calibration report vs `measured_baseline_mm` |
| C-4 | The calibration **stays valid** after a 15-minute drive on the floor (health check still passes) | MUST | Menu 10 before and after a run |
| C-5 | Lens distortion modelled well by the standard (5-number) or rational (8-number) model | MUST | C-1 passes |

---

## 7. Mechanical and mounting (fits the rover)

| ID | Requirement | Priority | Source / check |
|---|---|---|---|
| M-1 | **Bolts rigidly** to the aluminium camera bar: a screw thread (¼"-20 tripod or M3/M4) or a clamp that bolts on. No slide-in slots, suction cups or tape alone | MUST | Roadmap 1.6, 4.6 |
| M-2 | Two cameras fit **150 mm apart (lens to lens; allowed 100–200 mm)** on a **240 mm bar**, so each body is about ≤ 90 mm wide at the bar | MUST | Chassis design |
| M-3 | Lens height about **235–250 mm** above the floor (`camera_mount.height_m`), both at the same height within 1 mm | MUST | Ruler |
| M-4 | Tilt adjustable to **about 10° down** and **lockable**, identical on both | SHOULD | Chassis design, `pitch_deg` |
| M-5 | **Mass ≤ 250 g per camera** with its mount (it sits high and raises the centre of gravity; tilt safety stops at 25°) | SHOULD | Kitchen scale |
| M-6 | Survives rover vibration and small bumps (no loose internal parts, no camera that can be knocked out of line by its own cable) | MUST | Shake test, then health check |
| M-7 | Nothing (cables, rover body, the other camera) in the field of view | MUST | Preview |
| M-8 | Both cameras can see the **ESP32 LED** (GPIO 2) or an added LED placed in view, for the sync test | SHOULD | Menu 5 |
| M-9 | Both cameras see the floor area **0.5 m+ ahead** where the HC-SR04 points (stereo vs ultrasonic check) | SHOULD | Preview with an object at 0.5 m |

---

## 8. Power

The rover has a **2S battery (7.4–8.4 V, 2500 mAh ≈ 18.5 Wh)**, a **5 V / 3 A UBEC** (ESP32 + logic + cameras) and a **6 V XL4015 rail** (servos only).

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| P-1 | Runs on the **5 V rail**, OR on its own battery for **≥ 60 min**, OR through a small converter that is counted in the budget (e.g. MT3608 boost to 9 V) | MUST | Label or spec; measure |
| P-2 | **Both cameras together draw ≤ 2.5 A at 5 V** (the UBEC also feeds the ESP32: about 0.25 A, 3 A limit) | MUST | USB power meter |
| P-3 | Power **≤ 3 W per camera** (2 × 6 W = 12 W would use about 65 % of the 18.5 Wh battery per hour) | SHOULD | USB meter |
| P-4 | Cameras **boot and stream within 60 s** of power-on and survive brief voltage dips when the motors start | MUST | Power-cycle test with motors running |
| P-5 | Power connector is **locking or strain-relieved** | SHOULD | Shake test |

---

## 9. Software compatibility

| ID | Requirement | Priority | How to check |
|---|---|---|---|
| S-1 | Opens in **OpenCV 4.11 with the FFmpeg backend** on Windows (what `capture/camera.py` uses) | MUST | Menu 4 |
| S-2 | The stream doesn't need a vendor SDK or a browser plugin | MUST | — |
| S-3 | Settings (focus, exposure, resolution) **stay put after a reboot** or can be set again quickly from the laptop | SHOULD | Reboot test |
| S-4 | Full-resolution still snapshot by URL (e.g. `/photo.jpg`) for higher-quality mapping stills | NICE | Needs a small code addition to `capture/` |

### Config values to set once the cameras are chosen (`config.yaml`)
- `cameras.left_source` / `right_source` (stream URLs) or the Tapo details in `secrets.yaml`.
- `calibration.measured_baseline_mm`: ruler distance between the lenses.
- `calibration.model`: `standard`, or `rational` if the horizontal FOV is over about 100°.
- `depth.num_disparities`: must be **≥ f × B ÷ min_depth_m**, rounded up to a multiple of 16. With f = 1,000 px, B = 0.15 m and `min_depth_m` = 0.5 m that is **304**. The current value of 128 only reaches about 1.2 m, so raise it or raise `min_depth_m`.
- `mapping.camera_mount`: `left_m` = half the measured spacing (currently 0.06, which assumes 120 mm), plus `forward_m`, `height_m` and `pitch_deg` from tape measurements.

---

## 10. Acceptance test: before buying the second camera

Run with **one** camera (both `left_source` and `right_source` pointing at it) unless noted.

| # | Test | Pass when | Requirements covered |
|---|---|---|---|
| 1 | Open the stream in menu 4 | Picture appears; resolution ≥ 720p | W-1, S-1, I-1 |
| 2 | Disconnect the internet from the router | Stream keeps playing | W-2 |
| 3 | Stream for 10 min | No freeze; `fps` ≥ 5 (mapping) / ≥ 10 (preview); `age` ≤ 1 s | W-4, W-9, W-10 |
| 4 | Wi-Fi off and on | Picture returns within 10 s by itself | W-7 |
| 5 | Lock focus and exposure; move a book from 0.5 m to 3 m | Settings stay locked; picture stays sharp across the range | I-4, I-6 |
| 6 | Walk the camera 15 m away through a door | Stream still arrives | W-8 |
| 7 | Measure current with a USB meter | Within P-1 to P-3 | P-1 to P-3 |
| 8 | Weigh it with its mount; bolt it to a bar and shake | ≤ 250 g; doesn't move | M-1, M-5, M-6 |
| 9 | (Two cameras) calibrate with 25–30 board pairs | RMS < 0.5 px; baseline within ±3 mm | C-1 to C-3 |
| 10 | (Two cameras) box at 1 / 2 / 3 m, 5 pairs each | Depth error ≤ 2 % at ≤ 3 m | Task 6.4 |
| 11 | (Two cameras) drive 15 min, then health check | Still passes | C-4 |

---

## 11. Candidate check (December 2026)

✅ meets · ⚠️ partly / must test · ❌ fails

| Requirement | Tapo C100 (1080p) | Tapo C110 (3 MP) | Tapo C120 (2K) | 2 Android phones (own camera) | USB webcam + phone | ESP32-CAM OV5640 |
|---|---|---|---|---|---|---|
| Resolution / f (I-1, I-2) | ✅ 1080p | ✅ 3 MP | ✅ 2K (wide 103°) | ✅✅ 1080p video, 12 MP stills | ⚠️ 720p webcam is borderline | ✅ 5 MP stills, lower video |
| Focus lockable (I-4) | ✅ fixed lens | ✅ fixed lens | ✅ fixed lens | ⚠️ lock in the app | ✅ if fixed-focus | ⚠️ check: avoid autofocus modules |
| No OIS / stabilisation (I-5) | ✅ | ✅ | ✅ | ⚠️ depends on model | ✅ | ✅ |
| Lock exposure / WB (I-6) | ⚠️ limited in the Tapo app | ⚠️ limited | ⚠️ limited | ✅ | ⚠️ depends on app | ✅ in firmware |
| Local stream (W-1, W-2) | ⚠️ RTSP via camera account: test | ⚠️ same | ⚠️ RTSP support varies by region: test | ✅ HTTP | ⚠️ depends on app | ✅ HTTP |
| Power (P-1 to P-3) | ⚠️ probably 9 V: needs a boost | ⚠️ 9 V / 0.6 A: needs a boost | ✅ 5 V / 1 A | ✅ own battery or 5 V | ⚠️ phone battery + OTG | ✅ 5 V, about 1 W |
| Mounting and mass (M-1, M-5) | ✅ | ⚠️ 240 g | ✅ | ⚠️ needs sturdy clamps | ⚠️ two cables per side | ✅ about 15 g |
| Project rules (R-3 to R-5) | ✅ | ✅ | ❌ ≈ ₹3,835 each, breaks the budget | ⚠️ mentor OK (phone = computer?) | ⚠️ mentor OK | ⚠️ mentor OK (brief prefers better than ESP32-CAM) |
| Availability (Dec 2026) | ✅ some sellers | ❌ out of stock | ✅ Amazon | Depends on borrowing | ✅ | ✅ |
| Approx. pair cost | ≈ ₹2,600–4,000 + boosts | — | ≈ ₹7,700 | ₹0 if borrowed | ≈ ₹1,600–2,000 + OTG parts (phones borrowed) | ≈ ₹2,400 + programmer |

**Final choice (10 Dec 2026): 2 × borrowed Android phones (IP Webcam), ideally the same model without OIS.** The Tapo options above are kept only as a record of the comparison; none will be bought.

---

*Prepared by Member 4 (mapping/software).*
