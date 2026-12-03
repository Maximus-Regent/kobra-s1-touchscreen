"""Measure a real fbdev App instance with a local Moonraker fixture."""

import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time

sys.path.insert(0, os.getcwd())
archive_check = len(sys.argv) == 3 and sys.argv[1] == '--archive-check'
if archive_check:
    sys.path.insert(0, sys.argv[2])
    os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
    os.environ['KOBRA_LVGL_TUNED'] = '0'
if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
    raise SystemExit('Use the isolated fake Moonraker on :7199')

binding = '/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/__init__.py'
pyc = importlib.util.cache_from_source(binding)
bytecode_opened = source_compiled = False


def binding_audit(event, args):
    global bytecode_opened, source_compiled
    if event == 'open' and args[0] == pyc:
        bytecode_opened = True
    elif event == 'compile' and args[1] == binding:
        source_compiled = True


sys.addaudithook(binding_audit)
if archive_check:
    import logging.handlers

    logging.handlers.RotatingFileHandler = lambda *args, **kwargs: logging.NullHandler()
import main
import moon

if moon.BASE != 'http://127.0.0.1:7199':
    raise SystemExit('Unexpected Moonraker endpoint')
if archive_check:
    assert hasattr(main, 'DisplayPipeline') and hasattr(main.lv._lvgl, 'lv_draw_sw_rotate')
    raise SystemExit()
moon.GCODES = str(Path('fixtures/gcodes').resolve())
lv = main.lv
print(json.dumps(dict(library=lv._library_path, bytecode=pyc, opened=bytecode_opened,
                      compiled=source_compiled)), flush=True)
if not bytecode_opened or source_compiled:
    raise SystemExit('The stock binding bytecode was not reused')
with open('/tmp/lvglbuild/app.pid', 'w') as pid_file:
    pid_file.write(str(os.getpid()))


def blocked(*args, **kwargs):
    raise AssertionError('This action is disabled during the panel benchmark')


class MeasuredApp(main.App):
    _panel_ready = False

    def keep_stock_paused(self):
        pass

    def backlight(self, _):
        pass

    reboot = to_stock = delete_file = blocked

    def tick(self):
        deadline = super().tick()
        if not self._panel_ready and self.view == ('browse', 'home') and self.display_pipeline:
            self.scr.invalidate()
            lv.refr_now(self.disp)
            if self.display_pipeline.present() is not None:
                Path('home.ready').write_text(str(os.getpid()))
                self._panel_ready = True
        request = Path('observe')
        if not request.is_file():
            return deadline
        token = request.read_text()
        request.unlink()
        cpu, wall = [], []
        if token.startswith('redraw:'):
            assert self.display_pipeline is not None and self.display_pipeline.scanout is not None, 'KMS inactive'
            for index in range(42):
                self.display_pipeline.present()
                start, process = time.monotonic_ns(), time.process_time_ns()
                self.scr.invalidate()
                lv.refr_now(self.disp)
                if index >= 6:
                    cpu.append((time.process_time_ns() - process) / 1e6)
                    wall.append((time.monotonic_ns() - start) / 1e6)
        with open('/proc/self/status') as source:
            memory = {line.split(':')[0]: int(line.split()[1]) for line in source
                      if line.startswith(('VmRSS:', 'VmHWM:'))}
        with open('/proc/meminfo') as source:
            available = next(int(line.split()[1]) for line in source if line.startswith('MemAvailable:'))
        result = dict(token=token, view=self.view[1], page=self.files_page, overlay=bool(self.overlay),
                      state=self.pstate(), controls=self.ctl_tab, rss=memory['VmRSS'], hwm=memory['VmHWM'],
                      available=available, cpu_ms=cpu, wall_ms=wall,
                      display=self.display_pipeline.mode if self.display_pipeline else None)
        Path('observation.next').write_text(json.dumps(result))
        Path('observation.next').replace('observation')
        return deadline


signal.signal(signal.SIGTERM, main.stop_requested)
MeasuredApp().run()
