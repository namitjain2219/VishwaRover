# Phase 5: Stereo calibration: logic, algorithms, how to use

Status: **code written + tested on synthetic photos with known answers (11 tests; 25 in total with Phase 4)**. Real calibration runs when the cameras are mounted (Phase 4.6).

| File | Roadmap task | Job |
|---|---|---|
| `calibration/make_board.py` | 5.1 | Printable A4 board (PDF, exact millimetres) |
| `calibration/capture_pairs.py` | 5.2 | **Guided** capture: tells you where to hold the board, saves only useful still pairs |
| `calibration/calibrate.py` | 5.3 | Lenses + camera pair + straightening, with automatic clean-up and self-checks |
| `calibration/check_rectify.py` | 5.4 / 5.5 | Are the rows still lined up? Health log, detects a bumped camera |
| `calibration/boards.py` | — | Checkerboard / ChArUco definitions + corner finding |
| `calibration/stereo_model.py` | — | Load/save `stereo_params.yml`, straighten pairs, depth from disparity |
| `calibration/synthetic.py` | — | Fake camera photos with KNOWN lens numbers (for the tests) |

## 1. Why calibrate (plain words)
Depth = focal length × camera gap ÷ jump. Every one of those numbers must be exact:
- **Lens bend:** the camera lens (phone or Tapo) curves straight lines near the edges. If we don't undo that, distances are wrong at the edges.
- **Focal length + centre:** how "zoomed" each camera is, and where it really points.
- **The pair:** how far apart the cameras are (baseline) and how they're turned relative to each other.

**Straightening (rectification)** then turns both pictures so a point is on the **same row** in both. That makes depth matching a simple left-right search (Phase 6) and is what RTAB-Map's KITTI input expects.

## 2. Algorithms (and where they come from)
| Step | Method | Source |
|---|---|---|
| Camera model + calibration | Planar-target calibration | Zhang, *A flexible new technique for camera calibration*, IEEE PAMI 2000 |
| Checkerboard corners | Sector-based detector `findChessboardCornersSB` (more accurate, robust to blur/light) | Duda & Frese, BMVC 2018 |
| ChArUco option | Chessboard + ArUco markers, so each corner has an ID; works when part of the board is hidden | Garrido-Jurado et al., Pattern Recognition 2014 |
| Guided capture | The tool suggests the next board pose to cover the picture | Richardson, Strom & Olson, *AprilCal*, IROS 2013 |
| Rectification | `stereoRectify` (Bouguet's method in OpenCV) | Bradski & Kaehler, *Learning OpenCV* |
| Health check | SIFT features + ratio test + mutual check → row difference | Lowe, IJCV 2004 |

**Our additions:**
1. **Auto clean-up.** Photos whose corners don't fit (> 3× the median error and > 1 px) are dropped and the calibration re-run (up to 3 rounds).
2. **Flip guard.** A checkerboard can be numbered from opposite ends in the left and right photos (it looks the same rotated 180°). The code detects this and fixes it, so it can't silently ruin the pair calibration.
3. **Minimum corners.** ChArUco photos with very few corners are ignored. We found that 6-corner photos ruin the result (fx came out at 3745 instead of 900); there's a regression test for it.
4. **Joint refinement** of everything after the pair step, kept **only** if it's better and the focal length stays within 3%.
5. **Self-checks with a verdict** (see section 4) and a **health log** to watch for slow drift.

## 3. How well it works (synthetic photos, known truth)
| | Truth | Checkerboard result | ChArUco result |
|---|---|---|---|
| Focal length (left) | 900 px | 902.1 px (0.2%) | 901.5 px (0.2%) |
| Baseline | 150.0 mm | 150.0 mm | 149.96 mm |
| Reprojection error | — | 0.13 px | 0.33 px |
| Row error after straightening | — | 0.13 px | 0.30 px |

Health check: correct calibration → rows off by **0.12 px (OK)**. Right camera bumped by **only 0.34°** → **6.2 px (RECALIBRATE)**.

## 4. The self-checks (printed after every calibration)
| Check | Good | If it fails |
|---|---|---|
| Reprojection error | ≤ 0.5 px | Blurry photos, a board that isn't flat, or a printed board not at 100% |
| Rows lined up | ≤ 0.5 px | Same as above; or a camera moved during capture |
| Enough pairs | ≥ 15 used (aim 20–30) | Take more pairs |
| Image covered | ≥ 60% of the picture | Hold the board in the picture **corners and edges** too |
| Baseline vs ruler | within 3 mm | Usually `square_mm` in config.yaml doesn't match the real printed square |

## 5. How to do it (with hardware)
1. `python -m calibration.make_board` → print `calibration/boards/chessboard_10x7_25mm.pdf` at **100% / Actual size**. Check that the 100 mm line really measures 100 mm, glue the board **flat** on stiff board, measure a square, and put the real size in `config.yaml → calibration.square_mm`.
2. Measure the lens-centre distance with a ruler, straight from lens to lens (slanted if one phone is higher) → `calibration.measured_baseline_mm`.
3. Rover **still**, good even light, cameras on the **full-quality** stream (the default).
4. `python -m calibration.capture_pairs`. One person holds the board and follows the on-screen hint ("move to the TOP-LEFT", "bring it CLOSER", "turn LEFT"…). A pair saves automatically when the board is held **still** and the view is **new**. Aim for 30. Keys: SPACE save now, U undo, **C finish + calibrate**, Q quit.
5. Read the verdict. All OK → `calibration/stereo_params.yml` + `calibration_report.json` are saved. **Commit both to GitHub** so the whole team uses the same calibration.
6. Anytime later: `python -m calibration.check_rectify` (any scene with texture). OK / WARNING / RECALIBRATE, logged in `calibration/health_log.csv`. **Run it before every mapping session.**

Without hardware: `--simulate` on `capture_pairs`, `calibrate`, `check_rectify`. Re-calibrating an old folder: `python -m calibration.calibrate --latest` or give the folder path.

## 6. Tips for a good calibration
- The board must be **flat** and **sharp**. Hold it still and avoid glare (matte paper, no direct lamp reflection).
- Cover the **whole picture**, especially the corners, where lens bend is strongest. Use near and far, and tilt up to about 30–40°.
- Use the **same stream/resolution** you map with. The code refuses to straighten images of a different size.
- Re-calibrate after any knock to the camera bar, or when `check_rectify` says WARNING/RECALIBRATE.
- Wide lens with strong bend at the edges? Set `calibration.model: rational` (8 lens numbers instead of 5).

## 7. What uses the result next
- **Phase 6 (depth):** `StereoCalibration.rectify()` + `depth_from_disparity()` and the `Q` matrix.
- **Phase 8 Path R (RTAB-Map):** the straightened images + P1/P2 become `calib.txt` in the KITTI export.
- **Roadmap 12.6 (self-calibration):** the health check already *detects* drift; the next step is to *correct* it automatically.
