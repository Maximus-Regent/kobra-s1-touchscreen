# ace.py — notes for the lead

## Object/collection contract
- `ACE_PRO`: ACE_Base (one solid: base + rear wall up to the hinge line, spool well cut with
  ACE_Interior faces), ACE_Fascia, ACE_Cheek_L/R, ACE_Divider_1..3, ACE_Roller_1/2, ACE_Hinge,
  ACE_Lid (closed 3 mm shell), ACE_LidInsert (stock spool-guide insert from refs/specs/cad),
  ACE_TrayBar, ACE_SlotTick_1..4 (StatusLED_Blue), ACE_FeedMarker_1..4, ACE_Latch*, ACE_Logo*,
  rear panels/ports/clips/label, ACE_Foot.
- `SPOOLS`: per slot n: `Spool_S<n>_FlangeL/R`, `Spool_S<n>_Barrel` (Spool_Black),
  `Filament_S<n>` (wound, 192-seg revolve with real circumferential strand grooves, pitch 1.75)
  and `Filament_S<n>_Strand` (feed strand into the tray inlet). Both filament objects:
  material `Filament_S<n>`, custom prop `slot` = n. Slot 1 = -X.
- `PTFE`: `PTFE_S1..4` (prop `slot`), `ACE_SignalCable`, `ACE_PowerCord`, `ACE_PowerPlug`.
- Everything has custom prop `module = "ace"`.
- The printer-side ends are read from body.py: `S1_HubInput_0..3` (tube ends) and
  `S1_SignalPort_0` (signal cable); hard-coded fallbacks when body isn't built.

## Deviations from SPEC.md (deliberate)
| Item | SPEC | ace.py | Why |
|---|---|---|---|
| Spool centre | y 50, z 558 | y 60, z 575 | Ø200 spool at z 558 pokes 5 mm out of the ACE underside; y 50 clips the CAD insert fins |
| Base top / tray | base ~575, tray ~30 tall | base top z 560, tray bar z 560–579 | measured on acepro_front_loaded (2.88 px/mm) |
| Latch centre | — | z 556.5, 58 × 18, straddles the base top | same ref |
| Plan corner radius | R30 | R30 front, R18 back | rear signal/power panels sit 151 mm off-centre (manual rear drawing) |
| Lid at the rear | — | stops at z 640 (hinge line), base rear wall rises to it | manual rear drawing |

## Material tweaks done inside ace.py (please consider moving them to common/materials)
1. **Thin-glass TIR bug**: `common.glass()` feeds Fresnel with the raw IOR. On the inner face of a
   closed panel Cycles treats the hit as glass→air, so the Fresnel goes to 1 beyond ~39°. The
   hood went black (mirror of the black world) from top/side views. `ace.fix_thin_glass_tir()`
   feeds IOR = Backfacing ? 1/ior : ior. It's applied to ACE_LidSmoke and ACE_GuideClear.
   **S1_SmokedPC and S1_TopPC have the same bug** (most visible on the top cover from high views).
2. `ACE_Lid.visible_shadow = False` (also on the insert): the hood doesn't darken the bay, so the
   spools read at T instead of T². The spools read clearly with total_T = 0.45. Keep 0.45.
3. Module materials: ACE_Interior, ACE_GuideClear (thin glass T 0.88, IOR 1.25, rough 0.22),
   ACE_LatchGroove, ACE_Label, ACE_LabelYellow.

## Rig observations
- The `Strip` light reflects in the lid front as a wide white band that hides the lower half of
  the spools from straight-on, low cameras (e.g. turntable 0°, elevation 3–5°, close).
  Compare renders/wip/ace/it4c/cam_0_4_135_0.585_1.9.png with dbg/nostrip/.
- On the black studio the hood has little presence from l34/r34. The official refs show it as
  grey smoke because of the white studio. A 3–5 % diffuse "haze" in ACE_LidSmoke, or a
  rim/strip light aimed at the lid edges, would help. I did not change the material.

## Polish pass 2 (2026-12-02)
- Rear: measured refs/community/s1combo_rear_straight_3dwithus.jpg (3x crop, 2.82 px/mm). The rear
  panel top / hinge line is at z ~630–638, i.e. panel = ~76 % of the ACE height. The existing
  Z_HINGE = 640 already matched, so it was kept. The difference came from the details. Added: a
  prominent black hinge bar (z 623–641, 9.5 mm deep, ±150) with grey end knuckles and screws; the
  real black factory label (74 × 71 at x −74, z 521–592: yellow band, text lines, icon row, white
  barcode); a QR sticker with a 21 × 21 module code at x −145; white and green round dots at z 504.
  New materials: ACE_LabelBlack, ACE_LabelWhite, ACE_LabelGreen.
- Tray bar now spans ±164 and has shaped silver end caps (164–170.3, rounded nose, 0.6 mm proud).
