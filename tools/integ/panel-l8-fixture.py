"""Isolated, deterministic HTTP and websocket Moonraker for the L8 panel pair."""
import json
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

from fakemoon_ws import FakeSocket, _overlay
from importlib import import_module


render = import_module('verify-moon')
exercise = import_module('exercise')
DEMO = render.DEMO_FILE
FILES = [dict(path=f'Panel plate {i:02d}.gcode', modified=2_100_000_000 - i, size=700)
         for i in range(12)]
CONFIG = None


def config():
    return json.loads(CONFIG.read_bytes())


class LocalSocket(FakeSocket):
    def __init__(self, handler):
        super().__init__(handler, None, lambda: dict(config(), live_print=True))
        self.added = config().get('fixture', False)

    def _local(self, state, now):
        if state.get('fixture') and not self.added:
            self.added = True
            self.down.send_json(dict(jsonrpc='2.0', method='notify_filelist_changed', params=[
                dict(action='create_file', item=dict(render.FILES[0], root='gcodes'))]))
        return exercise.STATUS


class Handler(render.RenderMoonraker):
    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if path == '/bench-ready':
            return self.reply(200, {'fake': True})
        state = config()
        if path == '/websocket':
            return LocalSocket(self).serve()
        if state.get('down'):
            return self.reply(503, {'error': {'message': 'Synthetic disconnect'}})
        if path == '/printer/objects/query':
            requested = {name: fields.split(',') if fields else None
                         for name, fields in parse_qsl(url.query, keep_blank_values=True)}
            result = {'status': _overlay(exercise.STATUS, state, requested)}
        elif path == '/server/files/list':
            result = (FILES if state.get('metrics') else
                      render.FILES if state.get('fixture') else render.FILES[1:])
        elif path == '/server/files/metadata':
            filename = parse_qs(url.query)['filename'][0]
            if filename.startswith('Panel plate '):
                i = int(Path(filename).stem.split()[-1])
                result = dict(estimated_time=900 + i * 60, filament_type='PLA',
                              referenced_tools=[0], filament_colors=['#FF7700'], thumbnails=[
                                  dict(width=256, height=256, relative_path=f'plate-{i:02d}.png')])
            elif filename.startswith('0000-render-fixture'):
                return super().do_GET()
            else:
                return self.reply(404, {'error': {'message': 'Unknown fixture file'}})
        elif path == '/server/history/list':
            result = {'jobs': []}
        elif path == '/machine/device_power/devices':
            result = {'devices': [{'device': 'chamber_light', 'status': 'off'}]}
        elif path == '/server/info':
            result = {'klippy_connected': True, 'klippy_state': 'ready'}
        else:
            return self.reply(404, {'error': {'message': 'Unavailable in isolated fixture'}})
        return self.reply(200, {'result': result})
