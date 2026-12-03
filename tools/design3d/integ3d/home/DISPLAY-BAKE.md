# Printer-screen display layer: bake contract (design3d, 2026-12-03, draft v1)

**Owner request:** the printer's own touchscreen, on the 3D hero, shows the live printer status (Ready, Printing,
Paused, Error/runout, Heating, Offline) and is readable: no studio glare washing it out.

**Approach:**
- One render.
- Per turntable frame, the pack carries a tiny **display layer**: a per-pixel additive gain and a per-pixel UV into
  a small status texture.
- At runtime the app composites the current status face into that region, so the status updates live with no
  re-render.

## What the renderer bakes (`render_turntable.py`, design3d)

Base frames (`light_on/fNNN`, `light_off/fNNN`) are rendered with the **display emission OFF**. The screen is a
dark panel under its anti-reflective cover glass, and the glass's own (small) reflections stay in the base.

Per frame row in `manifest.json`, an optional `display` entry. It is absent when the display isn't visible: it faces
away, or its gain is below 3/255 everywhere.

```json
"display": {
  "facing": 0.83,
  "quad": [[x, y], [x, y], [x, y], [x, y]],
  "light_on":  {"gain": {"file": "...", "x": 0, "y": 0, "w": 0, "h": 0, "bytes": 0},
                "uv":   {"file": "...", "x": 0, "y": 0, "w": 0, "h": 0, "bytes": 0}},
  "light_off": {"gain": {...}, "uv": {...}}
}
```

- **facing:** the cosine between the display normal and the direction to the camera, from 0 to 1.
- **quad:** the texture corners TL, TR, BR, BL (texture u,v = (0,0), (1,0), (1,1), (0,1)) projected into frame pixels,
  as floats. Corners can be occluded or off-frame.
- **gain:** A8, the same rect as uv. It is `filtered(base + display emitting uniform white) - filtered(base)`, run
  through the exact hero post chain (supersample, view transform, Lanczos-3, unsharp, highlight shoulder, dither6),
  so 255 means "adds full white". It carries the bezel edge, the cover glass's transmission and the falloff with
  angle.
- **uv:** 2 bytes per pixel, row-major, interleaved `u, v`, each 0..255 across the texture. u runs left→right along
  the 800-px axis of the real screen; v runs top→bottom. It is meaningful only where gain > 0.
- **Light variants:** the gain is baked per light variant because the shoulder makes it slightly
  base-dependent. The uv is the same for both variants; it is stored per variant for uniformity, but may be shared
  by file.

Pack-level `display` entry:
```json
"display": {"texture": [200, 120], "blend": "additive", "uv_bits": 8,
            "math": "out = min(255, base + (gain * tex(u, v) + 127) // 255) per channel; tex = sRGB 8-bit face texel",
            "white_level": "a white texel at the display centre facing the camera reads ~200/255"}
```

**Sampling:**
- `tex(u, v)` samples the status face, which is 200×120 RGB (5:3, like the 800×480 screen), at
  `x = u * (W - 1) / 255` and `y = v * (H - 1) / 255`.
- Nearest-neighbour is acceptable; bilinear is preferred if the cost allows.
- A dark face texel adds nearly nothing, so the dark glass shows through, as on the real screen.

## What the runtime does (hero3d, Codex A)

**Composite:**
- Composite the current **status face** into the display region of the frame being presented. That's a few
  thousand pixels at most: the display is about 70×40 px at hero scale.
- This sits on top of the filament-tinted frame, in the same additive maths as the filament mask.

**Budgets:**
- ≤ 1 ms per hero frame on the Cortex-A7. Estimate it under QEMU, labelled as emulated.
- ≤ about 1 MB of extra RSS.

**Live updates:**
- A status change, or a printing-% step, takes effect on the next presented frame.
- With the hero frozen (lean/print mode), re-composite the static frame's display region when the status changes.
- **Suggested approach** (measure, don't guess): pre-warp the face into each frame's display rect as a tiny
  premultiplied image only when the status changes, then draw it with LVGL's ADDITIVE blend at zero per-frame CPU.
  The alternative is a native gather per frame.
- Re-warping 144 small rects for a % step must stay off the UI thread's critical path. Use the native worker, or
  just the visible frame first and the rest lazily.

**Fallback:** if the hero isn't shown, or the display has no layer in the current frame (it faces away), the status
must still be readable elsewhere. Propose the more elegant of:
- a compact status in the Home top bar;
- a small caption under the hero.

Other screens keep their top-bar status.

## Status faces (design3d direction; the design reviewer judges elegance at sign-off)

The display is small on the hero, so each face is a **bold, quiet, glanceable status face**, like a lock screen, not
a miniature of the whole UI.

**Common to every face:**
- r5 background `BG`.
- One large glyph-ring on the left, about 70% of the face height, in the state colour.
- One word or number on the right in `TX1` (r5 font, cap height about 30% of the face height).
- A 6-px state-colour bar along the bottom edge.

The font and shared colours come from `scratch/design/SPEC.md`. The status face palette adds `HEAT` (`#FF9038`) within the SPEC's reserved 25°–65° hue band.

Printing and Heating use a 14 px round-capped progress arc and retain the 6 px bottom bar. Both tracks use SPEC `S` (`#1C1F24`), named by `track` in the status-face manifest. The other rings use an 8 px stroke.

| State | Ring / glyph | Text | Bottom bar |
|---|---|---|---|
| Ready | green ring + check | "Ready" | green, full |
| Printing | filament accent or `SILVER` progress arc at the live % | "42%" | same colour, filled to % |
| Paused | amber ring + pause bars | "Paused" | amber, full |
| Error | `BAD` red ring + "!" | "Error" | `BAD`, full |
| Runout | `WARN` amber ring + "!" | "Runout" | `WARN`, full |
| Heating | `HEAT` progress arc at current / target temperature | "210°" (nozzle temperature) | `HEAT`, filled to current / target |
| Offline | `TX3` ring, no glyph, face at 40% | "Offline" | none |

**Proof:** a 1:1 crop sheet of every state at f000, f036 and a three-quarter frame, light on and off, composited on
the real master once it lands. Before then, use the mock layer below.

## Mock layer for early runtime work

Until the new master exists, build a mock `display` entry from the current pack:
- take the f000 quad approximately from `printer_hero` stills (the screen sits top-right of the printer);
- set gain 200 inside the quad and 0 outside;
- compute uv by inverse bilinear mapping of the quad.

Everything except the numbers carries over.
