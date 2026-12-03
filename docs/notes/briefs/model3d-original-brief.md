# Original brief of the 3D-model lead (cancelled on the Mac, to be resumed)

Title: Kobra S1 3D printer model (Opus lead)
Target: {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-5", "options": {"effort": "high"}}

You are the LEAD DESIGNER for a highly realistic 3D model of the owner's 3D printer — an **Anycubic Kobra S1 Combo** (Kobra S1 enclosed CoreXY printer + **ACE Pro** multi-filament box on top/beside it) — to be displayed on the printer's own 800x480 touchscreen inside a custom screen app. You own ALL design work: modeling, proportions, materials, lighting, camera, composition, and how it sits in the UI. Quality bar: it should read as a photoreal product render of *this exact printer* (Bambu-Lab-marketing-level polish), not a generic box.

## How to run this (the owner asked for this split explicitly)
- **You spawn sub-agents to go faster.** Use `delegate_task` (call `orchestrator_capabilities` once first).
- **ChatGPT agents for non-design legwork** — target `{"providerInstanceId":"codex","model":"gpt-6.2-sol"}` (reasoningEffort "high"). The owner wants to use their ChatGPT subscription, so give these real work, e.g. run 2–4 in parallel:
  1. Reference photo hunt A: official Anycubic product pages/store/press kit/manual PDFs for Kobra S1 and Kobra S1 Combo + ACE Pro (front, 3/4, side, back, top, door open, toolhead, screen, details). Download originals at the highest resolution available.
  2. Reference photo hunt B: reviews, retailer listings (Amazon, etc.), YouTube review thumbnails/frames, Reddit, Printables/Thingiverse photos, teardown/unboxing — prioritize clean orthographic-ish views and close-ups of details (door handle, hinges, panel bezels, logo, vents, feet, PTFE routing, ACE Pro lid/spool bays, rear cutouts).
  3. Specs/dimensions research: exact exterior dimensions of the S1 and of ACE Pro, how the Combo is stacked (ACE on top? bracket?), screen size/position, materials/colors (frame color, smoked/tinted glass, lid), and any official CAD/3D models or STEP/STL files of the printer or ACE Pro (Printables/GrabCAD/Anycubic downloads) — those would be gold for accurate proportions.
  Tell each GPT agent: save files into the refs directory below with descriptive names, write a `SOURCES.md` line per image (URL, what it shows, resolution), dedupe, and report back a short index. GPT agents must NOT do any modeling or design decisions.
- **Opus sub-agents for parallel design/modeling work** — target `{"providerInstanceId":"claudeAgent","model":"claude-opus-5-5"}`, e.g. split by subassembly (printer body/enclosure/door/glass; ACE Pro unit + spools; toolhead/gantry/bed visible through glass; materials+lighting+camera rig) once you've fixed the master dimensions and a shared Blender scene convention. You integrate and own final quality.
- Wait for children via the delegate tooling's notifications (don't poll in sleep loops).

## Tools available on this Mac
- Blender is installed: `/opt/homebrew/bin/blender` (also /Applications/Blender.app). Use it headless with Python scripts (`blender -b -P script.py`). Apple M5 Pro, 48 GB RAM — Cycles with Metal GPU is fine. Build the model procedurally via a checked-in Python build script (so it's reproducible/editable), plus save the `.blend`.
- Python3 on the Mac has no numpy/PIL by default; Blender's bundled Python does. `sips` exists for image conversion.
- Look at every reference photo you rely on (Read tool shows images). Compare your renders side-by-side against the photos and iterate until proportions, colors, and details match. Do several critique→fix passes.

## Where things go
Project dir: `<project-dir>/`
- Put everything under `model3d/`: `refs/` (photos + SOURCES.md), `blender/` (build script(s) + .blend), `renders/` (hero stills, comparison sheets), `device/` (assets for the screen), `README.md` (how to rebuild, decisions, what's accurate vs approximated).
- Add `model3d/refs/` to the project's `.gitignore` (third-party photos must not be committed). Don't commit anything.
- **Do NOT touch** `app/` (another engineer is changing it right now) and **do NOT ssh to or touch the printer** (192.0.2.147, a review is running on it). Integration into the app and on-panel testing will be done by the lead engineer from your `device/` output.

## Target display constraints (design within these)
- Panel: 800x480 px, ~217 PPI, viewed close, at an angle. Read `DESIGN.md` (approved design spec) and `mockups/ui-v7.html` / `mockups/screens-v7/*.png` to see the app's look: true-black background, dark surfaces (~#16181c), Inter font, accent = active filament color. The model will most likely sit as a hero on the idle Home screen (left/center area roughly 340x380 px to the right of a 104 px side rail) and possibly small on other screens — you decide the best size/placement and justify it; produce a mockup PNG of the Home screen with the model in place.
- Hardware: Rockchip RV1106 single-core Cortex-A7, NO GPU, LVGL 9 from Python. Real-time 3D is not feasible → deliver **pre-rendered frames**: a turntable sequence (e.g. 36–72 frames over 360°, or a limited arc like ±35° if that looks better) the app can step through on swipe and slowly auto-rotate. Frame size ≈ hero size at 1:1 pixels, rendered on pure black (#000) or with alpha, with a subtle floor shadow/reflection that blends into black. Provide frames as PNG (LVGL decodes PNG via lodepng) and note total size; keep total under ~25 MB.
- Nice-to-have state variants (your call on what is worth it): chamber light on vs off; ACE Pro spool colors that can match the live loaded filaments (e.g. render spools as a separate pass/mask so 4 slot colors can be tinted at runtime, or pre-render a small set). Current real spools: slot1 white PETG, slot2 grey #9EA6B4, slot3 charcoal #212721, slot4 blue #0086D6.
- Also deliver 2–3 hero stills (e.g. 3/4 front view) at panel size and at 2x for the owner to judge.

## Done means
Renders that hold up next to real photos (include a side-by-side comparison sheet), device frames + a `device/manifest.json` (frame count, size, angles, variants, file names), the Home-screen mockup, and the README. Report back: what you built, paths to the hero stills/comparison/mockup, frame specs, which sub-agents (GPT vs Opus) did what, and any accuracy gaps.
