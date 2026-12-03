#!/usr/bin/env python3
"""Check the first presented view and recovery against a delayed Moonraker proxy."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


track = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('app', type=Path)
args = parser.parse_args()
env = {key: value for key, value in os.environ.items()
       if not key.startswith('KOBRA_BOOT_') and key != 'KOBRA_SPLASH_SHOWN'}

for delay in (1, 5):
    command = [sys.executable, str(track / 'host-cold.py'), str(args.app),
               '--emulated-kms', '--proxy-delay', str(delay)]
    run = subprocess.run(command, env=env, text=True, stdout=subprocess.PIPE, timeout=20)
    print(f'Proxy delay {delay}s\n{run.stdout}', end='', flush=True)
    run.check_returncode()
    rows = next(line.removeprefix('Presented views ') for line in run.stdout.splitlines()
                if line.startswith('Presented views '))
    frames = json.loads(rows)
    assert frames[0][1:] == ['home', 0x8A9099, '', '', True], frames
    assert frames[-1][1:] == ['home', 0x4FD88A, 23, 24, False], frames
    assert not any(row[1] == 'home' and 0 in row[3:5] for row in frames), frames
    offline = [row[0] for row in frames if row[1] == 'offline']
    if delay == 1:
        assert not offline, frames
    else:
        assert offline and 3 <= offline[0] < delay, frames
