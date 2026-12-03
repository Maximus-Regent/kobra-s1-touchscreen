"""Exercise the extracted app against loopback Moonraker and audit Linux TIDs."""
import ctypes
from http.server import ThreadingHTTPServer
import json
import logging.handlers
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
APP = ROOT / 'app'
sys.path[:0] = [str(APP), str(ROOT / 'tools'), '/home/z/design-host/pylv']


def main():
    os.environ.update(KOBRA_FAKE_LIVE_PRINT='1', KOBRA_FAKE_REAL='http://127.0.0.1:1',
                      KOBRA_FAKE_POST_LOG=str(ROOT / 'posts.log'),
                      UI_NICE='10', KOBRA_LVGL_STOCK='1', KOBRA_INSTANT_NAV='0')
    for flag in ('KOBRA_DEMO', 'KOBRA_DYNAMIC_NICE'):
        os.environ.pop(flag, None)
    from fakemoon import H
    import fakemoon
    from nice_host_display import use_headless_display

    # The host binding may be single-threaded. Exercise both eager and late
    # native renderer ownership with real pthreads and real Linux nice values.
    native = ctypes.CDLL(str(ROOT / 'native-tids.so'))
    native.start_task.argtypes = [ctypes.c_int]
    native.start_task.restype = ctypes.c_int

    def native_task(nice):
        tid = native.start_task(nice)
        assert tid > 0, tid
        return tid

    foreign = native_task(7)
    sibling = subprocess.Popen(['sleep', '80'])
    os.setpriority(os.PRIO_PROCESS, sibling.pid, 6)
    received, release = threading.Event(), threading.Event()
    base = {'print_stats': {'state': 'standby', 'filename': ''}, 'idle_timeout': {'state': 'Idle'},
            'extruder': {'target': 0}, 'heater_bed': {'target': 0}, 'chamber_temp': {'target': 0},
            'heaters': {'available_heaters': ['extruder', 'heater_bed', 'chamber_temp']},
            'mmu': {'action': 'Idle', 'gate': -1}}
    fixture = {'status': base}
    fakemoon.cfg = lambda: fixture

    class Handler(H):
        def do_POST(self):
            received.set()
            assert release.wait(6), 'loopback command was not released'
            super().do_POST()

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        os.environ['KOBRA_MOONRAKER'] = f'http://127.0.0.1:{server.server_port}'
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            run_app(base, fixture, native_task, foreign, sibling.pid, received, release, use_headless_display)
        finally:
            release.set()
            server.shutdown()
            worker.join()
            sibling.terminate()
            sibling.wait(5)


