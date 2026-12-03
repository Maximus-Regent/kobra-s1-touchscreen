#!/usr/bin/env python3
"""Dry-run both kit modes and the rotated pixel check without touching a printer."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


track = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('measure_final', track / 'measure-final.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)

screen = monitor.Scanout()
image = bytearray(800 * 480 * 4)
for y, color in zip((40, 120), monitor.HOME):
    offset = ((479 - y) * 800 + (799 - 18)) * 4
    image[offset:offset + 3] = color.to_bytes(3, 'little')
screen.page = lambda: (image, 3200)
assert screen.rail() == monitor.HOME
dot = ((479 - 30) * 800 + (799 - 129)) * 4
image[dot:dot + 3] = bytes.fromhex('99908a')
assert not screen.home_ready()
image[dot:dot + 3] = bytes.fromhex('8ad84f')
assert screen.home_ready()

order = []

class StubScanout:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def home_ready(self):
        order.append('check Home')
        return order.count('check Home') == 2

    def rail(self):
        order.append('read scanout')
        return monitor.FILAMENT if 'inject' in order else monitor.HOME


monitor.Scanout = StubScanout
monitor.guard_lock = lambda owner: order.append('check lock')
monitor.require_ui_input = lambda pid: order.append('check input')
monitor.deployed_pid = lambda: 12
monitor.inject_filament = lambda: order.append('inject')
monitor.accepted_tap(12, 'lead')
assert order == ['check Home', 'check Home', 'check lock', 'check input', 'inject', 'read scanout']

with tempfile.TemporaryDirectory(prefix='startup-final-') as directory:
    root = Path(directory) / 'perf/startup'
    root.mkdir(parents=True)
    shutil.copyfile(track.parents[1] / 'ktouch.py', root.parents[1] / 'ktouch.py')
    log = root / 'app.log'
    log.write_bytes(b'[startup uptime=1.23] home rendered\n')
    log.with_name('app.log.1').write_bytes(b'[startup uptime=0.21] launching main.py\n')
    assert monitor.marks(log, 1) == [(1.23, 'home rendered')]
    for file in ('measure-final.py', 'measure-final.sh', 'measure-boot.sh'):
        shutil.copyfile(track / file, root / file)
    ssh = root / 'ssh'
    ssh.write_text('''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

command = sys.argv[-1]
probe = sys.stdin.read()
assert ' reboot ' not in command
new = 'c132177b-ff7c-468f-8e5d-163a4ee165ab'
old = 'c0f16ac7-b4b7-4a2a-83ed-bd0b7f80ead3'
counter = Path(os.environ['STARTUP_TEST_COUNTER'])
if command.startswith('python -B - restart'):
    assert "['sh', 'app.sh', 'start']" in probe
    assert command.endswith('--synthetic-tap') and 'KTOUCH_SOURCE = ' in probe
    for run in range(1, 6):
        print(json.dumps(dict(kind='restart', run=run, launch_to_home_s=2.5,
                              launch_to_tap_s=4.7, home_to_tap_s=2.2)))
elif command.startswith('python -B - boot'):
    assert new in command
    assert command.endswith('--synthetic-tap') and 'KTOUCH_SOURCE = ' in probe
    print(json.dumps(dict(kind='boot', first_frame_source='boot player first frame written',
                          first_frame_uptime=44.0, home_uptime=47.2, tap_uptime=49.5)))
else:
    assert sys.argv[-2:] == ['sh', '-s']
    if not counter.exists():
        counter.touch()
        print(f'BOOT {old} uptime=1000.00 btime=0')
    else:
        print(f'BOOT {new} uptime=47.30 btime=0')
        print('/tmp/kobra-ui.log: [startup uptime=47.20] home rendered')
''')
    ssh.chmod(0o755)
    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'],
               STARTUP_TEST_COUNTER=str(root / 'counter'), KOBRA_BOOT_TIMEOUT='5')
    restart = subprocess.run(['bash', 'measure-final.sh', 'restart', '--synthetic-tap'], cwd=root, env=env, check=True,
                             capture_output=True, text=True)
    assert 'launch_to_home_s median=2.500' in restart.stdout
    assert sum(line.startswith('{') for line in restart.stdout.splitlines()) == 5
    boot = subprocess.run(['bash', 'measure-final.sh', 'boot', '--synthetic-tap'], cwd=root, env=env,
                          capture_output=True, text=True)
    assert boot.returncode == 0, boot.stdout + boot.stderr
    assert 'kernel boot → first presented Home: 47.200 s' in boot.stdout
    assert 'kernel boot → accepted synthetic Filament tap: 49.500 s' in boot.stdout
print('PASS unattended five-restart and reboot transcripts, tap ordering and rotated rail pixels')
