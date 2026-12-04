#!/usr/bin/env python3
"""Drive the real LVGL controls against an isolated HTTP and WebSocket fixture."""

import argparse
from collections import Counter
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from queue import Queue
import resource
from statistics import median
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[2]
FILENAME = 'Calibration bracket.gcode'
READY = {
    'print_stats': {'state': 'standby'},
    'idle_timeout': {'state': 'Idle'},
    'extruder': {'temperature': 24, 'target': 0},
    'heater_bed': {'temperature': 23, 'target': 0},
    'mmu': {'action': 'Idle', 'gate': -1, 'filament': 'Unloaded'},
    'mmu_machine': {'unit_0': {'dryer_status': 'stop', 'dryer_remaining': 0}},
}


class Replay:
    def __init__(self, work, source, shots):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        spec = spec_from_file_location('host_fixture', Path(__file__).with_name('check-growth-deadline.py'))
        support = module_from_spec(spec)
        spec.loader.exec_module(support)
        appdir = work / 'app'
        appdir.mkdir()
        support.stage_app(appdir, source)

        self.config = work / 'config.json'
        self.log = work / 'posts.log'
        self.status = {key: dict(value) for key, value in READY.items()}
        self.settings = {'live_print': True, 'light': False, 'post_delay_ms': 600}
        self.configure()
        for key in tuple(os.environ):
            if key.startswith('KOBRA_') and key != 'KOBRA_HOST_LVGL':
                del os.environ[key]
        os.environ.update(KOBRA_FAKE_REAL='', KOBRA_FAKE_CONFIG=str(self.config), KOBRA_FAKE_POST_LOG=str(self.log),
                          KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                          KOBRA_ADAPTIVE_RAM='0', KOBRA_CACHE=str(work / 'cache'))
        sys.path.insert(0, str(ROOT / 'tools/fakemoon'))
        from fakemoon import H

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:%d' % self.server.server_port
        self.pointer = [0, 0, False]
        self.main, self.moon, self.lv = support.host_lvgl(appdir, touch=lambda: self.pointer)
        support.fake_kms(appdir, (source / 'boot-assets/startup.raw').read_bytes())
        self.app_log = appdir / 'app.log'
        self.shots = shots
        self.captures = {}
        def pointer(app):
            device = self.lv.evdev_create(self.lv.INDEV_TYPE.POINTER, None)
            device.set_display(app.disp)
            return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

        self.main.App.create_pointer = pointer
        self.moon.Moon._read_net = lambda *_: None
        self.moon.Moon._read_versions = lambda *_: None
        self.app = self.main.App()
        self.last_tick = time.monotonic()
        self.wait(lambda: self.app.view == ('browse', 'home') and 'Light off' in self.labels()
                  and bool(self.app.moon.files))

    def configure(self, status=None, **settings):
        for name, fields in (status or {}).items():
            self.status.setdefault(name, {}).update(fields)
        self.settings.update(settings)
        new = self.config.with_suffix('.new')
        new.write_text(json.dumps(dict(self.settings, status=self.status)))
        new.replace(self.config)

    def pump(self):
        now = time.monotonic()
        ticks = int((now - self.last_tick) * 1000)
        self.lv.tick_inc(ticks)
        self.last_tick += ticks / 1000
        self.app.handle_wake()
        self.lv.timer_handler()
        self.app.display_pipeline.service()
        self.app.display_pipeline.present(wait_all=True)

    def wait(self, condition, timeout=5):
        end = time.monotonic() + timeout
        while True:
            self.pump()
            if condition():
                return time.monotonic()
            if time.monotonic() >= end:
                raise AssertionError((self.app.view, self.labels(), self.app.moon.notice, self.posts()))
            time.sleep(.004)

    def run_for(self, seconds):
        end = time.monotonic() + seconds
        self.wait(lambda: time.monotonic() >= end, timeout=seconds + 1)

    def texts(self, root):
        if root.has_flag(self.lv.OBJ_FLAG.HIDDEN):
            return
        if isinstance(root, self.lv.label):
            yield root
        for i in range(root.get_child_count()):
            yield from self.texts(root.get_child(i))

    def labels(self, root=None):
        return tuple(label.get_text() for label in self.texts(self.app.scr if root is None else root))

    def tap(self, text, *, hold=.046, root=None):
        root = self.app.scr if root is None else root
        root.update_layout()
        label = next((label for label in self.texts(root) if label.get_text() == text), None)
        assert label is not None, (text, self.labels(root))
        area = self.lv.area()
        label.get_coords(area)
        a = area._pointer[0]
        return self.touch((a.x1 + a.x2) // 2, (a.y1 + a.y2) // 2, hold)

    def touch(self, x, y, hold=.046):
        self.pointer[:] = [x, y, True]
        self.run_for(hold)
        self.pointer[2] = False
        return time.monotonic()

    def posts(self):
        if not self.log.exists():
            return []
        return [urlsplit(line.split(' ', 2)[2]) for line in self.log.read_text().splitlines()]

    def count(self, path, **params):
        return sum(p.path == path and all(parse_qs(p.query).get(k) == [v] for k, v in params.items())
                   for p in self.posts())

    def toast(self, message):
        return self.app.toast_obj is not None and message in self.labels(self.app.toast_obj)

    def shot(self, name):
        if self.shots is not None:
            shadow = self.app.display_pipeline.scanout.shadow_ptr()
            self.captures[name] = bytes(self.lv.ffi.buffer(shadow, 800 * 480 * 4))

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        if self.captures:
            from PIL import Image

            for name, pixels in self.captures.items():
                image = Image.frombytes('RGB', (800, 480), pixels, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)
                image.save(self.shots / (name + '.png'))
                image.resize((3200, 1920), Image.Resampling.NEAREST).save(self.shots / (name + '-4x.png'))


def check(replay):
    app, r = replay.app, replay
    timings = {}

    def ack(when, label, control):
        visible = r.wait(lambda: label in r.labels(), timeout=.55)
        timings[control] = round(1000 * (visible - when), 1)
        if control in ('light', 'nozzle preset', 'start print', 'resume after hold'):
            r.shot(control.replace(' ', '-'))

    def state(name):
        r.configure({'print_stats': {'state': name}})
        r.wait(lambda: app.pstate() == name)

    power = '/machine/device_power/device'
    gcode = '/printer/gcode/script'
    r.configure(post_error='Fixture rejected the light')
    with hold_post_reply(r, power) as held:
        ack(r.tap('Light off'), 'Light…', 'light')
        r.wait(held.is_set)
        r.tap('Light…')
        r.wait(lambda: app.moon.command('light').value is False)
        r.configure(post_error=None)
    r.wait(lambda: r.toast('Light failed'))
    assert not app.toast_modal
    r.wait(lambda: 'Light off' in r.labels() and app.moon._light_preview is None and app.moon.notice is None)
    assert r.count(power) == 2 and app.moon.light is False and not app.toast_modal
    assert [parse_qs(post.query)['action'][0] for post in r.posts()] == ['on', 'off']
    r.shot('light-rollback')
    ack(r.tap('Light off'), 'Light…', 'light retry')
    r.wait(lambda: r.count(power) == 3)
    r.configure(light=True)
    r.wait(lambda: 'Light on' in r.labels())
    assert app.moon.light is True
    r.configure(post_delay_ms=6600)
    ack(r.tap('Light on'), 'Light…', 'light timeout')
    r.wait(lambda: r.toast('Light · no reply') and 'Light on' in r.labels(), timeout=7)
    assert r.count(power) == 4 and app.moon.light is True

    app.nav('controls')
    r.configure(post_delay_ms=600, post_disconnect=True)
    ack(r.tap('PLA 220'), 'Sending…', 'nozzle preset')
    r.tap('PLA 220')
    assert app.heater('extruder')[1] == 0
    r.wait(lambda: r.toast('Temperature · no reply') and 'Sending…' not in r.labels())
    assert r.count(gcode, script='M104 S220') == 1 and app.heater('extruder')[1] == 0
    r.configure(post_disconnect=False)
    ack(r.tap('PETG 80'), 'Sending…', 'bed preset')
    r.wait(lambda: r.count(gcode, script='M140 S80') == 1)
    r.configure({'heater_bed': {'target': 80, 'temperature': 80}})
    r.wait(lambda: '80°' in r.labels() and 'Sending…' not in r.labels())
    r.wait(lambda: app.requested_target('extruder', 0) == 0)
    r.configure(post_error='Fixture rejected the nozzle step')
    ack(r.tap('+'), '…', 'temperature step')
    r.wait(lambda: r.toast('Temperature failed') and '…' not in r.labels())
    assert r.count(gcode, script='M104 S200') == 1 and app.heater('extruder')[1] == 0
    r.configure(post_error=None)

    r.tap('Move')
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    ack(r.tap('Home all'), 'Homing…', 'home axes')
    r.wait(lambda: r.count(gcode, script='G28') == 1 and 'Homed: XYZ' in r.labels())
    ack(r.tap('Motors off'), 'Disabling…', 'motors off')
    r.wait(lambda: r.count(gcode, script='M84') == 1 and 'Motors off' in r.labels())
    ack(r.tap('+10'), 'Moving…', 'jog')
    r.wait(lambda: r.count(gcode, script='G90') == 1 and 'Moving…' not in r.labels())
    assert [parse_qs(post.query)['script'][0] for post in r.posts()[-3:]] == ['G91', 'G1 X10 F6000', 'G90']

    app.nav('filament')
    # The existing four-second request window still informs follow-up command arguments.
    r.wait(lambda: app.requested_target('extruder', 0) == 0)
    ack(r.tap('Load'), 'Loading slot 1…', 'load')
    assert 'Waiting for the printer…' in r.labels() and app.active_gate() is None
    r.wait(lambda: r.count(gcode, script='MMU_LOAD GATE=0') == 1)
    app.filament_op(0)
    r.configure({'mmu': {'gate': 0, 'filament': 'Loaded'}})
    r.wait(lambda: not app.moon.busy.get('filament') and app.active_gate() == 0)
    assert r.count(gcode, script='MMU_LOAD GATE=0') == 1 and r.count(gcode, script='M104 S0') == 1
    r.wait(lambda: 'Unload' in r.labels())
    ack(r.tap('Unload'), 'Unloading…', 'unload')
    r.wait(lambda: r.count(gcode, script='MMU_UNLOAD') == 1)
    r.configure({'mmu': {'gate': -1, 'filament': 'Unloaded'}})
    r.wait(lambda: not app.moon.busy.get('filament') and app.active_gate() is None)
    assert r.count(gcode, script='M104 S0') == 2

    ack(r.tap('Dry 4 h'), 'Starting…', 'dryer start')
    r.tap('Starting…')
    assert not app.dryer()['on'] and app.dry_started is None
    r.wait(lambda: r.count(gcode, script='MMU_DRYER_START UNIT=0 DURATION=240 TEMP=45') == 1)
    r.configure({'mmu_machine': {'unit_0': {'dryer_status': 'start', 'dryer_target_temp': 45}}})
    r.wait(lambda: 'Stop drying' in r.labels() and app.dry_started is not None)
    ack(r.tap('Stop drying'), 'Stopping…', 'dryer stop')
    assert app.dryer()['on']
    r.wait(lambda: r.count(gcode, script='MMU_DRYER_STOP UNIT=0') == 1)
    r.configure({'mmu_machine': {'unit_0': {'dryer_status': 'stop'}}})
    r.wait(lambda: 'Dry 4 h' in r.labels() and app.dry_started is None)

    app.open_start(FILENAME)
    r.wait(lambda: 'Start print' in r.labels() and app.meta(FILENAME) is not None)
    delete = '/server/files/gcodes/Calibration%20bracket.gcode'
    r.tap('Delete')
    r.run_for(.15)
    assert r.count(delete) == 0
    ack(r.tap('Delete', hold=1.08), 'Deleting…', 'delete after hold')
    r.wait(lambda: r.count(delete) == 1 and 'Deleting…' not in r.labels())
    assert app.view == ('browse', 'files')
    app.open_start(FILENAME)
    start = '/printer/print/start'
    r.configure(post_error='Fixture rejected the print')
    ack(r.tap('Start print'), 'Starting…', 'start print')
    r.tap('Starting…')
    r.wait(lambda: r.toast('Starting the print failed') and 'Print' in r.labels())
    assert r.count(start) == 1 and app.pstate() == 'standby' and app.view == ('browse', 'home')
    r.configure(post_error=None)
    r.tap('Print')
    r.wait(lambda: 'Start print' in r.labels())
    ack(r.tap('Start print'), 'Starting…', 'start retry')
    r.wait(lambda: r.count(start) == 2 and app.moon.command('start') is None)
    assert 'Starting…' in r.labels() and app.pstate() == 'standby'
    state('printing')
    r.wait(lambda: 'Pause' in r.labels())

    r.configure({'gcode_move': {'speed_factor': 1.25}})
    r.wait(lambda: app.moon.state.get('gcode_move', {}).get('speed_factor') == 1.25)
    r.tap('Tune')
    r.wait(lambda: app.overlay is not None)
    ack(r.tap('75%', root=app.overlay), '75%…', 'print speed')
    r.wait(lambda: r.count(gcode, script='M220 S75') == 1 and '75% sent' in r.labels())
    r.configure({'gcode_move': {'speed_factor': .75}})
    r.wait(lambda: '75%' in r.labels())

    pause = '/printer/print/pause'
    ack(r.tap('Pause'), 'Pausing…', 'pause')
    r.tap('Pausing…')
    r.wait(lambda: r.count(pause) == 1 and app.moon.command('pause') is None)
    assert app.pstate() == 'printing' and 'Pausing…' in r.labels()
    # An unrelated HTTP error cannot release the print control's pending state.
    r.configure(post_error='Fixture rejected the light')
    r.tap('Light on')
    r.wait(lambda: r.toast('Light failed'))
    assert 'Pausing…' in r.labels() and r.count(pause) == 1
    r.configure(post_error=None)
    state('paused')
    r.wait(lambda: 'Resume' in r.labels())
    assert app.paused_by_user

    resume = '/printer/print/resume'
    r.configure({'mmu': {'reason_for_pause': 'Filament runout on slot 2', 'gate': 1, 'filament': 'Loaded'}})
    r.wait(lambda: 'Resume anyway' in r.labels() and 'Hold 1 s' in r.labels())
    r.tap('Resume anyway')
    r.run_for(.15)
    assert r.count(resume) == 0
    r.configure({'mmu': {'action': 'Loading'}})
    r.wait(lambda: 'filament moving' in r.labels())
    app.act('resume', what='Resume', runout_hold=app.moon.runout_token)
    assert r.count(resume) == 0 and app.moon.command('resume') is None
    denied = app.moon.send('resume', what='Resume', runout_hold=app.moon.runout_token)
    r.wait(lambda: denied.finished and r.toast('Check filament before resuming'))
    assert denied.failed and r.count(resume) == 0
    r.configure({'mmu': {'action': 'Idle'}})
    r.wait(lambda: 'Resume anyway' in r.labels())
    ack(r.tap('Resume anyway', hold=1.08), 'Resuming…', 'resume after hold')
    r.wait(lambda: r.count(resume) == 1 and app.moon.command('resume') is None)
    assert app.pstate() == 'paused' and 'Resuming…' in r.labels()
    state('printing')
    r.wait(lambda: 'Pause' in r.labels())

    cancel = '/printer/print/cancel'
    r.tap('Stop')
    r.run_for(.15)
    assert r.count(cancel) == 0
    ack(r.tap('Stop', hold=1.08), 'Stopping…', 'stop after hold')
    assert 'stopping' in r.labels()
    r.wait(lambda: r.count(cancel) == 1 and app.moon.command('cancel') is None)
    assert app.pstate() == 'printing' and 'stopping' in r.labels()
    state('cancelled')
    r.wait(lambda: app.view == ('done', 'done'))

    r.configure(ws_down=True)
    r.wait(lambda: app.moon.offline_since is not None)
    assert 'Retrying…' in r.labels() or app.moon.state.get('stale')
    r.wait(lambda: app.view == ('offline', 'offline'))
    assert 'Reconnecting…' in r.labels()
    r.shot('reconnecting')
    r.configure(ws_down=False)
    app.moon.retry_connection()
    r.wait(lambda: app.moon.state.get('online') and not app.moon.offline_since)
    r.configure(ws_stall=True)
    r.wait(lambda: app.moon.offline_since is not None, timeout=7)
    r.configure(ws_stall=False)
    r.wait(lambda: app.moon.state.get('online') and not app.moon.offline_since)
    assert r.count(cancel) == 1 and r.count(resume) == 1

    r.configure({'webhooks': {'state': 'shutdown', 'state_message': 'Fixture shutdown'}})
    r.wait(lambda: app.view == ('error', 'error'))
    ack(r.tap('Restart firmware'), 'Restarting…', 'firmware restart')
    r.wait(lambda: r.count('/printer/firmware_restart') == 1 and 'Restart firmware' in r.labels())
    print('Release to pending label (host ms):', timings)
    print('Paths:', Counter(p.path for p in r.posts()))


def check_rapid(r):
    app = r.app
    power = '/machine/device_power/device'
    gcode = '/printer/gcode/script'
    r.configure(post_delay_ms=120, light=True)
    r.tap('Light off')
    r.run_for(.20)
    r.touch(716, 32)
    r.wait(lambda: r.count(power, action='off') == 1)
    r.configure(light=False)
    r.wait(lambda: 'Light off' in r.labels())
    assert r.count(power, action='on') == 1

    # Hold an already-read "on" reply until a second POST has turned the lamp off.
    request = r.moon._req
    first_read = threading.Event()
    second_read = threading.Event()
    release_first = threading.Event()
    release_second = threading.Event()

    def hold_read(path, *args, **kw):
        result = request(path, *args, **kw)
        if path == '/machine/device_power/devices':
            if not first_read.is_set():
                first_read.set()
                release_first.wait(5)
            else:
                second_read.set()
                release_second.wait(5)
        return result

    r.moon._req = hold_read
    try:
        r.configure(light=True)
        r.tap('Light off')
        r.wait(first_read.is_set)
        r.tap('Light…')
        r.wait(lambda: r.count(power, action='off') == 2)
        r.configure(light=False)
        r.wait(lambda: 'Light off' in r.labels() and app.moon.command('light') is None)
        observed = app.moon.light
        release_first.set()
        r.wait(second_read.is_set)
        assert app.moon.light is observed and 'Light off' in r.labels()
    finally:
        r.moon._req = request
        release_first.set()
        release_second.set()

    # Make the refresh worker unavailable without disturbing HTTP command dispatch.
    read_light = app.moon._read_light
    unblock = threading.Event()
    reading = threading.Event()

    def delayed_read(command):
        reading.set()
        assert unblock.wait(4)
        return read_light(command)

    app.moon._read_light = delayed_read
    try:
        r.tap('Light off')
        r.wait(lambda: reading.is_set() and 'Light…' in r.labels())
        r.configure(light=True)
        r.wait(lambda: 'Light on' in r.labels())
        assert not unblock.is_set()
        r.tap('Light on')
        r.wait(lambda: r.count(power, action='off') == 3)
        r.configure(light=False)
    finally:
        app.moon._read_light = read_light
        unblock.set()
    r.wait(lambda: 'Light off' in r.labels() and app.moon._light_preview is None)
    r.configure(light=True)
    app.moon._schedule_refresh('light')
    r.wait(lambda: 'Light on' in r.labels())

    app.nav('controls')
    r.run_for(.3)
    for index in range(6):
        r.touch(746, 172)
        r.run_for(.20 if index < 3 else .60)
        if index == 2:
            assert [parse_qs(p.query)['script'][0] for p in r.posts() if p.path == gcode] == [
                'M104 S200', 'M104 S205', 'M104 S210']
    assert [parse_qs(p.query)['script'][0] for p in r.posts() if p.path == gcode] == [
        'M104 S%d' % target for target in range(200, 226, 5)]
    assert app.heater('extruder')[1] == 0

    def serial_targets(taps, expected):
        previous = len(r.posts())
        for x, y in taps:
            r.touch(x, y)
            r.run_for(.20)
        r.wait(lambda: len(r.posts()) >= previous + 3, timeout=6)
        r.wait(lambda: app.moon.command(('temperature', 'extruder')) is None)
        actual = [parse_qs(p.query)['script'][0] for p in r.posts()[previous:]]
        assert actual == ['M104 S%d' % target for target in expected], actual

    r.wait(lambda: app.requested_target('extruder', 0) == 0)
    r.configure({'extruder': {'target': 220}}, post_delay_ms=1500)
    r.wait(lambda: app.heater('extruder')[1] == 220)
    serial_targets(((746, 172), (380, 172), (746, 172)), (225, 220, 225))
    r.configure({'extruder': {'target': 0}})
    r.wait(lambda: app.heater('extruder')[1] == 0)
    serial_targets(((556, 245), (710, 245), (556, 245)), (220, 250, 220))
    r.configure(post_delay_ms=120)

    app.nav('filament')
    r.wait(lambda: app.requested_target('extruder', 0) == 0)
    r.tap('Load')
    r.wait(lambda: app.toast_modal)
    copy = ' '.join(' '.join(r.labels(app.toast_obj)).split())
    assert 'Filament didn’t reach the toolhead' in copy
    assert 'Check that the spool turns freely and the filament feeds into the ACE.' in copy
    app.toast_tick(time.monotonic() + 7, None)
    assert app.toast_modal
    r.tap('OK', root=app.toast_obj)
    r.wait(lambda: not app.toast_modal)

    r.configure({'print_stats': {'state': 'printing', 'filename': FILENAME}},
                post_delay_ms=0, post_error='Fixture rejected Pause')
    r.wait(lambda: 'Pause' in r.labels())
    r.tap('Pause')
    r.wait(lambda: r.toast('Pause failed') and not app.toast_modal)
    r.configure(post_error=None)
    r.tap('Pause')
    r.wait(lambda: r.count('/printer/print/pause') == 2)
    print('PASS rapid: lamp on/off, capped and stale readback, nozzle steps and A/B/A, Load card, fast Pause retry')
    r.wait(lambda: app.moon.command('pause') is None)
    app.moon.notice = ('X axis homed', False, time.monotonic())
    app.request_update()
    r.wait(lambda: r.toast('X axis homed'))
    r.run_for(.2)
    r.touch(644, 0)
    r.run_for(.1)
    assert r.toast('X axis homed')
    r.touch(643, 0)
    r.wait(lambda: app.toast_obj is None)
    print('PASS banner: top edge dismisses inside the target and leaves the Light gap clear')
    check_rapid_busy(r)


@contextmanager
def hold_post_reply(r, path):
    request = r.moon._req
    held = threading.Event()
    release = threading.Event()

    def delayed_reply(url, method='GET', *args, **kw):
        try:
            return request(url, method, *args, **kw)
        finally:
            if url == path and method == 'POST' and not held.is_set():
                held.set()
                release.wait(10)

    r.moon._req = delayed_reply
    try:
        yield held
    finally:
        r.moon._req = request
        release.set()


def check_rapid_busy(r):
    app = r.app
    power = '/machine/device_power/device'
    gcode = '/printer/gcode/script'
    moon = app.moon
    r.configure({'print_stats': {'state': 'standby'}, 'extruder': {'target': 0}}, post_delay_ms=0)
    r.wait(lambda: app.pstate() == 'standby')
    r.wait(lambda: app.view == ('done', 'done'))
    r.tap('Home')
    r.wait(lambda: app.view == ('browse', 'home'))
    app.nav('controls')
    r.wait(lambda: 'PLA 220' in r.labels() and 'Light on' in r.labels())

    # Keep the first POST in flight until all subsequent taps have reached the UI.
    start = len(r.posts())
    with hold_post_reply(r, power) as held:
        r.tap('Light on')
        r.wait(lambda: held.is_set() and 'Light…' in r.labels())
        r.tap('Light…')
        r.wait(lambda: moon.command('light').value is True)
        r.tap('PLA 220')
        r.wait(lambda: moon.command(('temperature', 'extruder')) is not None)
        assert len(r.posts()) == start + 1
    r.wait(lambda: len(r.posts()) == start + 3 and 'Light on' in r.labels())
    assert [p.geturl() for p in r.posts()[start:]] == [
        power + '?device=chamber_light&action=off',
        power + '?device=chamber_light&action=on',
        gcode + '?script=M104%20S220',
    ]

    start = len(r.posts())
    with hold_post_reply(r, power) as held:
        r.tap('Light on')
        r.wait(lambda: held.is_set() and 'Light…' in r.labels())
        r.configure(light=False)
        r.tap('Light…')
        r.wait(lambda: moon.command('light').value is True)
        r.tap('Light…')
        r.wait(lambda: moon.command('light').value is False)
    r.wait(lambda: moon.command('light') is None and moon._light_preview is None and 'Light off' in r.labels())
    assert [p.geturl() for p in r.posts()[start:]] == [power + '?device=chamber_light&action=off']
    print('PASS rapid in-flight lamp: 2 taps → 2 ordered POSTs, 3 taps → 1 POST, final state follows last tap')

    # The first request could have taken effect despite losing its reply.
    start = len(r.posts())
    r.configure(post_disconnect=True)
    with hold_post_reply(r, power) as held:
        r.tap('Light off')
        r.wait(lambda: held.is_set() and 'Light…' in r.labels())
        r.tap('Light…')
        r.wait(lambda: moon.command('light').value is False)
        r.configure(post_disconnect=False)
    r.wait(lambda: moon.command('light') is None and moon._light_preview is None and 'Light off' in r.labels())
    assert moon.notice is None
    assert [p.geturl() for p in r.posts()[start:]] == [
        power + '?device=chamber_light&action=on', power + '?device=chamber_light&action=off',
    ]
    print('PASS rapid in-flight lamp after lost reply: follow-up POST sends latest state')

    r.tap('Move')
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    start = len(r.posts())
    with hold_post_reply(r, gcode) as held:
        r.tap('+1')
        r.wait(lambda: held.is_set() and 'Moving…' in r.labels())
        r.tap('+1')
        r.wait(lambda: r.toast('Wait for the move to finish'))
        notice = moon.notice
        r.tap('+10')
        r.wait(lambda: moon.notice is not notice and r.toast('Wait for the move to finish'))
        notice = moon.notice
        jogs = [label for label in r.texts(app.scr) if label.get_text() == '+1']
        area = r.lv.area()
        jogs[1].get_coords(area)
        a = area._pointer[0]
        r.touch((a.x1 + a.x2) // 2, (a.y1 + a.y2) // 2)
        r.wait(lambda: moon.notice is not notice and r.toast('Wait for the move to finish'))
        r.run_for(.25)  # Let the banner finish sliding into the captured frame.
        r.shot('duplicate-jog')
        assert len(r.posts()) == start + 1 and moon._jobs.empty()
    r.wait(lambda: 'Moving…' not in r.labels())
    assert [parse_qs(p.query)['script'][0] for p in r.posts()[start:]] == ['G91', 'G1 X1 F6000', 'G90']
    print('PASS rapid jog: 4 taps across steps and axes → 1 move and 3 wait banners')


def check_reconnect(r):
    moon = r.app.moon

    def fresh():
        return moon.state.get('online') and not moon.state.get('stale') and moon.offline_since is None

    r.wait(lambda: fresh() and getattr(moon, '_subscription_ready_at', None) is not None)
    now = moon._subscription_ready_at + 4
    retry = moon._retry_subscription
    wait = retry.wait
    delays = Queue()

    def wait_retry(delay):
        # Keep real socket handshakes and status delivery. The test holds each
        # retry here until the fake server is in the intended state.
        delays.put(delay)
        return wait()

    def expect_retry(expected):
        r.wait(lambda: not delays.empty())
        assert (delay := delays.get_nowait()) == expected, (delay, expected)
        assert moon.offline_since is not None and not fresh()

    def advance(seconds):
        nonlocal now
        now += seconds

    def recover(backoff, ready=fresh):
        # Count the requested retry and any delay in the client. Socket
        # transport and test-runner scheduling still use the real clock.
        began = now
        advance(backoff)
        retry.set()
        r.wait(ready)
        elapsed = now - began
        assert elapsed <= backoff + .6, f'Recovery took {elapsed:.2f}s for a {backoff:g}s retry'

    clock = SimpleNamespace(monotonic=lambda: now, time=time.time, localtime=time.localtime,
                            mktime=time.mktime, sleep=advance)
    with patch.object(r.moon, 'time', clock), patch.object(retry, 'wait', wait_retry):
        r.configure(ws_down=True)
        for delay in (.15, .5, 1, 2):
            expect_retry(delay)
            advance(delay)
            retry.set()
        expect_retry(4)
        r.configure(ws_down=False)
        recover(4)

        advance(1)
        r.configure(ws_down=True)
        expect_retry(.5)
        advance(.3)
        r.configure({'extruder': {'target': 220}}, ws_down=False)
        recover(.2, lambda: fresh() and (moon.state.get('extruder') or {}).get('target') == 220)

        for _ in range(6):
            r.configure(ws_down=True)
            expect_retry(.5)
            r.configure(ws_down=False)
            recover(.5)
    print('PASS reconnect: stable and brief-session backoffs, client delay budget and fresh status in all 6 up-windows')

    r.configure(ws_down=True)
    r.wait(lambda: not moon.state.get('online') and moon._fails >= 3)
    # Enter the same screen as a long outage without waiting 45 seconds.
    moon.offline_since = time.monotonic() - 46
    moon.notify()
    r.wait(lambda: 'Retry connection' in r.labels())
    r.shot('offline-retry-idle')
    r.configure(ws_down=False, ws_stall=True)
    released = r.tap('Retry connection')
    pending = r.wait(lambda: 'Connecting…' in r.labels(), timeout=.25)
    label = next(label for label in r.texts(r.app.scr) if label.get_text() == 'Connecting…')
    assert not label.get_parent().get_parent().has_flag(r.lv.OBJ_FLAG.CLICKABLE)
    r.wait(lambda: moon._connection_retry[0] == 'connecting')
    r.shot('offline-retry-pending')
    for _ in range(3):
        r.touch(612, 348)
        r.run_for(.045)
    # Guard the callback itself as well as the disabled LVGL target.
    moon.retry_connection()
    assert 'Retry connection' not in r.labels() and not moon._retry_subscription.is_set()
    r.wait(lambda: 'Retry connection' in r.labels() and
           any('Retry couldn’t connect.' in label for label in r.labels()))
    r.shot('offline-retry-failed')

    r.tap('Retry connection')
    r.wait(lambda: 'Connecting…' in r.labels())
    r.configure(ws_stall=False)
    r.wait(lambda: fresh() and r.app.view == ('browse', 'home'))
    assert moon.retry_status is None and not r.posts()
    r.shot('offline-retry-succeeded')
    print(f'PASS manual retry: pending in {(pending - released) * 1_000:.0f} ms, '
          '3 rapid taps and a repeated callback ignored, failure and recovery observed, 0 POSTs')


def benchmark(r):
    def metrics(name, samples):
        print(name, samples, 'median', round(median(samples), 1))

    rail = []
    for _ in range(6):
        for label, view in (('Controls', 'controls'), ('Home', 'home')):
            tap = r.tap(label)
            ready = r.wait(lambda: r.app.view == ('browse', view))
            rail.append(round(1000 * (ready - tap), 1))
    light = []
    for i in range(6):
        before, after = ('Light off', 'Light on') if i % 2 == 0 else ('Light on', 'Light off')
        tap = r.tap(before)
        r.wait(lambda: r.count('/machine/device_power/device') == i + 1)
        r.configure(light=i % 2 == 0)
        ready = r.wait(lambda: 'Light…' in r.labels() or after in r.labels())
        light.append(round(1000 * (ready - tap), 1))
        r.wait(lambda: after in r.labels())
    recovery = []
    for _ in range(12):
        r.run_for(3.1)  # Let each trial begin with a stable connection.
        r.configure(ws_down=True)
        cut = r.wait(lambda: r.app.moon.offline_since is not None)
        r.configure(ws_down=False)
        ready = r.wait(lambda: r.app.moon.offline_since is None)
        assert r.app.view == ('browse', 'home')
        recovery.append(round(1000 * (ready - cut), 1))
    cpu = []
    for _ in range(5):
        start_cpu, start_wall = time.process_time(), time.monotonic()
        r.run_for(2)
        cpu.append(round(100 * (time.process_time() - start_cpu) / (time.monotonic() - start_wall), 2))
    metrics('Rail (ms):', rail)
    metrics('Light acknowledgement (ms):', light)
    metrics('Reconnect (ms):', recovery)
    print('Home idle host process CPU (%):', cpu, 'median', median(cpu))
    print('Host peak RSS (KiB):', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=ROOT / 'app')
    parser.add_argument('--bench', action='store_true')
    parser.add_argument('--rapid', action='store_true')
    parser.add_argument('--reconnect', action='store_true')
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    if args.shots is not None:
        args.shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='command-feedback-') as tmp:
        replay = Replay(Path(tmp), args.app.resolve(), args.shots)
        try:
            run = benchmark if args.bench else check_reconnect if args.reconnect else check_rapid if args.rapid else check
            run(replay)
        finally:
            replay.close()
            log = replay.app_log.read_text()
            if 'Traceback (most recent call last)' in log:
                print(log)
    assert 'Traceback (most recent call last)' not in log
    print('PASS')


if __name__ == '__main__':
    main()
