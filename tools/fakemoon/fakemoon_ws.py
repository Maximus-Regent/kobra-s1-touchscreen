"""WebSocket and optional isolated print fixture for the fake Moonraker servers."""

import base64
import binascii
import json
import os
import select
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from moonwire import TEXT, WebSocket, accept_key

_START = time.monotonic()


def _fixture():
    try:
        import live_fixture
    except ImportError:
        # Normal workspace launch, or place live_fixture.py beside this module
        # when staging a self-contained fixture on the printer.
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'perf' / 'print-live'))
        import live_fixture
    return live_fixture


def synthetic_result(path, config):
    if not (os.environ.get('KOBRA_FAKE_LIVE_PRINT') == '1' or config.get('live_print')):
        return None
    now = time.monotonic()
    result = _fixture().http_result(path, now - config.get('fixture_start', _START), now)
    if result is None:
        return 404, {'error': {'message': 'Unavailable in the isolated print fixture'}}
    url = urlsplit(path)
    if url.path == '/machine/device_power/devices' and 'light' in config:
        result['devices'][0]['status'] = 'on' if config['light'] else 'off'
    if url.path == '/printer/objects/query' and config.get('status'):
        request = {name: fields.split(',') if fields else None
                   for name, fields in parse_qsl(url.query, keep_blank_values=True)}
        result['status'] = _overlay(result['status'], config, request)
    return 200, {'result': result}


def _select(status, objects):
    return {obj: {field: value for field, value in status[obj].items()
                  if fields is None or field in fields}
            for obj, fields in objects.items() if isinstance(status.get(obj), dict)}


def _merge(status, delta):
    for obj, fields in delta.items():
        if isinstance(fields, dict):
            status.setdefault(obj, {}).update(fields)


def _overlay(status, config, objects):
    combined = dict(status)
    for obj, fields in (config.get('status') or {}).items():
        if isinstance(fields, dict):
            combined[obj] = dict(combined.get(obj, {}), **fields)
    return _select(combined, objects)


def _changes(old, new):
    delta = {}
    for obj, fields in new.items():
        before = old.get(obj, {})
        changed = {key: value for key, value in fields.items() if key not in before or before[key] != value}
        if changed:
            delta[obj] = changed
    return delta


