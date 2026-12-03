# Filament r5 port

`FILAMENT-R5.diff` applies to frozen `scratch/integ/stack/L9-design-r5-port/app/main.py` at SHA-256 `3e75ff1d81d2f1e68e80250a5edc6131d0e7a97b70d31fc54965e27849f156cc`. The layer `SHA256SUMS` matched `e6657b401969ba53631feac367053b312e1dfc73ed990652cc8e734a54b147f5`. Rendering and verification used separate staged copies. [Patch](FILAMENT-R5.diff) · [Staged checksum](evidence/r5-draft/staged-main.sha256)

## Filament view gaps and disposition

| Area | Frozen L9 finding | Exported result |
|---|---|---|
| Spool and row surface | The shaded bitmap was already wired up. It baked black behind the rim on the `S` tile, which left a 40 × 40 dark square. Empty slots correctly used a hollow ring. | Uses the shaded bitmap over `S` and the shared hollow empty treatment. The drawing stays at 40 px to match the 1:1 ACE mock and its implementation. B-1’s written 28 px differs from that reference. |
| Type and geometry | Rows already used 296 × 64 at x 488. Material was 20 SemiBold and captions were 18 Medium. The numeric-label calls and a duplicate width helper placed some status glyphs differently from the mock. | Uses `BODY_S`, `CAPTION`, `LABEL` and shared width/baseline helpers. The four row positions and their `S`, `TX`, `TX2` and `TX3` colors follow the mock. |
| Status and silver dot | `Ready`, `In toolhead`, `Empty` and the silver `● Feeding` were present. The dot had its own geometry. A loading tile kept saying `Loading…` when the detail already showed the active phase, the P2-3 discrepancy visible in `r5-60`. | Uses the shared dot and label for silver `● Feeding`, with the existing accent mapping. Loading rows say `Heating…` or `Feeding…` when the existing detail identifies that phase. `Loading…` remains the waiting fallback and the busy action title still names the slot. |
| Detail and dryer | The single detail line at y 358 already matched the ACE mock. Dryer status showed a thermometer where the mock and r5 frames use the flame. | `CAPTION` detail and dryer label, 24 px Lucide flame, same off/on color rules and right edge x 784. |
| Actions | Geometry and icons already matched the ACE mock. Idle has 216 px Load, Unload and Dry at y 392 with 8 px gutters. Printing and loading use a 440 px combined area and 216 px Dry. | Uses the r5 grid constants with identical geometry. Shared load, unload and dry icons, action gating, and live busy subtitle/underline are preserved. |

The 1:1 body comparison matches `06-printing.png` exactly in the ACE area, rows, detail, dryer and action row. Those regions also match the respective owner, empty-selected and all-empty mocks. Loading retains two deliberate differences from its mock: `Heating…` in the row and L9’s existing live nozzle subtitle in the busy button. The r5 reference screens `19`, `20`, `60`, `67` and `73` confirm the type, empty/disabled action treatment, busy state and silver feeding treatment. Their pre-ACE tall tiles and two-line detail use a different layout. [Per-region pixel counts](evidence/r5-draft/pixel-comparison.json) · [Round 4 review](../../../review/design-r4/REVIEW.md) · [r5 SPEC](../../../design/SPEC.md)

### Integ-owned and asset follow-up

- Frozen L9 already produces `Gray` for `9EA6B4`. The selected rail, title and Light pill matched the printing mock at identical state. The shared temperature-cluster spacing differs from the mock. Rail, top bar, Light and `color_name` are outside this patch.
- L9’s shared `spool()` supports one baked surface. The resting glyph now matches `S`. During touch-down it keeps that baked surround on the pressed `S2` row. The mock’s pressed bitmap variant needs shared-helper support from integ.
- This export uses ACE pack `06b5baa9…`. B-5 flange, sheen and selected-bay legibility await the new master. The owner and four-colour selected/unselected frames and rows-covered acceptance check are reserved for that pack.

## Host verification

The exported patch applies with zero fuzz, and the ACE widget file is byte-identical to frozen L9. The staged candidate passed 24/24 paired row and bay selection frames, the snapshot-enabled paired-frame trace, zero captures during each deferred colour and occupancy update, hidden-colour recapture and the immediate-tap freshness regression. The current ACE pack passed 600 random transitions, all 16 occupancy combinations and four references with zero mismatches, plus queued-composite cancellation on widget deletion and corrupt asset fallback. Sol’s read-only review approved the patch and called out the shared pressed-surface limitation above. [Frozen checks](evidence/r5-draft/check-base/result.json) · [Candidate checks](evidence/r5-draft/check-candidate/result.json) · [Snapshot trace](evidence/r5-draft/check-candidate/slot-trace.json) · [Current pack exactness](evidence/r5-draft/current-pack-exactness.json)

## 1:1 comparisons

Each strip shows the matching mock on the left and the candidate in the middle. Non-printing strips also include the printing mock on the right. [Owner](evidence/r5-draft/after/01-owner-with-mock.png) · [Printing](evidence/r5-draft/after/06-printing-with-mock.png) · [Loading slot 2](evidence/r5-draft/after/05-loading-slot-2-with-mock.png) · [Empty selected](evidence/r5-draft/after/07-empty-slot-selected-with-mock.png) · [All empty](evidence/r5-draft/after/04-all-empty-with-mock.png)
