"""Write the round 3 capture table and check frame size and adjacent duplicates."""
from pathlib import Path
import os
from subprocess import check_output
import sys

from PIL import Image

DESIGN = Path(__file__).resolve().parents[1]
PANEL, HOST = DESIGN / 'after-proto', DESIGN / 'after-host'
tools = DESIGN / 'tools'
env = dict(os.environ)
env.pop('KOBRA_R3_HOST', None)
scenario = check_output([sys.executable, tools / 'r3_scenarios.py', 'browse'], env=env, text=True)
shots = ['r3-01-first-frame']
for line in scenario.splitlines():
    fields = line.split()
    if fields[0] in ('shot', 'capture_hold', 'wake'):
        shots.append(fields[-1])

rows, previous, n = [], None, 0
for state in shots:
    file = state + '.png'
    panel, host = PANEL / file, HOST / file
    for image in (panel, host):
        if image.exists():
            with Image.open(image) as im:
                if im.size != (800, 480):
                    raise ValueError(f'{image} has size {im.size}')
    if panel.exists():
        content = panel.read_bytes()
        if content == previous:
            raise ValueError(f'{panel} duplicates the previous panel frame')
        previous = content
        n += 1
    label = state.split('-', 2)[2].replace('-', ' ')
    rows.append(f'| {label} | ' + (f'[{file}]({file})' if panel.exists() else 'Pending')
                + ' | ' + (f'[{file}](../after-host/{file})' if host.exists() else '—') + ' |')

header = f'''# Round 3 prototype captures

{n} of {len(shots)} round 3 framebuffer captures from the 800×480 Kobra S1 panel. The fixture uses a
local synthetic Moonraker server on port 7199. The host column is the separate headless LVGL run.

The capture runner navigates and waits for LVGL to commit the frame, checks state-specific labels,
then captures the framebuffer and compares successive PNGs with `cmp`. The first frame is read immediately
after the test app's first refresh. The wake frame uses a backlight transition from 70 to 255 and a
touch over the primary button. The same touch is consumed by the wake guard.

Use `tools/prepare-r3.sh panel` before `tools/cap_r.sh browse` to stage and run the complete matrix.
Run `cap_r.sh printing` or `cap_r.sh system` for a shorter repeat. The `finish` group starts at
Controls during a print, and `outcomes` starts at busy Start. All panel sessions use the shared FIFO
queue. Round 1 and 2 images remain in this directory for comparison.

| State | Panel | Headless LVGL |
|---|---|---|
'''
(PANEL / 'README.md').write_text(header + '\n'.join(rows) + '\n', encoding='utf-8')
print(f'{n}/{len(shots)} panel captures')