class FakeSocket:
    def __init__(self, handler, base, config, replay=None):
        self.handler = handler
        self.base = base
        self.config = config
        self.replay = replay
        self.up = None
        self.down = WebSocket(handler.connection, client=False)

    def serve(self):
        h = self.handler
        initial = self.config()
        if initial.get('down') or initial.get('ws_down'):
            h.send_error(503, 'Offline fixture')
            return
        key = h.headers.get('Sec-WebSocket-Key', '')
        try:
            if len(base64.b64decode(key, validate=True)) != 16:
                raise ValueError()
        except (ValueError, binascii.Error):
            h.send_error(400, 'Invalid WebSocket key')
            return
        if (h.headers.get('Sec-WebSocket-Version') != '13'
                or h.headers.get('Upgrade', '').lower() != 'websocket'
                or 'upgrade' not in [v.strip() for v in h.headers.get('Connection', '').lower().split(',')]):
            h.send_error(400, 'Expected a WebSocket upgrade')
            return
        h.close_connection = True
        h.send_response_only(101)
        h.send_header('Upgrade', 'websocket')
        h.send_header('Connection', 'Upgrade')
        h.send_header('Sec-WebSocket-Accept', accept_key(key))
        h.end_headers()
        h.connection.settimeout(3)
        self.synthetic = os.environ.get('KOBRA_FAKE_LIVE_PRINT') == '1' or initial.get('live_print')
        try:
            if self.synthetic:
                self.fixture = _fixture()
            elif self.base:
                try:
                    self.up = WebSocket.connect(self.base)
                except OSError:
                    if self.replay is None:
                        raise
            self._loop()
        except (OSError, ValueError):
            pass  # An offline overlay or socket loss ends the session.
        finally:
            if self.up is not None:
                self.up.close()

    def _loop(self):
        objects = {}
        pending = None
        live = {}
        published = {}
        eventtime = 0.0
        config = self.config()
        next_config = time.monotonic()
        while True:
            now = time.monotonic()
            if now >= next_config:
                config = self.config()
                if config.get('down') or config.get('ws_down'):
                    return
                next_config = now + .25
            if config.get('ws_stall'):
                time.sleep(max(0, next_config - time.monotonic()))
                continue
            # Watch both descriptors immediately. The 250 ms timeout is for the
            # local overlay file / fixture clock only, never an upstream query.
            frame = self.down.receive(0)
            upstream = self.up.receive(0) if self.up is not None else None
            if frame is not None and frame[0] == TEXT:
                rpc = json.loads(frame[1])
                if not isinstance(rpc, dict):
                    continue
                method = rpc.get('method')
                rpc_id = rpc.get('id')
                if method == 'server.connection.identify':
                    self._reply(rpc_id, {'connection_id': id(self)})
                elif method == 'printer.objects.subscribe':
                    params = rpc.get('params')
                    request = params.get('objects') if isinstance(params, dict) else None
                    if not isinstance(request, dict) or not all(
                        fields is None or (isinstance(fields, list) and all(isinstance(k, str) for k in fields))
                        for fields in request.values()
                    ):
                        self._error(rpc_id, -32602, 'Invalid subscription objects')
                    elif self.up is not None:
                        pending = rpc_id, request
                        # Construct the entire outgoing request. Never relay arbitrary client JSON.
                        self.up.send_json({'jsonrpc': '2.0', 'method': 'printer.objects.subscribe',
                                           'params': {'objects': request}, 'id': rpc_id})
                    else:
                        objects = request
                        eventtime = time.monotonic()
                        live = self._local(config, eventtime)
                        published = _overlay(live, config, objects)
                        self._reply(rpc_id, {'eventtime': eventtime, 'status': published})
                else:
                    self._error(rpc_id, -32601, 'Method unavailable on the test proxy')
            if self.up is not None:
                if upstream is not None and upstream[0] == TEXT:
                    rpc = json.loads(upstream[1])
                    method = rpc.get('method')
                    if pending is not None and rpc.get('id') == pending[0]:
                        rpc_id, request = pending
                        pending = None
                        if 'error' in rpc:
                            self.down.send_json(rpc)
                            continue
                        objects = request
                        result = rpc['result']
                        eventtime = result.get('eventtime', eventtime)
                        live = result['status']
                        published = _overlay(live, config, objects)
                        self._reply(rpc_id, {'eventtime': eventtime, 'status': published})
                    elif method == 'notify_status_update':
                        delta, eventtime = rpc['params'][:2]
                        _merge(live, delta)
                    elif method in ('notify_filelist_changed', 'notify_history_changed', 'notify_power_changed',
                                    'notify_klippy_ready', 'notify_klippy_shutdown', 'notify_klippy_disconnected'):
                        self.down.send_json(rpc)
            elif self.synthetic and objects:
                eventtime = time.monotonic()
                live = self._local(config, eventtime)
            if objects:
                current = _overlay(live, config, objects)
                delta = _changes(published, current)
                if delta:
                    self.down.send_json({'jsonrpc': '2.0', 'method': 'notify_status_update',
                                         'params': [delta, eventtime]})
                    published = current
            if frame is None and upstream is None:
                sockets = [self.down.sock] if self.up is None else [self.down.sock, self.up.sock]
                select.select(sockets, [], [], max(0, next_config - time.monotonic()))

    def _local(self, config, now):
        if self.synthetic:
            return self.fixture.status_snapshot(now - config.get('fixture_start', _START))
        return self.replay()

    def _reply(self, request_id, result):
        self.down.send_json({'jsonrpc': '2.0', 'id': request_id, 'result': result})

    def _error(self, request_id, code, message):
        self.down.send_json({'jsonrpc': '2.0', 'id': request_id, 'error': {'code': code, 'message': message}})
