"""Isolated entrypoint smoke checks using the exact extracted panel archive."""
import base64
import json
import os
from pathlib import Path
import runpy
import socket
import sys
import threading
from unittest.mock import patch
from urllib.request import urlopen
from urllib.error import HTTPError


root, host_lvgl, case = map(Path, sys.argv[1:])
tools = root / 'tools'
sys.path.insert(0, str(tools))
os.environ['KOBRA_FBCON_STATE'] = str(root / 'host-only-fbcon')

if case.name == 'session':
    sys.argv[:] = [str(tools / 'joint-session.py'), 'fx60-rga 0']
    classify = runpy.run_path(sys.argv[0]).get('classify_fade')
    if classify is not None:
        endpoint = [{'slot': 17}]
        painted = [{'slot': 1}, *endpoint]
        assert classify(endpoint, True) == 'pre-submit-cut'
        assert classify(painted, True) == 'mid-fade-cut'
        assert classify(painted, False) == 'completed'
        print('Isolated fade classifier distinguishes a pre-submission cut from the measured mid-fade cut')
    read_text = Path.read_text

    def foreign_lock(path, *args, **kwargs):
        if str(path) == '/tmp/panel.lock/owner':
            return 'another-track 0'
        return read_text(path, *args, **kwargs)

    with patch.object(Path, 'read_text', foreign_lock):
        try:
            runpy.run_path(sys.argv[0], run_name='__main__')
        except RuntimeError as error:
            assert str(error) == 'Panel lease missing'
        else:
            raise AssertionError('Session did not reject the fake foreign lock')
    print('Isolated joint-session.py reached and proved its lease guard')
elif case.name == 'proxy':
    import panel_l8_fixture as fixture
    import moonwire
    from http.server import ThreadingHTTPServer

    assert Path(moonwire.__file__).parent == tools
    fixture.CONFIG = root / 'host-only-fake.json'
    fixture.CONFIG.write_text(json.dumps(dict(status=fixture.exercise.STATUS, metrics=True)))
    with ThreadingHTTPServer(('127.0.0.1', 0), fixture.Handler) as proxy:
        t = threading.Thread(target=proxy.serve_forever, daemon=True)
        t.start()
        port = proxy.server_address[1]
        try:
            with urlopen(f'http://127.0.0.1:{port}/bench-ready', timeout=2) as response:
                assert response.status == 200 and json.load(response)['fake']
            with urlopen(f'http://127.0.0.1:{port}/printer/objects/query?print_stats=state', timeout=2) as response:
                assert json.load(response)['result']['status']['print_stats']['state'] == 'standby'
            try:
                urlopen(f'http://127.0.0.1:{port}/server/files/gcodes/plate-00.png', timeout=2)
            except HTTPError as error:
                assert error.code == 404
            else:
                raise AssertionError('Expected the staged Files fixture to contain placeholders')
            with socket.create_connection(('127.0.0.1', port), timeout=2) as connection:
                key = base64.b64encode(b'0123456789abcdef').decode()
                connection.sendall((f'GET /websocket HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n'
                                    f'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                                    f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
                assert connection.makefile('rb').readline().startswith(b'HTTP/1.0 101')
        finally:
            proxy.shutdown()
            t.join(2)
    print('Isolated fake proxy served HTTP 200, standby fixture and a WebSocket upgrade. Files PNG returned 404.')
else:
    arm = root / case.name
    os.chdir(arm)
    sys.path[:0] = [str(arm), str(host_lvgl)]
    os.environ['KOBRA_APP_LOG_PATH'] = str(root / f'host-{case.name}.log')
    os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
    os.environ['FX60_FIXTURE_GCODES'] = str(root / 'host-only-gcodes')
    os.environ['KOBRA_LVGL_STOCK'] = '1'
    import main
    import moonwire
    import instant_nav

    assert Path(main.__file__).parent == arm and Path(moonwire.__file__).parent == arm
    has_producer = case.name == 'candidate' or (root / 'compare-pipelines').exists()
    assert has_producer == hasattr(instant_nav, 'FrameProducer')
    trace = root / f'host-{case.name}.trace'
    sys.argv[:] = [str(tools / 'joint-app.py'), str(trace), 'slide',
                   'neon' if has_producer else 'serial']
    write_text = Path.write_text

    def host_pid_file(path, data, *args, **kwargs):
        if str(path) == '/tmp/fx60-rga/app.pid':
            return write_text(root / f'host-{case.name}.pid', data)
        return write_text(path, data, *args, **kwargs)

    class NoHardwareApp:
        def run(self):
            assert (root / f'host-{case.name}.pid').is_file()

    with patch.object(main, 'App', NoHardwareApp), patch.object(Path, 'write_text', host_pid_file):
        runpy.run_path(sys.argv[0], run_name='__main__')
    from kms_restore import restore_console

    restore_console()
    print(f'Isolated {case.name} app and console-restorer entrypoints loaded')
