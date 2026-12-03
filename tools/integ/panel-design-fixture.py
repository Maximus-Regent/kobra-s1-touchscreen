"""Local-only r5 fixture for the combined app and its capture runner."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

from fakemoon_ws import FakeSocket
import r4_fixture as design


RICH_FILES = [f'Rich fixture part {index:03d}.gcode' for index in range(144)]
RICH_META = {name: design.tool('PLA', 'e53935', 3923, f'grow-{index:03d}')
             for index, name in enumerate(RICH_FILES)}


TIMING_FILES = [f"{'Arch' if index < 6 else 'Bracket'} case {index % 6 + 1}.gcode" for index in range(12)]
TIMING_META = {name: design.tool('PLA', '5479e6', 3923, f'plate-{index:02d}')
               for index, name in enumerate(TIMING_FILES)}


def status(config):
    result = design.status(config)
    result.setdefault('idle_timeout', {'state': 'Idle'})
    result.setdefault('heaters', {'available_heaters': ['extruder', 'heater_bed']})
    result['mmu'].setdefault('action', 'Idle')
    if start := config.get('lean_telemetry_start'):
        tick = max(0, int((time.monotonic() - start) * 4))
        result['extruder']['temperature'] = 218 + (tick % 16) / 4
        result['print_stats']['print_duration'] = 240 + tick / 4
        result['virtual_sdcard']['progress'] = .33 + tick / 1000
    if start := config.get('rail_live_start'):
        tick = max(0, int((time.monotonic() - start) * 1.5))
        result['extruder']['temperature'] = 23 + tick % 9
        result['heater_bed']['temperature'] = 32 + tick % 5
    mmu = result['mmu']
    mmu.setdefault('filament', 'loaded' if mmu['gate'] >= 0 else 'unloaded')
    return result


class StatusSocket(FakeSocket):
    def __init__(self, handler):
        super().__init__(handler, None, self.config_with_status)
        self.catalog = tuple(design.config().get('files', design.DEFAULT_FILES))

    @staticmethod
    def config_with_status():
        config = design.config()
        return dict(config, live_print=True, status=status(config))

    def _local(self, config, now):
        files = tuple(config.get('files', design.DEFAULT_FILES))
        if files != self.catalog:
            self.catalog = files
            self.down.send_json(dict(jsonrpc='2.0', method='notify_filelist_changed', params=[
                dict(action='modify_file', item=dict(root='gcodes', path=design.FILE))]))
        return config['status']


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        url = urlsplit(self.path)
        config = design.config()
        if url.path == '/bench-ready':
            return self.reply(200, {'fake': True})
        if url.path == '/websocket':
            return StatusSocket(self).serve()
        if url.path == '/printer/objects/query':
            if config.get('down'):
                return self.reply(503, {'error': {'message': 'Synthetic disconnect'}})
            result = {'status': status(config)}
        elif url.path == '/server/files/list':
            files = config.get('files', design.DEFAULT_FILES)
            result = [dict(path=path, modified=1_700_000_000 - index, size=700)
                      for index, path in enumerate(files)]
        elif url.path == '/server/files/metadata':
            name = parse_qs(url.query).get('filename', [''])[0]
            metadata = (TIMING_META if config.get('files_timing') else
                        RICH_META if config.get('rich_fixture') else design.FILES)
            result = metadata.get(name, {})
            if config.get('plain'):
                result = dict(result, thumbnails=[])
        elif url.path == '/server/history/list':
            result = {'jobs': []}
        elif url.path == '/machine/device_power/devices':
            result = {'devices': [{'device': 'chamber_light', 'status': 'on' if config.get('lamp', True) else 'off'}]}
        elif url.path == '/server/info':
            result = {'klippy_connected': True, 'klippy_state': 'ready'}
        elif url.path == '/printer/info':
            result = {'firmware_version': '2.6.0-fixture', 'rinkhals_version': 'r5-fixture'}
        else:
            return self.reply(404, {'error': {'message': 'Unavailable in isolated design fixture'}})
        return self.reply(200, {'result': result})

    def do_POST(self):
        with (design.ROOT / 'posts.log').open('a') as output:
            print(self.command, self.path, file=output)
        config = design.config()
        if delay := config.get('post_delay'):
            time.sleep(min(22, delay))
        if error := config.get('post_error'):
            return self.reply(400, {'error': {'message': error}})
        return self.reply(200, {'result': 'ok'})

    do_DELETE = do_POST


def server(root, port):
    design.ROOT = Path(root)
    design.CONFIG = design.ROOT / 'capture.json'
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)