def run_app(base, fixture, native_task, foreign, sibling, received, release, use_headless_display):
    actual_log = logging.handlers.RotatingFileHandler
    with patch('logging.handlers.RotatingFileHandler',
               side_effect=lambda _, **kw: actual_log(ROOT / 'audit-app.log', **kw)):
        import main as ui
    import moon
    from ui_priority import activity_mode

    (ROOT / 'gcodes').mkdir()
    moon.GCODES = str(ROOT / 'gcodes')
    moon.CACHE = str(ROOT / 'cache')
    moon.Moon._read_net = lambda self: None
    use_headless_display(ui)
    ui.App.backlight = lambda *args: None
    ui.App.keep_stock_paused = lambda *args: None
    ui.App.reset_touch_axes = staticmethod(lambda: None)
    early, late = [], []
    lv_init, create_pointer = ui.lv.init, ui.App.create_pointer

    def init():
        lv_init()
        early.append(native_task(0))

    def pointer(app):
        late.append(native_task(0))
        return create_pointer(app)

    # Boot while telemetry says the printer is active. Inherited startup nice 0
    # must be lowered on the first frame even for a task created after bind().
    fixture['status'] = dict(base, idle_timeout={'state': 'Printing'})
    ui.lv.init, ui.App.create_pointer = init, pointer
    app = ui.App()
    roles = ('(_subscribe)', '(_refresh_loop)', '(_job_loop)', '(_meta_loop)')
    moon_tids = {t.native_id for t in threading.enumerate() if t.name.endswith(roles)}
    assert len(moon_tids) == 6, moon_tids
    assert app.first_frame_rendered
    assert not app.ui_priority.boost_enabled
    assert {os.getpid(), *early, *late} <= app.ui_priority.foreground.tasks.keys()
    ui_tids = set(app.ui_priority.foreground.tasks)
    assert foreign not in ui_tids and not ui_tids.intersection(moon_tids)
    thumb = ui._thumb_cache.submit(threading.get_native_id).result(timeout=4)
    background = {*moon_tids, thumb}
    assert not ui_tids.intersection(background)

    def values(tids):
        return {tid: os.getpriority(os.PRIO_PROCESS, tid) for tid in sorted(tids)}

    def audit(label, mode, nice):
        observed = values(ui_tids)
        assert app.ui_priority.mode == mode, (label, app.ui_priority.mode)
        assert set(observed.values()) == {nice}, (label, observed)
        assert set(values(background).values()) == {19}
        assert values({foreign}) == {foreign: 7} and values({sibling}) == {sibling: 6}
        print(f'| {label} | {mode} | {", ".join(f"{tid}={level}" for tid, level in observed.items())} |')

    def wait_for(test):
        end = time.monotonic() + 7
        while time.monotonic() < end:
            app.tick()
            if test():
                return
            time.sleep(.025)
        raise AssertionError(('status timed out', app.moon.state, app.ui_priority.mode))

    def publish(label, mode, nice, **delta):
        fixture['status'] = {**base, **delta}
        # Check that the actual subscribed fields, including newly discovered
        # heaters, made it through the live WebSocket before asserting the policy.
        expected = {name: fields for name, fields in fixture['status'].items() if name != 'mmu'}
        expected['mmu'] = {'action': fixture['status']['mmu']['action']}
        wait_for(lambda: app.ui_priority.mode == mode and all(
            all(app.moon.state.get(obj, {}).get(key) == value for key, value in fields.items())
            for obj, fields in expected.items()))
        audit(label, mode, nice)

    print(f'UI main {os.getpid()}, early native {early}, late native {late}, all captured {sorted(ui_tids)}')
    print(f'Background TIDs at +19 {values(background)}; excluded native {foreign}=7 and separate PID {sibling}=6')
    print('| Case | Mode | Kernel nice by UI TID |\n| --- | --- | --- |')
    audit('Startup with active G-code', 'active', 10)
    publish('Idle standby', 'idle', 0)
    app.nav('filament')
    publish('ACE dryer only', 'idle', 0, mmu_machine={'unit_0': {'dryer_status': 'start'}})
    for state in ('complete', 'cancelled', 'error'):
        publish(state, 'idle', 0, print_stats={'state': state, 'filename': ''})
    for state in ('printing', 'paused'):
        publish(state, 'print', 10, print_stats={'state': state, 'filename': ''})
    publish('Standby executing G-code', 'active', 10, idle_timeout={'state': 'Printing'})
    publish('Hot extruder', 'active', 10, extruder={'target': 230})
    publish('Hot bed', 'active', 10, heater_bed={'target': 65})
    publish('Hot discovered chamber heater', 'active', 10, chamber_temp={'target': 42})
    publish('Discovered heater target unavailable', 'unknown', 10, chamber_temp={'target': None})
    publish('MMU loading outside UI', 'active', 10, mmu={'action': 'Loading'})
    publish('All activity cleared', 'idle', 0)

    def local_command(label, trigger):
        received.clear()
        release.clear()
        trigger()
        audit(label + ' before response', 'active', 10)
        wait_for(received.is_set)
        audit(label + ' while request blocked', 'active', 10)
        release.set()
        wait_for(lambda: not app.moon.priority_busy)
        if app.pending is not None:
            audit(label + ' after ack, before state change', 'active', 10)
        app.pending = None
        app.targets.clear()
        wait_for(lambda: app.ui_priority.mode == 'idle')
        audit(label + ' settled', 'idle', 0)

    local_command('Jog', lambda: app.move_command(script='G91'))
    local_command('Home', lambda: app.move_command(script='G28', tag='move', long=True))
    local_command('Queued preheat', lambda: app.set_target('extruder', 'M104 S%d', 220))
    local_command('Pending print start', lambda: app.act('start', filename='host-audit.gcode'))
    local_command('Local filament unload', lambda: app.filament_op(None))
    assert activity_mode({'online': True}, False) == 'unknown'
    assert activity_mode(dict(app.moon.state, stale=True), False) == 'unknown'
    app.ui_priority.close()
    assert set(values(ui_tids).values()) == {10}
    app.pointer.close()
    assert 'Traceback' not in (ROOT / 'audit-app.log').read_text()


if __name__ == '__main__':
    main()
