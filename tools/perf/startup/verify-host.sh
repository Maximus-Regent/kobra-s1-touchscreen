#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
candidate=$(realpath "${1:-integ-candidate}")
python3 - "$candidate" <<'PY'
from pathlib import Path
import sys
for path in Path(sys.argv[1]).glob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')
PY
sh -n "$candidate/app.sh"
sh -n "$candidate/kobra-ui.sh"

temp=$(mktemp -d)
first='' optional='' foreign=''
trap 'for p in "$first" "$optional" "$foreign"; do if [[ -n $p ]]; then kill "$p" 2>/dev/null || true; fi; done; rm -r -- "$temp"' EXIT
mkdir "$temp/app" "$temp/other"
printf 'import time\ntime.sleep(30)\n' | tee "$temp/app/main.py" > "$temp/other/main.py"
printf 'log() { :; }\n' > "$temp/tools.sh"
printf 'pass\n' > "$temp/app/kms_restore.py"
sed -e "1c. '$temp/tools.sh'" \
    -e "s|/tmp/kobra-ui\(-app\)\?.pid|$temp/kobra-ui\1.pid|g" \
    "$candidate/app.sh" > "$temp/app/app.sh"
# Linux ps has different columns from printer BusyBox ps. Match its documented layout.
mkdir "$temp/bin"
printf '%s\n' '#!/bin/sh' 'exec /bin/ps -e -o pid,user,vsz,stat,args' > "$temp/bin/ps"
printf '%s\n' '#!/bin/sh' 'exec python3 "$@"' > "$temp/bin/python"
chmod +x "$temp/bin/ps" "$temp/bin/python"
(cd "$temp/app" && exec python3 main.py) & first=$!
(cd "$temp/app" && exec python3 -X dev "$temp/app/main.py") & optional=$!
(cd "$temp/other" && exec python3 main.py) & foreign=$!
printf '%s\n' "$foreign" > "$temp/kobra-ui-app.pid"
touch "$temp/app/.skip-once"
sleep .1
PATH="$temp/bin:$PATH" sh "$temp/app/app.sh" start
! wait "$first" 2>/dev/null
! wait "$optional" 2>/dev/null
first='' optional=''
kill -0 "$foreign"
test ! -e "$temp/app/.skip-once"
test ! -e "$temp/kobra-ui-app.pid"
printf 'PASS orphan main.py cleanup, foreign PID protection, and skip-once consumption\n'

# Source only the gate. Stub the process listing, association state, and leased address.
source <(sed -n '/^has_ipv4() {/,/^pause_stock() {/p' "$candidate/kobra-ui.sh" | sed '$d')
lease=''
association=SCANNING
supplicant=''
dhcp=''
ps() { printf '%s\n' "$supplicant" "$dhcp"; }
wpa_cli() { printf 'wpa_state=%s\n' "$association"; }
ifconfig() { printf '%s\n' "$lease"; }
if wifi_gate; then exit 1; fi
supplicant='1540 root 1288 S wpa_supplicant -i wlan0'
dhcp='1929 root 1236 S udhcpc -b -i wlan0'
if wifi_gate; then exit 1; fi
association=COMPLETED
[[ $(wifi_gate) == connecting ]]
dhcp='1929 root 1236 Z udhcpc -b -i wlan0'
if wifi_gate; then exit 1; fi
lease='    inet addr:192.0.2.1'
[[ $(wifi_gate) == starting ]]
association=''
[[ $(wifi_gate) == starting ]]
printf 'PASS stock provisioning, authenticated pending DHCP, leased, and legacy Wi-Fi gates\n'

python3 - "$candidate/main.py" "$temp" <<'PY'
import ast
import fcntl
import logging
import os
from pathlib import Path
import sys
import threading
import time

main, root = map(Path, sys.argv[1:])
tree = ast.parse(main.read_text())
fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'finish_boot_player')
namespace = dict(os=os, time=time, log=logging.getLogger('handoff'))
exec(compile(ast.Module(body=[fn], type_ignores=[]), str(main), 'exec'), namespace)
finish = namespace['finish_boot_player']
assert finish() == (None, None)

stage = root / 'stage'
handoff = root / 'handoff'
lock = root / 'stage.lock'
stage.write_text('connecting\n')
os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(handoff))
locked = threading.Event()

