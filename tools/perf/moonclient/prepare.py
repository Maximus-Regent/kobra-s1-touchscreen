"""Materialize the Moonraker client in a private copy of the selected integration base."""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected exactly one anchor: {old!r}')
    return text.replace(old, new)


base, out = map(Path, sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)
moon = (base / 'moon.py').read_text(encoding='utf-8')
layered = '    def apply_file_change(self, notice):\n' in moon
moon = replace(moon, 'import re\n', 'import re\nimport socket\n')
moon = replace(moon, 'import zipfile\n', 'import zipfile\n\nfrom moonwire import PING, PONG, TEXT, WebSocket\n')
start = moon.index('OBJECTS = {')
end = moon.index('URGENT =', start)
moon = moon[:start] + (HERE / 'subscription_defs.inc').read_text(encoding='utf-8') + moon[end:]
moon = replace(moon, 'consecutive failed polls', 'consecutive failed attempts')
moon = replace(moon, 'monotonic time the poll first failed', 'monotonic time the connection first failed')
if not layered:
    moon = replace(moon, '    def __init__(self):\n', '    def __init__(self, notify=None):\n')
moon = replace(moon, '        self._fails = 0\n        self._meta = {}', '''        self._fails = 0
        self._view = 'home'
        self._wake, self._signal = socket.socketpair()
        self._signal.setblocking(False)
        self._refresh = threading.Condition()
        self._refresh_work = set()
        self._last_local = float('-inf')
        self._meta = {}''')
if layered:
    moon = replace(moon, '        self._refresh_work = set()\n',
                   '        self._refresh_work = set()\n        self._file_events = []\n')
else:
    moon = replace(moon, "        self._view = 'home'\n", "        self._notify = notify\n        self._view = 'home'\n")
moon = replace(moon, '(self._poll_loop, None)', '(self._subscribe, None), (self._refresh_loop, None)')
start = moon.index('    # ---------- polling ----------')
end = moon.index('    def _publish_state' if layered else '    def _poll_light', start)
methods = (HERE / 'subscription_methods.inc').read_text(encoding='utf-8')
if layered:
    first = methods.index('    def _changed(self):')
    last = methods.index('    def _set_light(self, on):', first)
    methods = (methods[:first] + methods[last:]).replace('self._changed()', 'self.notify()')
    first = methods.index('    def _refresh_loop(self):')
    last = methods.index('    def _failed_subscription(self, error):', first)
    methods = methods[:first] + (HERE / 'catalog_l4.inc').read_text(encoding='utf-8') + methods[last:]
    methods = replace(methods, """                elif method == 'notify_history_changed' or (method == 'notify_filelist_changed' and
                        any((notice.get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item'))):
                    self._schedule_refresh('files')
""", """                elif method == 'notify_history_changed':
                    self._schedule_refresh('history')
                elif method == 'notify_filelist_changed' and any(
                        (notice.get(key) or {}).get('root') == 'gcodes' for key in ('item', 'source_item')):
                    self._schedule_file_change(notice)
""")
    methods = replace(methods, '        if state != self.state:\n            self.state = state\n            self.notify()',
                      '        self._publish_state(state)')
    methods = replace(methods, '                self.last_online = self.state = state\n                self.notify()',
                      '                self.last_online = state\n                self._publish_state(state)')
moon = moon[:start] + methods + '\n' + moon[end:]
moon = replace(moon, '    def _poll_light(self):', '    def _read_light(self):')
moon = replace(moon, '    def _poll_net(self):', '    def _read_net(self):')
if not layered:
    moon = replace(moon, '        self.net = net', '        if net != self.net:\n            self.net = net\n            self._changed()')
    moon = replace(moon, "                    self.light = dev['status'] == 'on'", "                    self._set_light(dev['status'] == 'on')")
else:
    moon = replace(moon, """        changed = self.state != state
        self.state = state
        if changed:
            self.notify()""", """        if self.state != state:
            self.state = state
            self.notify()""")
moon = replace(moon, "            self.send('refresh', on_open=True)", "            self._schedule_refresh('files')")
if not layered:
    local_start = moon.index('        try:   # sliced projects')
    history_start = moon.index("        try:\n            h = _req('/server/history/list'", local_start)
    history_end = moon.index('    # ---------- metadata ----------', history_start)
    moon = (moon[:local_start] + '        self._refresh_local_files(out)\n' + moon[history_start:history_end] +
        '''    def _refresh_local_files(self, out=None):
        # Anycubic's .gcode.3mf files also arrive directly on disk.
        self._last_local = time.monotonic()
        if out is None:
            out = {f['path']: f for f in self.files if not f['path'].lower().endswith('.gcode.3mf')}
''' + moon[local_start:history_start] + '\n' + moon[history_end:])
moon = replace(moon, "            if [j.get('job_id') for j in h] != [j.get('job_id') for j in self.history]:", "            if h != self.history:")
if not layered:
    moon = moon.replace('            self.files_ver += 1\n', '            self.files_ver += 1\n            self._changed()\n', 1)
    moon = replace(moon, '                self.files_ver += 1\n', '                self.files_ver += 1\n                self._changed()\n')
    moon = replace(moon, '                self.meta_ver += 1\n', '                self.meta_ver += 1\n                self._changed()\n')
moon = replace(moon, "                    if not kw.get('on_open') or time.monotonic() - self._last_files >= 10:\n                        self.refresh_files()",
               "                    self._schedule_refresh('files')")
moon = replace(moon, "                    self.refresh_files()\n                log.info", "                    self._schedule_refresh('files')\n                log.info")
if not layered:
    moon = replace(moon, "                    self.busy.pop(kw['tag'], None)", "                    self.busy.pop(kw['tag'], None)\n                self._changed()")
(out / 'moon.py').write_text(moon, encoding='utf-8')
shutil.copyfile(HERE / 'moonwire.py', out / 'moonwire.py')

main = (base / 'main.py').read_text(encoding='utf-8')
main = replace(main, '    def show_view(self, view):\n        name = view[1]\n',
               "    def show_view(self, view):\n        name = view[1]\n"
               "        self.moon.set_view('move' if name == 'controls' and self.ctl_tab == 'move' else name)\n")
main = replace(main, "        _, tt = self.heater('extruder')",
               "        if 'target' not in (self.st().get('extruder') or {}):\n            return\n"
               "        _, tt = self.heater('extruder')")
main = replace(main, '    def bump(self, obj, cmd, d, cap):\n        _, tt = self.heater(obj)',
               '    def bump(self, obj, cmd, d, cap):\n'
               "        if obj not in self.targets and 'target' not in (self.st().get(obj) or {}):\n"
               '            return\n        _, tt = self.heater(obj)')
(out / 'main.py').write_text(main, encoding='utf-8')
