# Kobra S1 Combo — master model spec

All modules MUST follow these numbers and conventions. Units in this doc: millimetres.
Code converts with `common.mm()`. Scene conventions are in `kobra/common.py` docstring:
origin = centre of the printer footprint on the floor, **-Y = FRONT (door)**, +X = printer's right
(seen from the front), +Z up. Everything is parented to `KOBRA_ROOT`.

## Sources of truth
- Official manual tech spec (refs/official/s1combo_manual_dimensions_official_3150px.png):
  S1 400 W × 410 D × 490 H (490 = incl. the touchscreen standing above the top),
  ACE Pro 365.9 W × 282.8 D × 234.5 H, stack envelope 420 × 530 × 710.
- Proportions measured on the near-orthographic official front render
  refs/official/s1combo_front_official_1000px.jpg (1.125 px/mm; printer x 272–722, floor y 919).
- Shape/detail: refs/official/* (see SOURCES.md), refs/community/*, refs/specs/SPECS.md.

## S1 printer (module `kobra/body.py` = shell, door, top, screen, rear; `kobra/interior.py` = chamber contents)
| Item | Value |
|---|---|
| Body envelope | x ±200, y −205…+205, z 0…463 (top surface) |
| Feet | 4 low rubber feet, ~6 mm tall, inset ~25 mm from the corners; body bottom at z 6 |
| Vertical corner radius (all 4 vertical edges) | ~20 mm |
| Top edges (sides→top) | side panels roll over into the top with ~22 mm radius |
| Front frame ("silver ring") | separate bright brushed-aluminium bezel, full front face 400 × 457, outer corner R ≈ 22, depth ~28 mm from front face backwards; band widths: left/right 23, top 21, bottom 23. Inner edge has a soft 45° chamfer/fillet stepping down to the door. Inner opening corner R ≈ 14 |
| Side/back/top-rim panels | dark charcoal gunmetal (satin, slight metallic sheen) |
| Door | smoked polycarbonate, 4 mm, fills the frame opening (354 × 413), face ~4 mm behind the frame face. Very dark smoke; ~12 mm black printed border (frit) on its inside edge. Hinged on the LEFT (−X) |
| Door handle | white/light-grey pill, 15 W × 54 H, proud ~10 mm, centre x = +151, z = 234 |
| Door logo | "ANYCUBIC KOBRA S1", white print, wide geometric sans, ~113 mm wide, cap height ~8.5 mm, centre x = 0, z = 68 |
| Top cover | smoked PC panel inset into the top, ~350 × 340, flush; small silver pull-tab at the front centre (58 W × 14 D × 6 H, at y ≈ −185) |
| Touchscreen | housing 124 W × 78 H × 14 thick, dark glass face (display ~100 × 60 active), thin light-grey/silver rim, corner R 8. Stands on a hinge at the TOP FRONT-RIGHT: housing centre x = +109, bottom edge z ≈ 466, front face at y ≈ −196, tilted back ~15° from vertical. Shows our UI (texture `device/screen_ui.png` if present) |
| Rear | grille vents, power inlet + switch (bottom), signal ports, waste/excess chute, spool-holder port, the 4-in-1 filament hub ("anti-blocking module") on the upper rear — see refs/official/s1_rear_* and manual page 9 drawing |

### Chamber interior (visible through the door) — `kobra/interior.py`
| Item | Value |
|---|---|
| Inner chamber | ~352 W × 360 D × 410 H, inner walls dark grey/black sheet metal |
| CoreXY gantry | two Y rods at the top sides, X gantry (2 polished rods ~8 mm, at z ≈ 360 and 403 — measured), copper/brown belts |
| Toolhead (idle, centred x 0, toward the front y ≈ −110) | white-silver cover 60 W × 52 D, z 325…420, round black fan, "ANYCUBIC" text, orange-red cap z 313…325, nozzle tip ≈ 305 (measured) |
| Bed | dark textured PEI plate ~255 × 255 on a black carrier, top at z ≈ 172 (idle, measured), Z lead screws/rods at the back corners |
| Chamber light | LED bar under the top front edge, material `ChamberLED` (warm white ~4500 K) |
| Other | camera at upper left front, purge chute/wiper at the back right, aux fan on the RIGHT wall (game2gether photo, lesimprimantes caption) |

## ACE Pro (module `kobra/ace.py`) — sits on top of the S1
| Item | Value |
|---|---|
| Envelope | x ±183, y −88…+195 (back ~10 mm in front of the printer back), z 463…697.5 |
| Base body | dark charcoal plastic (slightly lighter than the S1 sides), z 463…~575 (≈112 tall), vertical corner R ≈ 30, bottom edge rounded, front has a raised panel with a recessed band at the bottom (see acepro_front_loaded) |
| Side cheeks | dark, rise from the base to ≈ z 680 at both ends, holding the lid hinge at the back |
| Lid | smoked transparent hood (lighter smoke than the door, ~35 % transmission), covers the front window (~105 mm tall vertical front), top and back; top-front edge rounded R ≈ 25 |
| Front tray bar | light silver/aluminium strip across the front below the window (~30 tall) with 4 slot tick marks and small orange feed markers |
| Latch | silver pill 58 W × 18 H at front centre on the tray bar |
| Logo | "ANYCUBIC ACE PRO" small white text + orange "PRO" box at the front right of the base |
| Spools (`SPOOLS` collection) | 4 × 1 kg spools, Ø200 flanges, 67 wide, axis along X, centres x = −118, −39, +39, +118, centre z = 463 + 95, y ≈ +50. Black plastic flanges with cut-outs. Filament wound to ~Ø180. Slot 1 = leftmost from the front (−X). Filament objects get custom prop `slot` and material `Filament_S1..S4` |
| Real loaded colours | S1 white PETG #F2F2EE, S2 grey #9EA6B4, S3 charcoal #212721, S4 blue #0086D6 |
| Rear | 4 PTFE sockets centre-bottom with blue clips, power inlet + switch right, signal port left, vent grille |

## PTFE / cables (module `kobra/ace.py`)
4 translucent-white PTFE tubes (4 mm OD) from the ACE rear sockets loop down the printer back into the hub (manual p.9). Signal cable from ACE rear left to printer rear.

## Materials (shared in `kobra/materials.py`)
Use these names; modules may add more with a module prefix.
`S1_Charcoal`, `S1_FrameSilver`, `S1_SmokedPC`, `S1_TopPC`, `Plastic_Black`, `Plastic_LightGrey`,
`ACE_Body`, `ACE_LidSmoke`, `ACE_TraySilver`, `Rubber`, `PTFE`, `PrintWhite`, `ScreenGlass`,
`Metal_Rod`, `PEI_Plate`, `ChamberLED`, `Filament_S1..S4`, `Spool_Black`.
