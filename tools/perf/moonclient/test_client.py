"""Host checks for app telemetry and each supported fake entry point."""

import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = HERE.parents[1]
sys.path.insert(0, str(HERE / 'app'))
sys.path.append(str(SCRATCH / 'perf' / 'print-live'))
from moon import Moon, _merge_status, _subscription
import moon
from moonwire import PING, PONG, TEXT, WebSocket


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_until(check, timeout=6):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if check():
            return
        time.sleep(.02)
    raise AssertionError('Timed out waiting for ' + check.__name__)


def start(handler, directory):
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    server.job_dir = Path(directory)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, 'http://127.0.0.1:' + str(server.server_port)


def rpc_check(base):
    ws = WebSocket.connect(base)
    try:
        ws.send_json({'jsonrpc': '2.0', 'id': 1, 'method': 'printer.objects.subscribe',
                      'params': {'objects': {'print_stats': ['state', 'print_duration']}}})
        opcode, frame = ws.receive(2)
        assert opcode == TEXT
        result = json.loads(frame)['result']
        assert set(result['status']) == {'print_stats'}, result
        assert set(result['status']['print_stats']) == {'state', 'print_duration'}, result
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            frame = ws.receive(.3)
            if frame is not None and frame[0] == TEXT:
                update = json.loads(frame[1])
                assert update['method'] == 'notify_status_update', update
                assert set(update['params'][0]['print_stats']) == {'print_duration'}, update
                break
        else:
            raise AssertionError('missing delta')
        ws.send(PING, b'hello')
        while time.monotonic() < deadline:
            frame = ws.receive(.1)
            if frame == (PONG, b'hello'):
                break
        else:
            raise AssertionError('missing pong')
    finally:
        ws.close()


def check_updates(base, config):
    notices = []
    moon.BASE = base
    client = Moon(notify=lambda: notices.append(threading.get_ident()))
    wait_until(lambda: client.state.get('online'))
    client.set_view('print')
    wait_until(lambda: 'info' in client.state.get('print_stats', {}) and 'mmu' in client.state)
    old = client.state
    wait_until(lambda: client.state.get('print_stats', {}).get('print_duration', 0) > old['print_stats']['print_duration'])
    assert old['print_stats']['info']['total_layer'] == 180
    assert 'mmu_machine' not in client.state
    client.set_view('move')
    wait_until(lambda: 'toolhead' in client.state and 'gcode_move' not in client.state)
    assert 'mmu' not in client.state
    config.write_text('{"down":true}')
    wait_until(lambda: client.state.get('stale') or not client.state.get('online'))
    assert client.last_online.get('online') and client.offline_since is not None
    wait_until(lambda: not client.state.get('online'))
    config.write_text('{}')
    wait_until(lambda: client.state.get('online') and client.offline_since is None)
    assert len(notices) >= 4 and threading.get_ident() not in notices


def check_read_only_relay(path, directory):
    backend = load(path)
    upstream_config = Path(directory) / 'upstream.json'
    upstream_config.write_text('{"live_print":true}')
    backend.CONFIG = str(upstream_config)
    server, upstream = start(backend.H, directory)
    proxy = load(path)
    proxy.REAL = upstream
    edge, base = start(proxy.H, directory)
    try:
        rpc_check(base)
        ws = WebSocket.connect(base)
        try:
            ws.send_json({'jsonrpc': '2.0', 'id': 5, 'method': 'printer.print.start',
                          'params': {'filename': 'fixture.gcode'}})
            opcode, data = ws.receive(2)
            assert opcode == TEXT and json.loads(data)['error']['code'] == -32601
            assert not backend.COUNTS, 'Unexpected upstream HTTP polling'
        finally:
            ws.close()
    finally:
        edge.shutdown()
        edge.server_close()
        server.shutdown()
        server.server_close()


def check_fragmentation():
    client, server = socket.socketpair()
    with client, server:
        incoming = WebSocket(client, client=True)
        outgoing = WebSocket(server, client=False)
        server.sendall(b'\x01\x02he')
        assert incoming.receive(0) is None
        outgoing.send(PING, b'h')
        assert incoming.receive(.5) == (PING, b'h')
        assert outgoing.receive(.5) == (PONG, b'h')
        server.sendall(b'\x80\x03llo')
        assert incoming.receive(.5) == (TEXT, b'hello')


def check_catalog_wake(directory):
    if not hasattr(Moon, 'apply_file_change'):
        return
    integration = SCRATCH / 'integ' / 'stack' / 'L4-files' / 'app'
    wake = load(integration / 'ui_events.py').WakePipe()
    calls = []

    def request(path, **_):
        calls.append(path)
        if path == '/server/files/list':
            return {'result': [{'path': 'reconciled.gcode', 'modified': 1, 'size': 88}]}
        if path == '/server/history/list':
            return {'result': {'jobs': [{'job_id': 'fixture'}]}}
        raise AssertionError(path)

    Moon._subscribe = lambda self: None
    Moon._read_net = lambda self: None
    moon.GCODES = str(Path(directory) / 'gcodes')
    moon._req = request
    client = Moon(notify=wake.notify)
    client.set_view('files')
    entry = {'root': 'gcodes', 'path': 'new.gcode', 'modified': 1, 'size': 77}
    client._schedule_file_change({'action': 'create_file', 'item': entry})
    assert wake.wait(None, None, 2000) == [wake.fd]
    wake.drain()
    assert client.files[0]['path'] == 'new.gcode' and not calls
    client._schedule_refresh('history')
    assert wake.wait(None, None, 2000) == [wake.fd]
    wake.drain()
    assert client.history[0]['job_id'] == 'fixture' and calls == ['/server/history/list']
    client._schedule_file_change({'action': 'move_dir', 'item': entry})
    assert wake.wait(None, None, 2000) == [wake.fd]
    wake.drain()
    assert client.files[0]['path'] == 'reconciled.gcode' and '/server/files/list' in calls
    print('L4 catalog deltas, history, reconciliation and actual WakePipe OK')


def main():
    check_fragmentation()
    selected = _subscription('home', {})
    assert 'toolhead' not in selected and 'target' not in selected['extruder']
    st = {'print_stats': {'state': 'printing'}}
    assert _merge_status(st, {'print_stats': {'state': 'printing'}}, selected) is st
    assert 'virtual_sdcard' in _subscription('settings', st)
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / 'fake.json'
        os.environ['KOBRA_FAKE_CONFIG'] = str(config)
        os.environ['KOBRA_FAKE_LIVE_PRINT'] = '1'
        roots = [
            (SCRATCH / 'fakemoon.py', 'H'),
            (SCRATCH / 'perf/bench/fakemoon.py', 'FakeMoonraker'),
            (SCRATCH / 'design/host/fakemoon_host.py', 'H'),
        ]
        for path, name in roots:
            fake = load(path)
            server, base = start(getattr(fake, name), tmp)
            try:
                rpc_check(base)
                moon.BASE = base
                assert moon._req('/server/files/list')['result'][0]['path'] == 'Calibration bracket.gcode'
                if path == roots[0][0]:
                    check_updates(base, config)
                print(path.relative_to(SCRATCH), 'OK')
            finally:
                server.shutdown()
                server.server_close()
        os.environ.pop('KOBRA_FAKE_LIVE_PRINT')
        check_read_only_relay(roots[0][0], tmp)
        print('Read-only relay and subscription without upstream HTTP polling OK')
        check_catalog_wake(tmp)


if __name__ == '__main__':
    main()
