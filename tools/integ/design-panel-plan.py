"""Generate the r5 panel sequence plus the sign-off review's extra frames."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys


design = Path(__file__).resolve().parent.parent / 'design' / 'tools'
sys.path.insert(0, str(design))
os.environ['KOBRA_CAPTURE_ROUND'] = 'r5'
os.environ['KOBRA_R4_HOST'] = '1'  # Advance the offline fixture's elapsed time, which is a visual state.
from r5_scenarios import panel
from r4_fixture import OWNER_FILE, THREE_TOOL
from r4_scenarios import fake, print_state, shot, tap_expected


shot('47-startup')
fake()
tap_expected(52, 44, '02-home')
shot('02-home')
scenario = io.StringIO()
with redirect_stdout(scenario):
    panel()
steps = scenario.getvalue().replace('shot r5-04-files\n', 'shot r5-04-files\n'
                                   'tap 752 96\nwait 1.4\nshot r5-05-files-page-2\n'
                                   'tap 680 96\nwait 1.4\n', 1)
hotter = print_state('printing')
hotter['extruder']['temperature'] = 231
ready_print = 'tap_expected 604 274 r5-31-printing\n'
steps = steps.replace(ready_print, ready_print + 'tap_expected 532 428 r5-32-tune\n'
                      'shot r5-32-tune\nremember_frame\n'
                      f"fake {json.dumps({'status': hotter})}\nwait 1.5\n"
                      'assert_frozen\ntap 400 308\nwait 0.5\n', 1)
print(steps, end='')

fake()
tap_expected(690, 428, '02-home')
tap_expected(52, 124, '19-filament')
shot('19-filament')
shot('ace-owner-palette')
tap_expected(624, 315, '20-filament-empty-slot')
shot('20-filament-empty-slot')
fake(four_pla=True)
shot('ace-four-colours')

for colour in ('f5f5f5', 'e53935'):
    state = print_state('printing')
    state['mmu'].update(filament='loaded', gate_color=['f5f5f5', colour, '949aa2', '5479e6'])
    fake(status=state)
    tap_expected(76, 34, '35-home-printing')
    shot('35-home-printing' if colour == 'f5f5f5' else 'home-printing-red-telemetry')
    tap_expected(604, 274, '31-printing')
    fake(status=print_state('paused', message='Print paused from the screen.'))
    shot('41-paused')

fake(files=[OWNER_FILE, THREE_TOOL], four_pla=True)
tap_expected(690, 428, 'idle-home')
tap_expected(52, 204, '81-files-three-filament-chip')
shot('81-files-three-filament-chip')
tap_expected(452, 208, '80-start-three-filaments')
shot('80-start-three-filaments')
fake()
tap_expected(52, 44, '02-home')
# Warm the hero in RICH with each loaded colour. A LEAN print holds its last painted model.
print('wait 11')
for colour in ('f5f5f5', '0b0b0b', 'e53935', 'f4cc2d'):
    fake(status={'mmu': {'gate': 1, 'filament': 'loaded',
                         'gate_color': ['f5f5f5', colour, '949aa2', '5479e6']}})
    shot('home-colour-' + colour)
    if colour == 'e53935':
        shot('home-red-filament')
fake()
fake(dim=True)
print('wake 52 124 r5-51-wake-from-dim')
fake()
tap_expected(52, 442, '27-settings')
shot('27-settings')
tap_expected(52, 286, 'controls')
print('tap 376 96')
print('wait 0.6')
fake(notice="Move didn't work: Must home axis first: 0.000 0.000 0.000 [0.000]",
     notice_error=True)
shot('26-move-error')
print('tap 20 20')
fake(fallback=True)
tap_expected(52, 442, '50-screen-fallback')
shot('50-screen-fallback')
