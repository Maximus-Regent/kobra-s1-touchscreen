# ART-r4.1 host staging

The earlier host stage was [L17.8-ART-r4.1](../stack/L17.8-ART-r4.1/SHA256SUMS). Its 639-file manifest has SHA-256 cb4ec17a9ea293b4f8c28d380c43ea19a2f02fbe5a41f85ea1597320d74e5aa4. The app is staged privately.

## L17.9 and L17.9-REL

The separate art layer replayed at zero fuzz onto L17.9. L17.9-REL applies the growth fix first, then replays the same art bundle. Both preserve the updated r4.2 face trio. The host rebase passed 12 boot replays and four supervisor checks, retained Home, wake, live tints, ACE and the LEAN display-only update. The sealed REL runner independently captured six art scenes through emulated scanout. [L17.9 capture set](../evidence/art-r41-l179/CAPTURES.md) | [REL capture set](../evidence/release-l179-rel/CAPTURES.md) | [REL rehearsal](../evidence/release-l179-rel/morning-dry.log)

## L17.8 replay

- The source patch applied with zero fuzz. The L17.8 KMS, Idle Telemetry and snapshot repair files remain byte-identical to the frozen base.
- The r4.2 renderer and face pair match source manifest c2ee29725da92c8ffa5d14322531fcd13f1c8746c1381154bdaef2143e7934c3. The staged ARM display library produced byte-identical texture and tile outputs to the host library under QEMU for all seven states.
- Twelve boot examples and four supervisor checks passed. The cold continuity case matched all 384,000 pixels on the initial and Home scanouts. Home/ACE captures, compact status fallback, wake and LEAN display-only changes passed on the rebased tree.
- The first live replay animated 32 of 32 rail gestures, with 192 of 192 single-vblank gaps. The harness originally required a release-side repair and stopped when L17.8 repaired on press, then projected on release. The corrected harness accepts repair in either phase and still requires exact RGB. It passed all 19 endpoints, including the hidden Controls update from 23 to 86 degrees. Ten fades completed, the forced cut presented once, and transition, KMS, repair, command, hold and grab checks passed.
- The boot continuity harness exercised the reveal with both PRINTMODE and adaptive RAM disabled. The growth deadline issue also reproduces on L17.8 and L17.2 without ART. It can fail at boot with only PRINTMODE disabled, or during a guarded Error-view update under default settings. [Reproduction and analysis](../bugs/OVERFLOW-GROWTH-DEADLINE.md)
- ARM syntax and the 400-case QEMU RGB repair comparison passed. The memory gates, art sizes and host cold attach estimate below describe the earlier measured art stage. No panel work was performed.

[Fresh host captures](../evidence/art-r41-l178/CAPTURES.md) | [Boot replay](../evidence/art-r41-l178/boot/results.json) | [Rail RGB replay](../evidence/art-r41-l178/live-candidate.log) | [ARM display](../evidence/art-r41-l178/arm-faces.log)

## Earlier L17.7 host measurements

Frozen app manifest 6d5fbf952035f153fd9006149dd704b11cc65943601b6892fc4ad290fd6865ef.

- The installed archive reproduced all 638 frozen files byte for byte. The art patch also applies at zero fuzz to L17.8, retaining its measured-temperature projection fast path.
- Twelve boot replays passed, comprising nine scenarios and three repeat cases, plus four supervisor policy checks. Cold handoff and first Home RGB matched all 384,000 pixels in the continuity case. The merged top-bar caption now stays hidden while the hero is holding the boot frame, resolving a four-pixel overlap.
- The integrated host rendered all seven faces. It verified the compact Ready fallback at a rear pose, then dimmed and woke without changing the retained Home or angle. The lamp followed the published Moon light state. Red, blue and white filament produced distinct rendered colours. The native adaptive worker generated 576 frames across four colours.
- A 41% to 42% LEAN update touched only the model display tile. The hero bank, angle, light pose and filament colour stayed fixed. The rendered change was within (160, 98) to (198, 127) relative to the hero. The display tile bounds were (133, 74) to (214, 137).
- The existing Memory r4 parent policy starts a tint at 52 MiB and cancels below 46 MiB. The child has a nominal 44 MiB gate, with a higher 49.5 MiB running floor and separate allocation-headroom check when r4's growth argument is present. The kill-switch path preserved 68/66/63 MiB. The host tested the boundary values.
- The warmed live rail replay animated 32/32 transitions with all 192 intervening gaps at one vblank. All 19 independently rendered RGB endpoints matched. Ten steady host fades completed without watchdog cuts, and setting KOBRA_FADE=cut presented the retained endpoint as a single KMS page. Command, hold cancellation and touch-grab tests passed.
- The 60-second static Home ABBA host comparison measured 0.1513% and 0.1483% process CPU for L17.7, and 0.1397% and 0.1491% for ART-r4.1. The test found no sustained increase within those four windows.
- The deployable printer, ACE, and face payload is 10,918,675 bytes, below the original 17.46 MB art format envelope. The 44,800,769-byte existing boot bundle keeps its previous size. The whole private app contains 62,729,994 regular-file bytes.
- Data-evicted host medians were 3.785 ms light off and 4.051 ms light on for hero init plus attach, with ten samples per lamp state. A bare attach read the chosen rest frame only, 67,179 or 84,188 bytes. These are host component timings. The earlier physical cold-start figure describes a different pack.

[Host captures](../evidence/art-r41/CAPTURES.md) | [Boot replays](../evidence/art-r41/boot/results.json) | [Idle A/B](../evidence/art-r41/idle-static/final-suite.log) | [Cold profile](../evidence/art-r41/cold/cold-profile.json)
