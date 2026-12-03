#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
scratch=$(cd ../.. && pwd)
export KOBRA_FAKE_LIVE_PRINT=1 KOBRA_FAKE_REAL=http://127.0.0.1:1
export KOBRA_FAKE_CONFIG=/dev/null KOBRA_FAKE_PORT=17299
export PYTHONPATH="$scratch"
proxy=${1:-panel}
case "$proxy" in
    panel) python3 -B "$scratch/fakemoon.py" & ;;
    host)
        python3 -B - "$scratch/design/host/fakemoon_host.py" <<'PY' &
import os
import runpy
import sys
from http.server import ThreadingHTTPServer

handler = runpy.run_path(sys.argv[1])['H']
with ThreadingHTTPServer(('127.0.0.1', int(os.environ['KOBRA_FAKE_PORT'])), handler) as server:
    server.serve_forever()
PY
        ;;
    *) exit 2 ;;
esac
fake=$!
trap 'kill "$fake" 2>/dev/null || true' EXIT
python3 -B - <<'PY'
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from live_fixture import FILENAME, changes, status_snapshot
from moonwire import PING, PONG, TEXT, WebSocket

base = 'http://127.0.0.1:17299'
for _ in range(30):
    try:
        with urlopen(base + '/server/info', timeout=1) as r:
            assert json.load(r)['result']['klippy_connected']
        break
    except URLError:
        time.sleep(.05)
else:
    raise AssertionError('synthetic HTTP server did not bind')

with urlopen(base + '/printer/objects/query?print_stats&extruder=temperature&fan=speed') as r:
    status = json.load(r)['result']['status']
assert status['print_stats']['filename'] == FILENAME
assert status['print_stats']['state'] == 'printing'
assert set(status['extruder']) == {'temperature'}
assert set(status['fan']) == {'speed'}
try:
    urlopen(base + '/unsupported', timeout=1)
except HTTPError as error:
    assert error.code == 404
else:
    raise AssertionError('unsupported GET reached the backend')

socket = WebSocket.connect(base)
try:
    socket.send_json({'jsonrpc': '2.0', 'method': 'printer.objects.subscribe', 'id': 1,
                      'params': {'objects': {'print_stats': ['print_duration'], 'extruder': ['temperature']}}})
    kind, payload = socket.receive(2)
    assert kind == TEXT
    result = json.loads(payload)['result']
    assert set(result['status']['print_stats']) == {'print_duration'}
    kind, payload = socket.receive(2)
    update = json.loads(payload)
    assert kind == TEXT and update['method'] == 'notify_status_update'
    delta, updated_at = update['params']
    assert updated_at > result['eventtime']
    assert delta['print_stats']['print_duration'] > result['status']['print_stats']['print_duration']
    socket.send(PING, b'print-live')
    until = time.monotonic() + 2
    while time.monotonic() < until:
        reply = socket.receive(max(0, until - time.monotonic()))
        if reply == (PONG, b'print-live'):
            break
    else:
        raise AssertionError('missing RFC 6455 Pong')
finally:
    socket.close()

status = status_snapshot(0)
assert not changes(status, status_snapshot(.24))
assert 'mmu' in changes(status, status_snapshot(53))
assert status_snapshot(120)['print_stats']['info']['current_layer'] > status['print_stats']['info']['current_layer']
print('HTTP snapshot, filtered WS snapshot and delta, Ping/Pong, isolated route, and fixture cadence OK')
PY
