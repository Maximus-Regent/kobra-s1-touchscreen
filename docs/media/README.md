# README media

Everything the README and docs show lives here, with stable file names, so a new render or screenshot is a
drop-in replacement with no Markdown edits.

| Path | Used by | Source | Format and budget |
|---|---|---|---|
| `renders/hero.jpg` | README banner | `model3d` `render_stills.py`, front-right detail still | JPEG, 900 px wide, ≤ 300 KB |
| `renders/turntable.webp` | README | `device/kobra_printer_master/light_on/f000–f071.png`, 12 fps loop | animated WebP, ≤ 2 MB |
| `renders/ace.png` | README, DESIGN | `composite.py` preview of the ACE with real slot colours | PNG |
| `renders/{front_right,front_left,rear_right,front_right_light_off,front_right_red}.png` | DESIGN | `render_stills.py` 2× stills | PNG, ≤ 500 KB each |
| `renders/home-r41-before-after.jpg` | DESIGN | Home hero pack `c52b0a1be898…` against r4.1 `63aed96f15af…` with the r5 Home on the display layer, f000 and f036, lamp on and off | JPEG, ≤ 500 KB |
| `renders/status-faces-r41-states.jpg` | DESIGN | The seven status faces on the hero's screen at f000, f012 and f066, lamp on and off, at 1:1 and 3× (r4.1 faces) | JPEG, 1600 px wide, ≤ 500 KB |
| `renders/status-faces-r42-progress.png` | DESIGN | Printing and Heating faces, r4.1 against r4.2 | PNG, 1:1, ≤ 500 KB |
| `screens/ux2-*.png` | CHANGELOG, PRs | Walkthrough-2 before and after strips: Home status word (N1), loaded tube colour (M3), Resume interlock (N2) | PNG, labelled 800×480 host captures |
| `panel/l1711-rel/*.png` | PRs, PERFORMANCE evidence | Physical scanout captures from the L17.11-REL panel hold: Filament with the ACE, Home with the lamp off and on, Home with blue, red and white loaded | PNG, 800×480, decoded from confirmed KMS scanout |
| `screens/*.png` | README, DESIGN | 800×480 panel or host captures of the app | PNG |
| `before-after/*-compare.png` | docs/notes | Sprint report crops of the old app against the new design: Home hero, ACE spool row, Files thumbnail, icon row | PNG, labelled, ≤ 150 KB each |

## Swapping in a new render

1. Render the stills (`model3d/build_all.sh`, or `render_stills.py` alone).
2. Regenerate the media at the same names and budgets, for example with Pillow:

   ```python
   from PIL import Image
   hero = Image.open('model3d/renders/printer_hero_front_right_detail.png').convert('RGB')
   hero.resize((900, round(hero.height * 900 / hero.width)), Image.LANCZOS).save(
       'docs/media/renders/hero.jpg', quality=90, optimize=True, progressive=True)
   frames = [Image.open(f'model3d/device/kobra_printer_master/light_on/f{i:03d}.png').convert('RGB') for i in range(72)]
   frames[0].save('docs/media/renders/turntable.webp', save_all=True, append_images=frames[1:],
                  duration=83, loop=0, quality=82, method=6)
   ```

3. Open a `media/…` PR with before and after thumbnails in the description.

## Screenshot hygiene

Screenshots must not show LAN addresses, network names, serial numbers or anything else that identifies a
real installation. Redact them before committing. The Settings capture shows placeholder text in the Wi-Fi
row.
