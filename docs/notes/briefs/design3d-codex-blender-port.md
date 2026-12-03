# Codex brief: port the Kobra S1 Combo Blender build to this Windows machine (Blender 5.3, RTX 3060 OptiX) + render benchmarks

You do production/porting work for the DESIGN LEAD (Claude Opus) of a photoreal 3D model of an Anycubic Kobra S1
Combo 3D printer. **Do not change the look**: no geometry, material, lighting, camera or colour changes (the lead
is redesigning those in parallel right after you). Your job: make the existing procedural build run cleanly and
fast on this machine, and measure render cost so the lead can pick resolution/samples.

## Machine
Windows 11, RTX 3060 Laptop GPU (6 GB), Blender 5.3 at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`
(the model was built with Blender 5.2 on macOS/Metal). Chrome at
`C:\Program Files\Google\Chrome\Application\chrome.exe`. Shells: PowerShell and Git Bash on Windows; WSL
Ubuntu-24.04 also exists (but run Blender as the Windows exe). Project:
`C:\Users\<user>\kobra-s1\project\model3d\` (README.md explains everything — read it, and
`blender/build_kobra.py`, `blender/kobra/*.py`, `blender/render_*.py`, `blender/compare.py`,
`blender/composite.py`, `build_all.sh`).

## Tasks
1. Back up `blender/kobra_s1_combo.blend` to `blender/kobra_s1_combo.mac52.blend` (once). Do not delete anything
   in `renders/` or `device/`.
2. Port the Mac-specific bits:
   - `blender/kobra/rig.py`: Cycles device: try OPTIX, fall back to CUDA, then CPU; enable only the GPU devices
     (not the CPU in hybrid). Studio HDRI lookup: use Blender's own datafiles via
     `bpy.utils.system_resource('DATAFILES', path='studiolights/world/studio.exr')` (fallback glob), so it works on
     any OS. OIDN denoiser on GPU if available (`denoising_use_gpu`). Print which device/denoiser is used.
   - `blender/compare.py`: Chrome path per OS (Windows path above).
   - `build_all.sh`: make it a portable **bash** script (runs in Git Bash and on macOS): Blender path from `$BLENDER`
     env var, else the Windows path above, else `/opt/homebrew/bin/blender`; Chrome likewise. Keep its steps and
     options identical otherwise. Use `cygpath -w` where a Windows exe needs a Windows path (Git Bash).
   Keep each change minimal and commented.
3. Run `blender -b -P blender/build_kobra.py` with 5.3. Fix any 5.3 API incompatibilities / warnings / missing
   nodes or inputs (search the log for `Error`, `Warning`, `KeyError`, `AttributeError`, deprecation notes). The
   resulting scene must be the same as before. Verify by rendering `blender/render_heroes.py` at low samples
   (e.g. `--samples 64`, output to a scratch dir, NOT over `renders/`; add an `--out` option if needed) and
   comparing it visually (Read the PNGs) with `project/model3d/renders/hero_front_right_1x.png` /
   `hero_front_right_2x.png`. Report any visible differences (5.2 → 5.3 shading changes, e.g. Principled BSDF,
   thin-film, light linking, view transform "Khronos PBR Neutral").
4. Benchmarks on the 3060 (OptiX; note VRAM use from the Cycles log / `nvidia-smi`), all for the hero camera of
   `render_device.py` (turntable frame 0: open the .blend, run its `fit_camera()` logic or reuse the script with
   `--frames 0 --only base`): resolution 304×404, 608×808, 912×1212, 1216×1616 × samples 128 / 256 / 512 ×
   adaptive on/off, denoise on (OIDN GPU). Record seconds per frame (incl. BVH build / scene sync, and pure
   render), and save each output for the lead (`C:\Users\<user>\kobra-s1\scratch\design3d\port\bench\`).
   Also time one 912×1212 render with `max_bounces` 8 vs 16 and transmission 8 vs 16 (report visible differences:
   save both).
   Tip: running many renders inside ONE Blender process (loop in a script) avoids reloading the scene each time.
5. Write `C:\Users\<user>\kobra-s1\scratch\design3d\port\PORT.md`: what you changed (file + reason), the
   5.3 issues found/fixed, the benchmark table, recommended settings for (a) 72-frame turntable at 3× supersampling
   and (b) hero stills, estimated total time for 72 frames × 5 renders per frame at those settings.

## Rules
- Only edit files under `C:\Users\<user>\kobra-s1\project\model3d\` (blender scripts + build_all.sh) and
  write outputs under `C:\Users\<user>\kobra-s1\scratch\design3d\port\`. Nothing else.
- Do not touch the printer, `project/app/`, or anything under `scratch/perf/`. No git commits. No secrets.
- Don't leave Blender processes running when you finish. The GPU has only 6 GB: one Blender at a time.
- Final message: the changes, the 5.3 issues, the benchmark table, recommended settings, paths.
