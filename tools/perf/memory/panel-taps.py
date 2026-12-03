"""Exercise the same screen sequence with real evdev events under the panel lock."""
import json
from pathlib import Path
import runpy
import sys
import time

from panel_fixture import CONFIG, FILE


def tap(x, y):
    sys.argv = ['ktouch.py', str(x), str(y), '.15']
    runpy.run_path(str(Path(__file__).with_name('ktouch.py')))
    time.sleep(.45)


def state(name):
    data = {'status': {'print_stats': {'state': name, 'filename': FILE, 'print_duration': 2400,
                                      'info': {'current_layer': 48, 'total_layer': 119}},
                       'display_status': {'progress': .38}, 'virtual_sdcard': {'progress': .38}}}
    temp = CONFIG.with_suffix('.next')
    temp.write_text(json.dumps(data))
    temp.replace(CONFIG)


for _ in range(2):
    tap(52, 204)    # Files
    time.sleep(2)
    tap(752, 96)    # Next page
    tap(190, 96)    # Sort
    tap(190, 96)
    tap(52, 44)     # Home
    tap(604, 276)   # Start
    tap(300, 216)   # Slot picker
    tap(20, 420)
    tap(52, 124)    # Filament
    tap(52, 284)    # Controls
    tap(386, 96)    # Move
    tap(52, 438)    # Settings
    tap(52, 44)
state('printing')
time.sleep(3)
tap(522, 428)       # Tune
tap(399, 314)
state('complete')
time.sleep(3)
tap(690, 428)
state('printing')
time.sleep(2)
state('error')
time.sleep(2)
state('standby')
time.sleep(3)
