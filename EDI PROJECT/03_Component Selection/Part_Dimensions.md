# Vishwa Rover · Part dimensions (for the fork / servo-housing CAD and config.h)

Source key: **Team** = given by the team on 9 Dec 2026 · **Robu** = Robu.in product page · **Web** = other sellers' drawings of the same standard part (typical value, check with a ruler) · **MEASURE** = not published anywhere reliable.

## 65 mm robot wheel for BO motors (Robu SKU 30693)
| Value | Number | Source |
|---|---|---|
| Outside diameter | 65 mm | Team / Robu |
| Width (tyre) | 27–28 mm (Robu's table says 27, its description says 28) | Team / Robu |
| Hub hole | Double-D: 5.4 mm across the round sides, 3.5 mm across the flats | Robu |
| Weight | 34 g | Robu |
| Real rolling diameter | ____ mm (roll 10 turns on a tape: distance ÷ 10 ÷ 3.1416) | MEASURE |

`config.h`: `WHEEL_DIAMETER_M 0.065f` already matches. Change it only if the roll test gives a different number.

## 100 RPM dual-shaft BO motor, straight (Robu SKU 104043)
| Value | Number | Source |
|---|---|---|
| Operating voltage | 3–12 V DC | Robu |
| Rated speed (after gearbox) | 100 RPM | Robu |
| Rated torque | 0.35 kg·cm | Robu |
| No-load current | 40–180 mA | Robu |
| Shaft diameter | 5.5 mm, Double-D | Robu |
| Shaft length (each side) | 8.5 mm | Robu |
| Shipping weight | 33 g | Robu |
| Body length × width × height | ≈ 70 × 22.5 × 18.8 mm (gearbox + motor can) | Web: Handsontec drawing of the same yellow gearbox; other sellers list 70 × 22 × 18 mm. Robu has no drawing. |
| Mounting holes | 2 × Ø 3 mm through-holes, ≈ 17.5 mm apart (fits M3) | Web: Handsontec drawing |
| Shaft centre height above the flat base | ____ mm | MEASURE |
| Depth through the 2 mounting holes (sets the M3 bolt length) | ≈ 18.8 mm (body thickness) → M3 × 25 is enough; × 30 if a bracket is added | Web, MEASURE to confirm |

Top speed check: 100 RPM × π × 0.065 m ÷ 60 ≈ **0.34 m/s** (no load; slower under load).

## TowerPro MG90S servo (Robu SKU 1308083)
| Value | Number | Source |
|---|---|---|
| Operating voltage | 4.8–6.6 V | Robu (we run 6.0 V) |
| Stall torque | 1.8 kg·cm @ 4.8 V · 2.2 kg·cm @ 6.6 V | Robu |
| Weight | 13 g (drawing: 13.4 g) | Robu |
| Rotation | 180° | Robu |
| Plug | JR (brown −, red +, orange signal) | Robu |
| In the box | 3 horns (1-, 2-, 4-point) + screw set | Robu |
| Speed | 0.1 s / 60° @ 4.8 V | Robu drawing |
| A · overall height incl. output shaft | 32.5 mm | Robu drawing |
| B · body length (without tabs) | 22.8 mm | Robu drawing |
| C · body height (case only) | 28.4 mm | Robu drawing |
| D · body width | 12.4 mm | Robu drawing |
| E · length over the mounting tabs | 32.1 mm | Robu drawing |
| F · bottom of case to underside of tabs | 18.5 mm | Robu drawing |
| Tab-hole spacing (centre to centre) | ≈ 27.8 mm (holes for M2 screws) | Web: standard SG90/MG90S value used by servo-bracket designs |
| Chosen horn: tip-to-tip, hole positions | ____ | MEASURE |

Robu notes these are not original TowerPro: check A–F on one real servo with a ruler before finishing the CAD.

## Groove-coupler speed sensor, LM393 (Robu SKU 44101)
| Value | Number | Source |
|---|---|---|
| Board length × width | 32 × 14 mm | Robu |
| Slot width | 5 mm | Robu |
| Supply | 3.3–5 V (we use 3.3 V) | Robu |
| Pins | VCC, GND, DO, AO | Robu |
| Board thickness incl. slot | ≈ 7 mm (board 32 × 14 × 7 mm) | Web: LM393 module datasheets |
| Mounting hole | 1 × Ø 3 mm (M3) | Web |
| Slot depth | ____ mm | MEASURE (not published) |
| Encoder disc | not included (order separately) | Robu Q&A |