def player():
    with lock.open('w') as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked.set()
        while stage.read_text() != 'handoff\n':
            time.sleep(.005)
        handoff.write_text('v1 17 1000 example-pack example-digest\n')

thread = threading.Thread(target=player, daemon=True)
thread.start()
assert locked.wait(timeout=1)
assert finish() == (17, 'example-pack')
thread.join(timeout=1)
assert not thread.is_alive()
print('PASS boot player lock and frame handoff')
PY

PYTHONPATH="$candidate" python3 - <<'PY'
import threading
import moon

status_ready = threading.Event()
background_ready = threading.Event()
background = []

def request(path, **_):
    assert path.startswith('/printer/objects/query?')
    status_ready.set()
    return {'result': {'status': {'webhooks': {'state': 'ready'}}}}

def files(self):
    background.append('files')
    self._last_files = moon.time.monotonic()

def net(self):
    background.append('net')
    background_ready.set()

moon._req = request
if hasattr(moon.Moon, '_subscribe'):
    import tempfile
    from types import SimpleNamespace

    socket_connected = threading.Event()
    notices = []

    def socket_up(_base):
        socket_connected.set()
        return SimpleNamespace(close=lambda: None)

    def fake_request(path, **options):
        if path.startswith('/printer/objects/query?'):
            status_ready.set()
            return {'result': {'status': {'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'}}}}
        background.append(path)
        return {'result': [] if path == '/server/files/list' else {'jobs': []}}

    moon._req = fake_request
    moon.WebSocket.connect = socket_up
    moon.Moon._subscription_session = lambda *args: threading.Event().wait(5)
    moon.Moon._read_net = net
    with tempfile.TemporaryDirectory() as empty:
        moon.GCODES = moon.CACHE = empty
        client = moon.Moon(defer_background=True, notify=lambda: notices.append(client.files_ready)
                           if 'client' in globals() else None)
        assert status_ready.wait(1)
        assert not socket_connected.is_set() and not background
        client._schedule_refresh('files')
        client.start_background()
        assert socket_connected.wait(2)
        assert background_ready.wait(2)
        deadline = moon.time.monotonic() + 2
        while not client.files_ready and moon.time.monotonic() < deadline:
            moon.time.sleep(.01)
        assert client.files_ready and True in notices
    print('PASS bounded status bootstrap, post-paint websocket/catalog gates and empty-catalog wake')
else:
    moon.Moon._poll_light = lambda self: background.append('light')
    moon.Moon.refresh_files = files
    moon.Moon._poll_net = net
    client = moon.Moon(defer_background=True)
    assert status_ready.wait(1)
    assert not background
    client.start_background()
    assert background_ready.wait(2)
    assert background == ['light', 'files', 'net']
    print('PASS minimal initial status query and post-paint ancillary work')
PY

if grep -q '_first_mirror' "$candidate/kms_display.py" 2>/dev/null; then
    PYTHONPATH="$candidate" python3 - <<'PY'
from types import SimpleNamespace
from kms_display import Scanout

scanout = Scanout.__new__(Scanout)
scanout._back = 0
scanout._pending = False
scanout._first_mirror = ()
scanout._fb0 = bytearray(b'boot frame')
events = []
pixels = b'fully HOME'

def copy_to_fb0(source, offset, width, _height):
    source[offset:offset + width] = pixels[offset:offset + width]
    events.append('mirror')

def queue(_id):
    events.append('queued')

def wait():
    assert bytes(scanout._fb0) == b'boot frame'
    events.append('flip complete')
    return 23

scanout._copy = copy_to_fb0
scanout._device = SimpleNamespace(queue=queue, wait=wait)
home = SimpleNamespace(fb_id=1)
damage = [(0, len(pixels), 1)]
scanout._queue(home, damage)
assert bytes(scanout._fb0) == b'boot frame'
assert events == ['queued']
assert scanout.wait_idle() == 23
assert bytes(scanout._fb0) == pixels
assert events == ['queued', 'flip complete', 'mirror']
pixels = b'next frame'
scanout._queue(home, damage)
assert bytes(scanout._fb0) == pixels
assert events[-2:] == ['mirror', 'queued']
print('PASS fb0 boot frame stays intact through first KMS flip, later flips mirror before submit')
PY
fi
