# Phases 6–11: depth and the 3D map (how to use it, what the numbers mean)

## Use it
```
python -m simworld.make_run                         # practice: a fake run in a 3D room (has the true answer)
python -m mapping.build_map <run folder>            # our pipeline  -> results/<run>/
python -m mapping.build_map <run folder> --engine rtabmap
python -m mapping.evaluate results/<A> results/<B> --run <run folder>   # compare engines
python -m mapping.view_map results/<run> [--trust | --measure]
python -m mapping.change_detect results/<old> results/<new>
python -m depth.tune_sgbm <run folder>              # sliders; S saves into config.yaml
python -m depth.benchmark                           # depth recipes compared (Phase 6.4)
```
Menu: `START.bat` items 11–14 and 20–21.

## Results on the simulated room (27 frames, wheels 3 % long + turns 4 % too big)
| | wheels only | our map (open3d) | RTAB-Map |
|---|---|---|---|
| mean path error | 13.8 cm | **5.5 cm** | 39 cm |
| end of the loop | 30 cm | **0.2 cm** | 0.1 cm |
| mean heading error | 5.5° | **1.7°** | 14.6° |
| map points from the true walls (median) | – | **0.8 cm** | 9.6 cm |
| time | – | 38 s | 11 s |

RTAB-Map can't use the wheels in its stereo mode, so it gets lost in front of the plain wall.
The roadmap's rule stands: repeat this on **real** test-course runs and keep the winner.

## Depth recipe (simulated room, 5 views)
| recipe | valid | median error | off by >10 cm | ms |
|---|---|---|---|---|
| A raw SGBM | 53 % | 0.68 % | 1.4 % | 37 |
| B + CLAHE | 53 % | 0.75 % | 1.9 % | 30 |
| C + left/right check + WLS (default) | 44 % | **0.62 %** | **1.2 %** | 65 |

## Lessons the simulator taught us (each one is now in the code)
1. **ICP slides.** On a floor + one wall ICP happily "corrects" a good guess by 30 cm. It may now only nudge the guess (≤ 8 cm, ≤ 5°); visual odometry (≈ 1 cm per step) is the main guess.
2. **Too-near objects lie.** Something nearer than `focal × baseline / num_disparities` is matched to a wrong, farther spot. The search range now covers `min_depth_m` (0.5 m), automatically.
3. **CLAHE makes noise look like texture.** The "is there texture?" check runs on the raw image, so a blank wall stays *unknown* instead of becoming a fake obstacle.
4. **The ultrasonic cone touches the floor ~0.8 m out.** The stereo-vs-ultrasonic check now ignores floor points (`floor_m`), otherwise stereo "saw" 88 cm when the wall was 3.9 m away.
5. **Open3D 0.20's TSDF classes return empty surfaces on this laptop**, so `mapping/tsdf.py` is our own (NumPy) TSDF + Poisson mesh.

## Before mapping with the real rover
- Measure the camera mount → `config.yaml → mapping.camera_mount` (left lens: forward, left, height, tilt).
- Calibrate (`START.bat` 7–9) and check (10). The run folder must use the same stream/resolution as the calibration.
- Tune depth on a real pair (`depth.tune_sgbm`), then record (6) and build (12).
