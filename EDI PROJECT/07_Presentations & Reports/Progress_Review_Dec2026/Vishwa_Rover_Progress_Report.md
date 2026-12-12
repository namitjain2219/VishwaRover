# Vishwa Rover: Progress Report (11 Dec 2026)

Status labels:
- **COMPLETED**: implemented and verified
- **IMPLEMENTED, NOT VERIFIED**: code written, but not checked on real hardware or real data
- **IN PROGRESS**
- **PENDING**
- **PROPOSED**

There are no percentages. Results from the simulator are reported as simulator results; they do not count as COMPLETED.

## Progress matrix

| Area | Status | Evidence / note |
|---|---|---|
| Literature review | COMPLETED | 25-paper matrix |
| System architecture | COMPLETED | V1 design locked (components doc, 10 Dec) |
| Hardware selection | COMPLETED | V3 component list |
| Sourcing | IN PROGRESS | Robu order (₹4,224) received and checked. Local MDF, aluminium, bearings and bolts are being bought. |
| Cameras (2 phones) | IN PROGRESS | Both streamed to the laptop on 10 Dec. Bar, mount and settings lock still to do. |
| Wireless link | IN PROGRESS | Phone video works. ESP32 Wi-Fi UDP is coded but not tested on the floor. |
| Stereo calibration | IMPLEMENTED, NOT VERIFIED | 0.13 px on synthetic images. Real calibration due 15 Dec. |
| Stereo depth | IMPLEMENTED, NOT VERIFIED | 0.62 % median error in the simulator. Real accuracy test due 17 Dec. |
| 3D mapping | IMPLEMENTED, NOT VERIFIED | Simulator room mapped: 68,751 points, 312,788 triangles. |
| Localization | IMPLEMENTED, NOT VERIFIED | Simulator: mean path error 5.5 cm, against 13.8 cm from wheels alone. |
| Navigation / return home | IMPLEMENTED, NOT VERIFIED | Navigator tested on synthetic grids and the simulator. ESP32 breadcrumbs are coded. |
| Motor control firmware | IMPLEMENTED, NOT VERIFIED | Board boots and reports telemetry. No motors are wired yet. |
| Mechanical chassis | PENDING | Module drawings due 12 Dec; rolling chassis due 17 Dec. |
| Dashboard | PENDING | Only a proposed mock-up exists. Due 21 Dec. |
| Integration | PENDING | Code freeze 24 Dec. |
| Testing | IN PROGRESS | 51/51 automated tests pass. All hardware tests are still to do. |
| V2 onboard computer | PROPOSED | After the EDI demo. |

**Counts across the 16 V1 areas:**

| Status | Areas |
|---|---|
| COMPLETED | 3 |
| IMPLEMENTED, NOT VERIFIED | 6 |
| IN PROGRESS | 4 |
| PENDING | 3 |

## Accomplishments
- The laptop pipeline works end to end in the simulator: capture → calibration → depth → trust-checked mapping → floor plan → route planning.
- A new route planner (`mapping/navigator.py`) turns the map into firmware moves. Example: the route home from frame 12 is `PT 32, PD 42 ×5`, 2.09 m.
- Firmware is uploaded to the ESP32, which boots and sends telemetry.
- Both phone cameras stream to the laptop.
- All Robu parts have been received.

## Current work (this week)
- Camera bar and phone mounts (13 Dec)
- Bench power and motor tests
- Module drawings
- Phone settings lock and LED sync test

## Remaining work, with owner and date

| Task | Owner | Date |
|---|---|---|
| Stereo calibration | Tejal | 15 Dec |
| Depth accuracy test | Tejal | 17 Dec |
| Rolling chassis | Mahesh | 17 Dec |
| Wiring harness | Navneet | 18 Dec |
| Floor safety tests | Viraj | 19 Dec |
| Live dashboard | Namit | 21 Dec |
| Motion calibration | Viraj | 21 Dec |
| Laptop explore + return home, engine choice | Namit | 22 Dec |
| Autonomy floor tests | Viraj + Namit | 23 Dec |
| Code freeze | Namit | 24 Dec |
| 20 validation runs | Viraj | 26 Dec |
| Evaluation | Tejal | 27 Dec |
| Report and backup video | — | 28 Dec |
| Demo | — | 30 Dec |

## Blockers and risks
- **The chassis is not built yet,** so no motion, odometry or autonomy can be tested on hardware. Mitigation: test the camera bar on a trolley first.
- **Phone IPs change between networks.** Mitigation: DHCP reservation.
- **Namit carries the whole coding load,** including the dashboard and the live autonomy loop. Mitigation: build on the simulator first.
- **Low light and textureless walls** reduce depth coverage.

## Unverified assumptions
- Pin map
- Wheelbase and track
- Battery endurance
- Mass of 2 kg or less
- Wi-Fi latency and range
- Real depth accuracy at a baseline of about 16 cm
