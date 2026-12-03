# 3D model

A procedural, photoreal Blender model of the Anycubic Kobra S1 Combo: the S1 printer and the ACE Pro with its
four spools. The whole scene is built from code, with no hand-edited `.blend`. It's pre-rendered into the two
runtime assets the app ships:

- **Home hero, the printer alone.** A 72-frame turntable, 336×428, drawn 1:1 at (104, 52). Every frame comes in
  light-on and light-off states, plus a filament-strand patch and tint mask, so the feed tube shows the loaded
  filament's real colour. → `app/hero/kobra_printer/`
- **ACE Pro, for the Filament screen.** One straight-front still, 384×296, with per-slot spool tint masks,
  empty-bay patches and tray-LED glows. → `app/assets/ace/`

<p align="center"><img src="../docs/media/renders/front_right.png" width="420" alt="Hero still"></p>

## Layout

| Path | What |
|---|---|
| `blender/build_kobra.py` | Builds the scene (modules → rig → look-dev) and saves `blender/kobra_s1_combo.blend` (tracked in Git LFS; a rebuild overwrites it) |
| `blender/kobra/common.py`, `materials.py` | Scene conventions, geometry helpers, the thin-glass shader, palette and slot colours |
| `blender/kobra/body.py`, `interior.py`, `ace.py` | S1 exterior, chamber (CoreXY, toolhead, bed), ACE Pro and spools |
| `blender/kobra/rig.py`, `look.py`, `studio.py` | Cycles setup (OptiX → CUDA → Metal → CPU), look-dev materials, product-studio lighting |
| `blender/kobra/printer_only.py` | The Home hero scene: hides the ACE, adds the PTFE feed-tube shader, the loaded-filament strand and a light-linked accent light |
| `blender/render_turntable.py` | 72-frame device turntable → `device/kobra_printer_master/` |
| `blender/render_ace.py` | ACE Pro still and masks → `device/ace_master/` |
| `blender/post.py`, `dither6.py` | Supersample finishing (Lanczos-3, unsharp, highlight shoulder at 216, TPDF dither, toe to black) and the 6-bit panel dither |
| `blender/pack_device.py` | Packs masters into the app format (`xrgb8888-zlib`, `a8-zlib`, `argb8888-zlib`) |
| `blender/render_stills.py`, `render_views.py`, `composite.py`, `compare.py` | README stills, test views, runtime-exact composite previews, reference comparison sheet |
| `blender/render_device.py`, `render_heroes.py` | v1 pipeline, kept for reference |
| `device/screen_ui*.png` | Textures for the printer's own touchscreen in the scene (host renders of this app's Home) |
| `mockup/` | Home-screen mockup used for review renders |
| `build_all.sh` | Rebuilds everything |

## Rebuild

Blender 5.3 (5.2 also works). On Windows, Git Bash finds it at the default install path. Elsewhere, set
`BLENDER=/path/to/blender`.

```sh
cd model3d
./build_all.sh quick      # smoke test: 4 frames, low samples
./build_all.sh            # full render and pack
```

| Step | Time (RTX 3060 Laptop) |
|---|---|
| Printer turntable (on + off + strand passes) | ~45 min |
| ACE pack (4× supersampling, 4 masks, 10 empty runs, 4 LEDs) | ~20 min |
| Stills | ~10 min |

Then copy `device/kobra_printer/` to `app/hero/kobra_printer/` and `device/ace/` to `app/assets/ace/`, rebake
the boot assets ([native/README.md](../native/README.md#boot-assets)), and regenerate the app manifest
(`scripts/verify.sh --update`).

To render the ACE at native 4K for media, run this from `model3d/`. The still uses the scene’s filament
colours and physical winding pitch.

```sh
blender -b -P blender/render_ace.py -- --require-gpu --still /path/to/ace-front-4k.png
```

Generated masters, packs and renders are git-ignored. The saved scene `blender/kobra_s1_combo.blend` is tracked
in Git LFS: it is the base scene `build_kobra.py` saved on 2026-12-02 (modules, rig and look-dev; the render scripts
apply `studio.py` and `printer_only.py` on top at render time), so the model can be opened without a build. A rebuild
overwrites it. Reference photos of the real machine (used only for the comparison sheet) are third-party images.
They aren't in the repository, but `refs/*/SOURCES.md` and `refs/specs/SPECS.md` list where each one came from, so
you can fetch them into `model3d/refs/` if you need the sheet.

Since r4 the printer turntable also bakes a **display layer** for the printer's own touchscreen (a per-frame gain
mask plus a UV map), which the app uses to composite its live status face into the hero. `render_turntable.py
--display-bake 1` renders it and `pack_device.py` packs it as `display/*.a8.z` and `display/uv_*.uv.z`. The format
and the checks are described in [tools/design3d/integ3d/home/DISPLAY-BAKE.md](../tools/design3d/integ3d/home/DISPLAY-BAKE.md).
The modelling notes for each module are in `blender/kobra/*_notes.md`.

## Spec

The geometry spec the model was built against is [blender/SPEC.md](blender/SPEC.md).
