# interior.py notes (chamber subassembly)

Measured on refs/official/s1combo_front_official_1000px.jpg (1.125 px/mm, floor y=919) and
s1_front_empty_official_1080px.png (cross-check). **These differ from SPEC.md:**

| Item | SPEC.md | Measured / built |
|---|---|---|
| X rods | z ≈ 400 / 435 | z ≈ 403 / 360 (435 would sit behind the frame's top band) |
| Toolhead | 77 W × 88 H, z 355–443 | 60 W × 52 D; white cover z 325–420, orange cap z 313–325, nozzle tip ≈ 305 |
| Bed top | z ≈ 163 | PEI top z 172 (front band in render spans z 146–177) |
| Aux fan | left wall | **right** wall (game2gether open-front photo; lesimprimantes "capot droit") |

Layout: chamber x ±176, y −184…+183, floor z 30, top rim z 456; no front wall, no ceiling
(top cover is body.py), only a front ceiling strip carrying the LED bar.
Animatable empties: `INT_Toolhead` (origin = centre-bottom of the white cover, at (0, −112, 325)),
`INT_Bed` (origin = PEI surface centre, (0, 8, 172)).
Lights tagged `chamber_light_fill`: `INT_ChamberFill` (8 W, under the LED bar) and
`INT_ChamberFillLow` (4 W, lights the bed front edge through the smoke).
Module materials: INT_ChamberWall, INT_ChamberFloor, INT_ToolheadShell, INT_Orange, INT_FanHub,
INT_FanBlade, INT_BedAlu, INT_Sticker, INT_PurgeGrey, INT_Lens, INT_TextGrey, INT_PrintWhite,
INT_LEDDiffuser, INT_Belt (procedural 2 mm tooth bump), INT_LeadScrew (thread bump),
INT_GantryGrey, INT_Chain, INT_Brass.
Test script (not for commit): kobra/_interior_test.py (`--door` adds a fake frame/door/top shell).
