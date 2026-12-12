# Vishwa Rover: Change Log (audit of 11 Dec 2026)

All paths are relative to `EDI PROJECT/05_Software & Code/vishwa-rover-mapping/`. No working feature was removed, and menu items 1–21 are unchanged.

## Code
| File | Change | Why |
|---|---|---|
| `depth/stereo_depth.py` | Copies the caller's `DepthSettings` (`dataclasses.replace`) | The caller's object was being changed in place |
| `depth/stereo_depth.py` | Builds the WLS filter once in `__init__` | It was rebuilt on every frame |
| `depth/stereo_depth.py` | Moved a misplaced comment (min_texture vs auto_range) | Readability |
| `mapping/floorplan.py` | Added a closed set to A* | Stale heap entries were being expanded again |
| `mapping/floorplan.py` | Added `OccupancyGrid.from_saved()` | Rebuild a grid from `floorplan_grid.npy` and `report.json` |
| `mapping/navigator.py` | **New.** A* route → simplified waypoints → `PT`/`PD` moves; `plan_home`, `nearest_frontier`; command-line tool that saves `route_home.png` / `route_frontier.png` | Roadmap phases 9.2 and 9.3. Tested on synthetic grids and the simulator only, and not yet part of live autonomy. |
| `tests/test_navigator.py` | **New.** 6 tests | Straight route home, going around a wall, replay within 8 cm, a blocked goal, the frontier case, small turns skipped |
| `start.py` | New NAVIGATION section: item 22 (route home) and item 23 (frontier); the folder items moved to 24–26 | Gives the menu access to the navigator |
| `common/config.py`, `capture/sim.py` | Docstrings and error text now describe the phone URLs | Cameras changed to phones on 10 Dec |
| `requirements-lock.txt` | **New.** Pinned versions: opencv-contrib 4.11.0.86, numpy 2.4.6, scipy 1.17.1, open3d 0.20.0, pyserial 3.5, pyyaml 6.0.3, matplotlib 3.11.2, pytest 9.2.0 | Makes the laptop setup repeatable |

## Docs
- **`README.md`:**
  - The cameras are now described as phones.
  - The Phase 4 status adds "both phones stream to the laptop (10 Dec)".
  - The navigator is mentioned.
  - The menu listing is updated.
- **`docs/ARCHITECTURE.md`:**
  - BO motors.
  - Phones over HTTP.
  - `navigator.py` added to the file tree.
- **`docs/ROADMAP.md`:** the locked decisions now say phones (10 Dec), 4WD with 4-wheel steering, and 2× DRV8833.
- **`docs/phase6_ultrasonic_safety.md` and `docs/phase4_capture.md`:** a dated update note was added to each. The old text is kept for reference.

## Not changed on purpose
- `config.yaml`: local uncommitted phone IPs, kept out of git.
- The firmware: it was not touched, because pins are waiting for M2/M5 to confirm them.
- The double depth computation in `build_map`: listed as a recommendation only.

## Tests run
| When | Command | Result |
|---|---|---|
| Before changes | `pytest` | 45 passed (188.9 s) |
| After changes | `pytest` | **51 passed** (1056 s, slow because other work was using the CPU) |
| Simulator | `simworld.make_run` → `mapping.build_map` → `mapping.navigator` (home, `--frontier`, `--from-frame 12`) | All ran; numbers are in `Assets/sim_numbers.json` |

## Deliverables in this folder
- `Vishwa_Rover_Progress_Review.pptx`: 26 slides, all native editable shapes. Passes the pptx validator.
- `Vishwa_Rover_Progress_Review.pdf`: rendered by our own engine, because this PC has no PowerPoint or LibreOffice.
- `Assets/`: concept renders from our own 3D model, simulator images, and the dashboard mock-up.
- `_build/`: the scripts that make everything. To rebuild, run `python assets.py <simrun> <simresult>` from the code folder, then `python deck.py`.
- `_render/`: PNG of every slide.

---

# Second review pass, 12 Dec 2026 (12 external findings checked)

| # | Finding | Verdict | Change |
|---|---|---|---|
| 1 | Fault flag left over from the other move type | Confirmed (the simulator, which models the firmware, clears it on any move; `record_run.move()` relies on it) | `turn.h` / `straight.h`: starting any move clears both `turnFailed` and `driveFailed` |
| 2 | Heading creep check across ±180° | Confirmed (firmware sends `wrapPi(heading)` in degrees, range ±180) | `capture/record_run.py`: wrapped difference |
| 3 | Still frame chosen from one neighbour | Not a bug: matching either neighbour shows no motion at that frame; creep is caught separately by the before/after telemetry check and the trust filter | none |
| 4 | Camera pitch sign | Confirmed: +pitch pointed the lens UP, but config says + = down; phones are planned at ~10° down. No effect while pitch = 0 | `common/geometry.py` sign fixed + test |
| 5 | A* diagonal corner cutting | Confirmed; A* is planned for the live return-home (M4-6, 22 Dec) | `mapping/floorplan.py`: diagonal only if both side cells are safe + test |
| 6 | Floor-plan path from rejected/unplaced frames | Partly confirmed: the path clears cells to FREE, so a wrong pose could erase an obstacle | `mapping/build_map.py`: only placed, non-rejected poses |
| 7 | Depth computed twice per frame | Confirmed | `build_map.py` fusion reuses the pass-1 depth; only re-rectifies the left image |
| 8 | WLS rebuilt per frame; full coordinate array in L/R check | WLS already fixed on 11 Dec; array confirmed | `depth/stereo_depth.py`: broadcast instead of an h×w array |
| 9 | TSDF peak memory | Confirmed: 60 M voxels × 20 B = ~1.2 GB. The 3×3 m course needs only ~3 M voxels | Cap is now `mapping.tsdf_max_voxels` (optional, default unchanged) |
| 10 | Startup checks | Partly confirmed: plain `opencv-python` gave a cryptic `cv2.ximgproc` error. Pins already marked PROPOSAL | Clear ImportError in `StereoDepth` |
| 11 | Hardware/camera docs disagree | Mostly fixed on 11 Dec; 2 stale lines left | `docs/mapping_system.md`, `docs/phase5_calibration.md` |
| 12 | 45 vs 51 tests | 45 committed on GitHub + 6 uncommitted navigator tests = 51 in the working copy; now 53 | none (true once pushed) |
