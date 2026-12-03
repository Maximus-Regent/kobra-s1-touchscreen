"""Exercise the follow-up dispatch with a fake supervisor and real host LVGL input."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from shlex import quote
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


def replay():
    assert sys.flags.isolated
    sys.path.insert(0, '/home/z/design-host/pylv')
    import exercise_widget as runner
    import lvgl as lv

    ffi, c = lv.ffi, lv._lvgl
    framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)
    pointer = [0, 0, False]

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, area, pixels):
        c.lv_display_flush_ready(display)

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(indev, data):
        data.point.x, data.point.y, pressed = pointer
        data.state = int(pressed)

    def display_create():
        display = lv.display_create(800, 480)
        c.lv_display_set_color_format(display._pointer, 0x11)
        display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
        display.set_flush_cb(flush)
        return display

    def pointer_create(*args):
        indev = lv.indev_create()
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_read_cb(read)
        return indev

    class FakeMoon:
        def __init__(self):
            self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
                          'mmu': {'num_gates': 4, 'gate_status': [1, 1, 1, 0], 'gate': 0, 'filament': 'Loaded',
                                  'gate_color': ['FFFFFF', '9EA6B4', '212721', '0086D6'],
                                  'gate_material': ['PETG', 'PLA', 'PLA', 'PLA']}}
            self.light = True
            self.files, self.history, self.net, self.busy = [], [], {}, {}
            self.files_ver = self.meta_ver = 0
            self.notice = self.offline_since = None
            self.last_online = self.state

        def meta(self, path):
            return None

        def send(self, *args, **kwargs):
            raise AssertionError(f'Host replay attempted a Moonraker operation: {args!r}')

    class Framebuffer:
        memory = ffi.buffer(framebuffer)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    class Touch:
        class Device:
            def close(self):
                pass

        def __init__(self, verify):
            self.verify = verify
            self.device = self.Device()

        @property
        def down(self):
            return pointer[2]

        def __enter__(self):
            return self

        def frame(self, point, down=None):
            self.verify()
            if down:
                assert point == (712, 347) and not pointer[2], point
                pointer[:] = [*point, True]
            else:
                assert point is None and pointer[2]
                pointer[2] = False
            return time.monotonic_ns()

    @contextmanager
    def slow_server():
        eligible = time.monotonic() + (60 if os.environ.get('KOBRA_DRY_PROXY_TIMEOUT') == '1' else .65)

        class Ready(BaseHTTPRequestHandler):
            attempts = 0

            def log_message(self, *args):
                pass

            def do_GET(self):
                assert self.path == '/test-ready'
                Ready.attempts += 1
                ready = time.monotonic() >= eligible
                self.send_response(200 if ready else 503)
                self.end_headers()
                self.wfile.write(json.dumps({'ready': ready}).encode())

        with ThreadingHTTPServer(('127.0.0.1', 0), Ready) as server:
            wait_proxy = runner.wait_proxy
            runner.wait_proxy = lambda _: wait_proxy(f'http://127.0.0.1:{server.server_port}')
            yield server
            assert Ready.attempts >= 2, Ready.attempts

    sys.modules['moon'] = SimpleNamespace(Moon=FakeMoon, parse_hex=lambda color: int(color.lstrip('#')[:6], 16))
    lv.linux_fbdev_create = display_create
    lv.linux_fbdev_set_file = lv.display.set_rotation = lambda *args: None
    lv.evdev_create = pointer_create
    lv.evdev_grab_device = lv.evdev_set_calibration = lambda *args: None
    runner.Framebuffer, runner.Touch, runner.server = Framebuffer, Touch, slow_server
    # Load the app instrumentation under the same metric label as the real runner.
    os.environ['KOBRA_TEST_STEM'] = 'widget-' + sys.argv[1]
    import widget_app
    widget_app.main.App.reset_touch_axes = staticmethod(lambda: None)
    runner.main()


def dry_run():
    directory = Path(__file__).resolve().parent
    track = directory.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--proxy-timeout', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=directory / 'packs') as temp:
        root = Path(temp)
        deployed = root / 'deployed'
        deployed.mkdir()
        (deployed / 'fonts').symlink_to(track.parent / 'design/assets/src-fonts', target_is_directory=True)
        (deployed / 'app.sh').write_text('''#!/bin/sh
case "$1" in
    stop) rm -f "$KOBRA_PANEL_DRY_ROOT/deployed.pid" ;;
    start) python "$KOBRA_PANEL_DRY_ROOT/restore.py" </dev/null >/dev/null 2>&1 & ;;
    *) exit 1 ;;
esac
''')
        (root / 'restore.py').write_text('''import os, threading
from pathlib import Path
threading.Event().wait(.65)
(Path(os.environ['KOBRA_PANEL_DRY_ROOT']) / 'deployed.pid').write_text('42\\n')
''')
        (root / 'deployed.pid').write_text('42\n')
        (root / 'stock.comm').write_text('K3SysUi\n')
        (root / 'panel.next').write_text(f'design3d {int(time.time())}\nnext 1\n')
        tools = root / 'bin'
        tools.mkdir()
        python = tools / 'python'
        python.write_text(f'#!/bin/sh\nexec {quote(sys.executable)} "$@"\n')
        python.chmod(0o755)
        results = root / 'results'
        env = dict(os.environ, KOBRA_PANEL_DRY_ROOT=str(root), KOBRA_RESULTS=str(results), KOBRA_UPLOAD_STAGE='1',
                   KOBRA_TEST_TAP_ONLY='1', KOBRA_TEST_RUNNER='dry-panel-tap.py',
                   KOBRA_DRY_PROXY_TIMEOUT=str(int(args.proxy_timeout)), PATH=f'{tools}:{os.environ["PATH"]}')
        with args.archive.open('rb') as payload:
            dispatch = subprocess.run(['sh', str(directory / 'panel-session.sh'), 'widget'], env=env,
                                      stdin=payload, capture_output=True, text=True, timeout=100)
        print(dispatch.stdout, end='')
        print(dispatch.stderr, end='')
        assert not (root / 'panel.lock').exists() and (root / 'panel.next').read_text() == 'next 1\n'
        assert (root / 'deployed.pid').read_text() == '42\n'
        if args.proxy_timeout:
            assert dispatch.returncode and 'Timed out waiting for fake Moonraker HTTP 200' in dispatch.stdout
            assert not (results / 'widget-tap-metrics.log').exists()
            shutil.copytree(results, args.evidence_dir, dirs_exist_ok=True)
            return
        dispatch.check_returncode()
        stats = json.loads((results / 'widget-tap-metrics.log').read_text())
        assert stats['phase_at_tap'] == 'intro' and stats['selected_slot'] == 2 and stats['animation_stopped'], stats
        for name, phase, variants in (('design', 'init', {'light_on', 'light_off'}), ('integ', 'attach', {'light_on'})):
            sample = json.loads((results / f'widget-cold-{name}-metrics.log').read_text())['profile']
            assert set(sample[phase]['rest']) == variants, sample
        assert 'first LVGL flush confirmed' in dispatch.stdout and 'Fake Moonraker is ready' in dispatch.stdout
        shutil.copytree(results, args.evidence_dir, dirs_exist_ok=True)


if __name__ == '__main__':
    replay() if os.environ.get('KOBRA_PANEL_DRY_ROOT') else dry_run()
