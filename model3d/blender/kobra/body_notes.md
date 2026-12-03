# body.py — S1 exterior notes

## Objects (collection PRINTER_BODY, all under KOBRA_ROOT)
- `S1_FrontFrame` silver ring (closed loft: 13 mm face roll × 18 mm deep, 8 mm flat, 5 mm 45° chamfer, opening 354 × 413 R14).
- `S1_Shell` charcoal shell, 1.5 mm Solidify, open at the front, roof opening + rear cut-outs by EXACT booleans
  (`S1_CutHoles`, `S1_CutSlots` hidden cutters). No Bevel on purpose (see below).
- Door rig: empty `S1_DoorHinge` on the hinge line (x −176, y −195). Rotate its Z to swing the door open
  (negative Z angle opens outward to the left). Children: `S1_Door` (closed 4 mm solid, prop `glass`),
  `S1_DoorFrit`, `S1_DoorHandle(+Mount)`, `S1_Wordmark`, two `S1_DoorHingeBlock_*`.
- Top: `S1_TopCover` (closed 4 mm solid, prop `glass`), `S1_TopFrit`, `S1_TopTab`, `S1_TopTabMount`.
- Screen rig: empty `S1_ScreenPivot` = hinge axis (x 109, y −191, z 471), rot X −15°. Children: housing, back,
  glass, `S1_ScreenUI` (only when `device/screen_ui.png` exists; image_mat emission 1.5, 5:3 plane),
  hinge barrel + knobs. `S1_ScreenFoot` stays on the frame's top band.
- Rear: vents (stamped pockets + diagonal slots), `S1_ChuteLiner`/`Ramp`, spool-holder port, power bezel/rocker/IEC,
  `S1_InletGrommet` slot under the roof (x 45, z 446), signal ports (x 139/153, z 256), creases, screws,
  4-in-1 hub (`S1_Hub*`, inputs face DOWN at z ≈ 229, x 111.5 / 122.5, y 208.5 / 214.5), `S1_HubTubeOut` + sleeve.
- `S1_USBSocket` on the right side panel (y −170, z 432). Feet `S1_Foot_*` Ø28 × 6.4.

## Hand-off points
- ACE PTFE agent: the 4 tubes should end in the hub inputs at x = 111.5 / 122.5, y = 208.5 / 214.5, z ≈ 229 (pointing down).
- Interior agent: frame inner wall is at x ±177 from y −200 to −177; door back face y −195. No liner added.
