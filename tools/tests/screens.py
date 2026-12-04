#!/usr/bin/env python3
"""Render and compare the touchscreen matrix using the headless LVGL host build."""

import argparse
from collections import defaultdict, deque
from concurrent.futures import Future
from contextlib import contextmanager
import faulthandler
import fcntl
from html import escape
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
from threading import Event, Thread, current_thread, enumerate as live_threads
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import quote, urlencode

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from host_app import host_lvgl, require_hero_codec, stage_app
from screens_layout import Layout


SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
SIZE = (800, 480)
WORKER_TIMEOUT = 150
BASELINE_PREFIX = '.screens-baseline-'
EPOCH = 1_790_767_800
JOB = 'Lift handle.gcode.3mf'
LONG_JOB = 'Storage compartment with reinforced mounting brackets and extra long hinges - revised production sample.gcode.3mf'
MMU = {
    'action': 'Idle', 'num_gates': 4, 'gate': -1, 'filament': 'unloaded', 'ttg_map': [0, 1, 2, 3],
    'gate_status': [1, 1, 1, 1], 'gate_color': ['e53935', 'eeeeee', '40464e', '5078dc'],
    'gate_material': ['PLA', 'PLA', 'PETG', 'PLA'],
}


# Existing accent overhang in the retained App's CLIP labels. Match the
# screenshot, exact shaped label and per-edge loss so other clips still fail.
ACCENTED_JOB = 'مُجَسَّم.gcode'
POINTED_HEBREW_JOB = 'הַדְפָּסָה.gcode'
_VISUAL_ACCENTED_TITLE = 'ﻢﺴَّﺠَﻣُ'
_VISUAL_POINTED_TITLE = 'הסָפָּדְהַ'
KNOWN_TEXT_CLIPS = {
    'files-arabic-marks': {
        _VISUAL_ACCENTED_TITLE: ({'right': 5}, 'The Files title clips the rightmost vowel mark.'),
    },
    'home-arabic-marks': {
        _VISUAL_ACCENTED_TITLE: ({'right': 6, 'bottom': 1}, 'The recent file title clips the right vowel mark and descender.'),
    },
    'start-arabic-marks': {
        _VISUAL_ACCENTED_TITLE: ({'right': 7, 'bottom': 2}, 'The Start title clips the right vowel mark and descender.'),
    },
    'filename-arabic-marks': {
        _VISUAL_ACCENTED_TITLE: ({'right': 7, 'bottom': 2}, 'The same Start title remains under the filename sheet.'),
        _VISUAL_ACCENTED_TITLE + '.gcode': ({'bottom': 1}, 'The full filename clips one row along the bottom.'),
    },
    'files-hebrew-marks': {
        _VISUAL_POINTED_TITLE: ({'right': 5}, 'The Files title clips the rightmost vowel point.'),
    },
    'home-hebrew-marks': {
        _VISUAL_POINTED_TITLE: ({'right': 5}, 'The recent file title clips the rightmost vowel point.'),
    },
    'start-hebrew-marks': {
        _VISUAL_POINTED_TITLE: ({'right': 6}, 'The Start title clips the rightmost vowel point.'),
    },
    'filename-hebrew-marks': {
        _VISUAL_POINTED_TITLE: ({'right': 6}, 'The same Start title remains under the filename sheet.'),
    },
}


def mark_known_text_clips(case, findings):
    known = KNOWN_TEXT_CLIPS.get(case, {}).copy()
    for item in findings:
        if item['check'] == 'text clipping' and (entry := known.get(item['subject'])):
            bounds, reason = entry
            if item['clipped'] == bounds:
                item['known'] = reason
                del known[item['subject']]


def printer_state(state='standby', *, heating=False, runout=False, **extra):
    active = state in ('printing', 'paused', 'complete')
    progress = 0 if heating else 1 if state == 'complete' else .38 if active else 0
    return {
        'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Printing' if active else 'Idle'},
        'heaters': {'available_heaters': ['extruder', 'heater_bed']}, 'toolhead': {'homed_axes': 'xyz'},
        'extruder': {'temperature': 145 if heating else 220 if active else 24, 'target': 220 if active else 0},
        'heater_bed': {'temperature': 60 if active else 22, 'target': 60 if active else 0},
        'print_stats': {'state': state, 'filename': JOB if active else '', 'print_duration': 30 if heating else 2040,
                        'info': {'current_layer': 48 if progress else 0, 'total_layer': 123},
                        'message': 'Filament ran out on slot 2.' if runout else 'The sample print failed.'},
        'display_status': {'progress': progress}, 'virtual_sdcard': {'progress': progress},
        'gcode_move': {'speed_factor': 1.25},
        'mmu': {**MMU, 'gate': 1 if active else -1, 'filament': 'loaded' if active else 'unloaded',
                'gate_status': [1, 0, 1, 1] if runout else MMU['gate_status']},
        **extra,
    }


def make_thumbnails(directory):
    paths = []
    for number, color in enumerate(('#e46765', '#d8dce0', '#617389', '#7f9ced')):
        image = Image.new('RGBA', (320, 200))
        draw = ImageDraw.Draw(image)
        draw.polygon([(49, 103), (145, 42), (274, 65), (177, 132)], fill=color)
        draw.polygon([(49, 103), (177, 132), (177, 165), (49, 136)], fill='#515963')
        draw.polygon([(177, 132), (274, 65), (274, 99), (177, 165)], fill='#323941')
        draw.ellipse((123, 71, 197, 95), fill='#323941')
        path = directory / f'plate-{number}.png'
        image.save(path)
        paths.append(str(path))
    return paths


def make_dark_thumbnail(path):
    image = Image.new('RGBA', (320, 200))
    draw = ImageDraw.Draw(image)
    draw.polygon([(24, 83), (181, 21), (293, 104), (130, 184)], fill='#212121')
    for x in range(100, 238, 20):
        for y in range(64, 141, 18):
            if abs((x - 165) / 96) + abs((y - 105) / 50) < 1:
                draw.ellipse((x, y, x + 9, y + 6), fill=(0, 0, 0, 0))
    image.save(path)
    return str(path)


class Clock:
    """Synthetic elapsed time drives the Python state machine and LVGL together."""

    def __init__(self):
        self.ms = 0

    def monotonic(self):
        return 100 + self.ms / 1000

    def wall(self):
        return EPOCH + self.ms / 1000


class InlineExecutor:
    """Publish real thumbnail worker results in a reproducible pump order."""

    def __init__(self, **_kwargs):
        pass

    def submit(self, work, *args):
        future = Future()
        try:
            future.set_result(work(*args))
        except Exception as error:
            future.set_exception(error)
        return future


def quiet(*_args, **_kwargs):
    pass


class LeakedThreads(RuntimeError):
    pass


class Renderer:
    def __init__(self, output):
        self.output = output
        self.cases = {}
        self.clock = Clock()
        self.network_attempts = []
        self.catalogue_trace = []
        self.contact = (0, 0, 0)

    def block_network(self, event, _args):
        if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto', 'socket.gethostbyname'):
            self.network_attempts.append(event)
            raise RuntimeError(f'Network access in screenshot fixture ({event})')

    def install(self, source, work):
        stage_app(work, source / 'app')
        self.thumbnails = make_thumbnails(work)
        self.dark_thumbnail = make_dark_thumbnail(work / 'dark.png')
        for key in tuple(os.environ):
            if key.startswith('KOBRA_') and key not in ('KOBRA_HOST_LVGL', 'KOBRA_HOST_SWSCALE', 'KOBRA_HERO_CODEC_LIB', 'KOBRA_HOST_CJK_FONT'):
                del os.environ[key]
        os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                          KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1',
                          KOBRA_ADAPTIVE_RAM='0', KOBRA_PRINTMODE='0', TZ='UTC')
        if cjk := os.environ.get('KOBRA_HOST_CJK_FONT'):
            os.environ['KOBRA_CJK_FONT'] = cjk
        hero_source = source / 'native/hero_display/hero_display.c'
        if hero_source.is_file():
            library = work / 'host-hero-display.so'
            subprocess.run(['cc', '-O3', '-shared', '-fPIC', str(hero_source), '-o', str(library)], check=True)
            os.environ['KOBRA_HERO_DISPLAY_LIB'] = str(library)

        time.time = self.clock.wall
        time.monotonic = self.clock.monotonic
        time.monotonic_ns = lambda: 100_000_000_000 + self.clock.ms * 1_000_000
        sys.addaudithook(self.block_network)
        main, moon, lv = host_lvgl(work, touch=lambda: self.contact)
        self.main, self.moon, self.lv = main, moon, lv
        self.framebuffer = host_lvgl.keep[0]
        self.layout = Layout(lv, main)
        main.App.create_display_pipeline = quiet  # FULL buffer as in design/host/sim.py

        def pointer(app):
            device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
            device.set_display(app.disp)
            return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=()))

        main.App.create_pointer = pointer
        main.available_kib = lambda: 100_000
        main.shutil.disk_usage = lambda _: SimpleNamespace(free=64_200_000_000)

        import concurrent.futures
        import thumb_cache
        if vendor := os.environ.get('KOBRA_HOST_SWSCALE'):
            import files_thumb_pixels
            files_thumb_pixels.VENDOR_LIB = vendor
            assert files_thumb_pixels.native_scaler().scale is not None

        # Current thumb_cache imports the executor lazily; older baselines bind it at import.
        concurrent.futures.ThreadPoolExecutor = InlineExecutor
        thumb_cache.ThreadPoolExecutor = InlineExecutor
        thumb_cache.lower_worker_priority = quiet

        class FixtureMoon(moon.Moon):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.state = self.last_online = printer_state()
                self.light = False
                self.net = {'ssid': 'Workshop', 'ip': '192.0.2.20', 'signal': -49}
                self.versions = '2.7.2.7', '20261123_01_test'

            _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = request_versions = quiet

        main.Moon = FixtureMoon
        self.app = main.App()
        self.files([JOB, 'Cable guide.gcode.3mf', 'Bench tray.gcode.3mf'])

    def files(self, paths):
        moon = self.app.moon
        items = [{'path': path, 'modified': EPOCH - 60 * i, 'size': 400_000 + i} for i, path in enumerate(paths)]
        moon.files, moon.files_ready = items, True
        moon.files_loaded = True
        if hasattr(moon, 'files_failed'):
            moon.files_failed = moon.files_retrying = False
        moon.files_ver += 1
        moon._by_path = {record['path']: record for record in items}
        moon._meta = {
            record['path']: {'_revision': self.moon.file_revision(record), 'time': 3264 + i * 600, 'weight': 49 + i,
                             'layers': 123, 'swaps': 2, 'thumb': self.thumbnails[i % len(self.thumbnails)],
                             'tools': [{'t': 0, 'type': 'PLA', 'color': 0xe53935},
                                       {'t': 1, 'type': 'PLA', 'color': 0xeeeeee}]}
            for i, record in enumerate(items)
        }
        self.app.files_page = 0
        self.app.request_update()

    def state(self, state):
        moon = self.app.moon
        if state.get('online'):
            moon.last_online = state
            moon.offline_since = None
        else:
            moon.offline_since = self.clock.monotonic() - 46
        moon._publish_state(state)
        self.app.render()

    def pump(self, frames=18):
        for _ in range(frames):
            self.clock.ms += 16
            self.lv.tick_inc(16)
            self.app.handle_wake()
            self.lv.timer_handler()

    def check_threads(self, case, fixture_worker=None):
        allowed = {current_thread(), fixture_worker}
        # A retained Home view owns its decoder across navigation. Only allow
        # that specific daemon, so a decoder from a retired view is still caught.
        for view in (*self.app.screens.values(), self.app.current):
            hero = getattr(view, 'hero3d', None)
            frames = getattr(hero, 'frames', None)
            thread = getattr(frames, 'thread', None)
            if thread is not None and thread.daemon and not frames.closed:
                allowed.add(thread)
        unexpected = [thread for thread in live_threads() if thread not in allowed]
        deadline = time.perf_counter() + 5
        for thread in unexpected:
            # The low-priority hero asset preparation and retiring decoders
            # can still be finishing when a host is busy.
            thread.join(timeout=max(0, deadline - time.perf_counter()))
        names = sorted(thread.name for thread in live_threads() if thread not in allowed)
        if names:
            raise LeakedThreads(f'{case}: unexpected live threads: {", ".join(names)}')

    def shot(self, name, view, *, labels=(), overlay=False, check_glyphs=False, frames=18, fixture_worker=None):
        app, lv = self.app, self.lv
        self.check_threads(name, fixture_worker)
        self.pump(frames)
        actual_view = app.view[1]
        if actual_view != view or lv.screen_active()._pointer != app.scr._pointer or app.failed_view:
            raise RuntimeError(f'{name}: wanted {view}, got {app.view!r} (failed view {app.failed_view!r})')
        if view == 'home' and (busy := app.current.snapshot_busy) is not None:
            deadline = time.perf_counter() + 3
            while busy():
                if time.perf_counter() >= deadline:
                    raise RuntimeError(f'{name}: Home hero did not settle before capture')
                # Let the decoder run without shifting later cases on the synthetic clock.
                time.sleep(.002)
                hero = app.current.hero3d
                if hero.timer is not None:
                    hero.timer.ready()
                lv.timer_handler()
        if overlay and not app.modal_open():
            raise RuntimeError(f'{name}: expected an open overlay')
        lv._lvgl.lv_refr_now(lv.ffi.NULL)
        pixels = bytes(lv.ffi.buffer(self.framebuffer))
        image = Image.frombytes('RGB', SIZE, pixels, 'raw', 'BGRX')
        image.save(self.output / f'{name}.png', compress_level=1)
        observed, findings, metrics = self.layout.check(app, image, check_glyphs=check_glyphs)
        for expected in labels:
            if not any(expected in text for text in observed):
                findings.append({'check': 'scenario label', 'subject': expected, 'severity': 1,
                                 'detail': f'Expected {expected!r} is absent from the capture'})
        if view == 'home':
            title = next((obj for obj in self.layout.children(app.scr)
                          if isinstance(obj, lv.label) and obj.get_text() == 'Kobra S1'), None)
            if title is not None and title.get_y() != 16:
                findings.append({'check': 'scenario layout', 'subject': 'Home title',
                                 'severity': abs(title.get_y() - 16),
                                 'detail': f'Home title is at y={title.get_y()}, expected y=16'})
        mark_known_text_clips(name, findings)
        self.cases[name] = {'findings': findings, **metrics}
        print(f'{name}: {len(findings)} findings', flush=True)
        return image

    def tap(self, x, y):
        for pressed in (1, 0):
            self.contact = x, y, pressed
            self.app.touch.read()
            self.pump(3)

    def label(self, value, root=None):
        root = self.app.scr if root is None else root
        return next(obj for obj, _, _ in self.layout.visible(root, (0, 0, *SIZE))
                    if isinstance(obj, self.lv.label) and obj.get_text() == value)

    def tune_receipts(self):
        app, moon = self.app, self.app.moon
        receipts = hasattr(app, 'speed_request')
        self.state(printer_state('printing'))
        app.tune()
        self.pump()
        self.tap(176, 220)
        key = ('speed', 50)
        command = moon.command(key)
        assert command is not None and app.overlay is None
        self.shot('print-tune-pending', 'print', labels=('50%…' if receipts else 'Setting…',))
        app.tune()
        pending = ('Current 125%', 'Setting 50%…') if receipts else ('Current 125%',)
        self.shot('tune-pending', 'print', overlay=True, labels=pending)
        moon._finish_command(key, command, True)
        failed = ('Current 125%', 'Couldn’t set 50%') if receipts else ('Current 125%',)
        self.shot('tune-failed', 'print', overlay=True, labels=failed)
        app.close_overlay()
        self.shot('print-tune-failed', 'print', labels=('Set failed',) if receipts else ('125%',))
        app.tune()
        self.pump()
        self.tap(624, 220)
        key = ('speed', 150)
        command = moon.command(key)
        assert command is not None and app.overlay is None
        moon._finish_command(key, command, False)
        self.shot('print-tune-sent', 'print', labels=('150% sent',) if receipts else ('125%',))
        self.state(printer_state('printing', gcode_move={'speed_factor': 1.5}))
        app.tune()
        self.shot('tune-confirmed', 'print', overlay=True, labels=('Current 150%',))
        app.close_overlay()

    def settings_cases(self):
        app, moon = self.app, self.app.moon
        # The same worker also runs on the baseline, where pending versions had no cards.
        supported = hasattr(moon, 'versions_checked')
        ready, net = moon.versions, moon.net
        moon.versions = '', ''
        moon.versions_checked = False
        app.render()
        pending = ('Checking version…',) if supported else ()
        self.shot('settings-versions-pending', 'settings', labels=pending)

        def cards():
            return tuple((obj._pointer, self.layout.rect(obj), obj.get_child(2)._pointer) for obj in
                         (self.label(title).get_parent() for title in ('Kobra S1 Combo', 'Rinkhals')))

        before = cards() if supported else None
        if supported:
            assert tuple(card[1] for card in before) == ((120, 240, 448, 316), (456, 240, 784, 316))
        # An empty response must still wake the retained view.
        request = self.moon._req
        self.moon._req = lambda *_args, **_kwargs: {'result': {}}
        try:
            moon._read_versions()
        finally:
            self.moon._req = request
        self.shot('settings-versions-unavailable', 'settings', labels=('Unavailable',) if supported else ())
        if supported:
            for title in ('Kobra S1 Combo', 'Rinkhals'):
                assert self.label(title).get_parent().get_child(2).get_text() == 'Unavailable'
        moon.versions = '', ready[1]
        moon.notify()
        self.shot('settings-versions-partial', 'settings', labels=(ready[1],))
        if supported:
            assert cards() == before, 'A partial response moved or rebuilt the version cards'
            assert self.layout.rect(self.label(ready[1]).get_parent()) == (456, 240, 784, 316)
            assert self.label('Unavailable').get_parent()._pointer == before[0][0]
        moon.versions = ready
        moon.notify()
        self.shot('settings-versions-ready', 'settings', labels=('Firmware ' + ready[0], ready[1]))
        if supported:
            assert cards() == before, 'A successful response rebuilt the version cards'

        ssid = 'W' * 31 + '7'
        moon.net = {'ssid': ssid, 'signal': -75}
        moon.notify()
        self.shot('settings-wifi-long-name', 'settings', labels=('Getting an IP address…',))
        commands = moon.command_version
        if supported:
            target = self.label('Wi-Fi').get_parent()
            assert self.layout.rect(target) == (120, 72, 448, 148)
            assert target.has_flag(self.lv.OBJ_FLAG.CLICKABLE)
        self.tap(284, 110)
        self.shot('settings-wifi-details', 'settings', overlay=supported,
                  labels=(ssid, '-75 dBm · Weak', 'Close') if supported else ())
        if supported:
            close = self.label('Close', app.overlay).get_parent().get_parent()
            target = self.layout.rect(close)
            assert target[2] - target[0] == 552 and target[3] - target[1] == 64, target
            name = self.label(ssid, app.overlay)
            x0, y0, x1, y1 = self.layout.rect(name)
            assert x1 - x0 == 552 and y1 - y0 > self.main.lh('caption'), 'Full SSID must wrap'
        moon.net = {**moon.net, 'ip': net['ip']}
        moon.notify()
        self.shot('settings-wifi-details-with-address', 'settings', overlay=supported, labels=(net['ip'],))
        if supported:
            assert self.label(net['ip'], app.overlay)
            assert self.layout.rect(close) == target, 'Network refresh moved Close'
            self.tap((target[0] + target[2]) // 2, (target[1] + target[3]) // 2)
            assert not app.modal_open(), 'Close did not dismiss Wi-Fi details'
        assert moon.command_version == commands, 'Wi-Fi details queued a printer command'
        moon.net = net
        moon.notify()

    def firmware_error_cases(self):
        app, moon = self.app, self.app.moon
        self.state(printer_state(webhooks={'state': 'shutdown',
                                          'state_message': 'Heater extruder not heating at expected rate'}))
        self.shot('firmware-error-with-lan', 'error', labels=('Scan for the', 'Restart firmware'))
        copy = 'Check the heater cable and the nozzle sock.'
        body = self.layout.rect(self.label(copy).get_parent())
        net = moon.net
        moon.net = {}
        moon.notify()
        self.shot('firmware-error-no-lan', 'error', labels=('Restart firmware',))
        if hasattr(moon, 'versions_checked'):
            assert self.layout.rect(self.label(copy).get_parent()) == body == (16, 127, 784, 307)
            assert self.label('Log unavailable').get_parent()._pointer == self.label(copy).get_parent()._pointer
        moon.net = net
        moon.notify()

    def hold_shots(self, view, name, *titles):
        lv, layout = self.lv, self.layout
        root = self.app.scr
        control = next(obj for obj, rect, _ in layout.visible(root, layout.rect(root))
                       if obj._pointer in layout.controls and hasattr(obj, '_cancel_hold')
                       and any(layout.is_text(child) and child.get_text() in titles
                               for child, _, _ in layout.visible(obj, rect)))
        lv._lvgl.lv_obj_send_event(control._pointer, lv.EVENT_CODE.PRESSED.value, lv.ffi.NULL)
        self.shot(f'{name}-first-press', view, frames=0)
        self.pump(12)
        self.shot(f'{name}-mid-hold', view)
        lv._lvgl.lv_obj_send_event(control._pointer, lv.EVENT_CODE.RELEASED.value, lv.ffi.NULL)
        self.shot(f'{name}-early-release', view, labels=('Hold 1 s',))
        # Let legacy release hints expire before capturing the next scenario.
        self.pump(192)

    def filament_recovery_cases(self):
        moon = self.app.moon

        def return_point():
            # The baseline uses the long caption in the header and after Load.
            try:
                caption = self.label('Back to print')
            except StopIteration:
                caption = self.label('Print')
            x0, y0, x1, y1 = self.layout.rect(caption)
            return (x0 + x1) // 2, (y0 + y1) // 2

        self.state(printer_state('paused', runout=True))
        self.tap(352, 428)  # Print → Filament, with the runout slot selected.
        self.shot('filament-runout-empty', 'filament', labels=('Slot 2 ran out', 'Load', 'Unload'))
        x, y = return_point()
        self.contact = x, y, 1
        self.app.touch.read()
        self.shot('filament-runout-return-pressed', 'filament', frames=1)
        self.contact = x, y, 0
        self.app.touch.read()
        self.pump(3)
        self.tap(352, 428)

        state = printer_state('paused', runout=True)
        state['mmu'].update(gate_status=[1, 1, 1, 1], filament='unloaded')
        self.state(state)
        self.shot('filament-runout-replacement', 'filament', labels=('replacement spool present', 'Load', 'Unload'))

        self.tap(228, 428)
        load = moon.command('filament')
        assert load is not None
        heating = {**state, 'extruder': {'temperature': 186, 'target': 220},
                   'mmu': {**state['mmu'], 'action': 'Heating'}}
        self.state(heating)
        self.shot('filament-runout-heating', 'filament', labels=('Heating nozzle', 'Loading slot 2'))
        self.state({**state, 'mmu': {**state['mmu'], 'action': 'Loading'}})
        self.shot('filament-runout-feeding', 'filament', labels=('Feeding', 'Loading slot 2'))

        moon._finish_command('filament', load, False, 'filament')
        moon.notice = ('Slot 2 loaded', False, self.clock.monotonic())
        self.state({**state, 'mmu': {**state['mmu'], 'filament': 'loaded'}})
        self.shot('filament-runout-loaded', 'filament', labels=('Slot 2 loaded.', 'Unload'))
        version = moon.command_version
        self.tap(*return_point())
        self.shot('print-runout-recovered', 'print', labels=('Slot 2 loaded.', 'Tap Resume.'))
        assert moon.command_version == version

    def matrix(self):
        app, moon = self.app, self.app.moon
        for name, state in (
            ('ready', printer_state()),
            ('heating', printer_state('printing', heating=True)),
            ('printing', printer_state('printing')),
            ('paused', printer_state('paused')),
            ('runout', printer_state('paused', runout=True)),
        ):
            self.state(state)
            app.browse = True  # Menu from the active print, including before its first layer.
            app.nav('home')
            for light in (False, True):
                moon.light = light
                app.render()
                lamp = 'on' if light else 'off'
                self.shot(f'home-{name}-light-{lamp}', 'home', labels=('Kobra S1', f'Light {lamp}'))

        self.state(printer_state('error'))
        for lamp in ('off', 'on'):
            moon.light = lamp == 'on'
            app.render()
            self.shot(f'home-error-light-{lamp}', 'error', labels=(f'Light {lamp}',))
        moon.light = False
        self.firmware_error_cases()
        self.state(printer_state(webhooks={'state': 'startup'}))
        self.shot('home-startup', 'offline', labels=('Almost ready',))
        self.state({'online': False})
        self.shot('home-offline', 'offline', labels=('Printer offline',))

        self.state(printer_state(mmu={**MMU, 'gate': 0, 'filament': 'loaded'}))
        app.nav('filament')
        self.shot('filament-loaded', 'filament', labels=('Loaded',))
        self.state(printer_state(mmu={**MMU, 'gate_status': [0, 0, 0, 0]}))
        self.shot('filament-empty', 'filament', labels=('Empty',))
        self.state(printer_state('printing'))
        app.browse = True
        app.nav('filament')
        app.sel_slot = 1
        app.render()
        self.shot('filament-active', 'filament', labels=('Feeding',))
        self.state(printer_state(mmu_machine={'unit_0': {'dryer_status': 'running', 'dryer_temp': 39,
                                                         'dryer_target_temp': 45, 'dryer_remaining': 132}}))
        app.done_seen = app.print_seq
        app.nav('filament')
        self.shot('filament-dryer', 'filament', labels=('Drying 45°',))

        for name, paths in (
            ('empty', []), ('one-page', [JOB, 'Cable guide.gcode.3mf', 'Bench tray.gcode.3mf']),
            ('many-pages', [JOB, *(f'Workshop part {i:02}.gcode.3mf' for i in range(1, 19))]),
            ('long-names', [LONG_JOB, JOB]),
        ):
            self.files(paths)
            app.nav('files')
            if name == 'many-pages':
                app.files_turn(1)
            self.shot(f'files-{name}', 'files', labels={
                'empty': ('No print files',), 'one-page': ('Lift handle',),
                'many-pages': ('2 /', 'Workshop part 06'), 'long-names': ('Storage compartment',),
            }[name])

        app.sort = 'name'
        app.render()
        self.shot('files-sort-name', 'files', labels=('A to Z', 'Storage compartment'))
        app.sort = 'new'

        app.open_start(JOB)
        self.shot('start', 'start', labels=('Lift handle',))
        self.hold_shots('start', 'delete', 'Delete')
        app.pick_slot(JOB, app.plan(JOB, moon.meta(JOB))[0])
        self.shot('start-slot-picker', 'start', overlay=True, labels=('Slot 1', 'Slot 4'))
        app.close_overlay()

        metadata = moon._meta.pop(LONG_JOB)
        metadata['tools'] += [{'t': 2, 'type': 'PLA', 'color': 0x40464e},
                              {'t': 3, 'type': 'PLA', 'color': 0x5078dc}]
        app.open_start(LONG_JOB)
        self.shot('start-four-tools-loading', 'start',
                  labels=('Storage compartment', 'Reading filament requirements…', 'reading the file'))
        moon._meta[LONG_JOB] = metadata
        moon.meta_ver += 1
        app.request_update()
        self.shot('start-four-tools-ready', 'start', labels=('Storage compartment', 'Slot 4'))

        self.start_unverified_cases()

        app.nav('controls')
        self.shot('controls-temperature', 'controls', labels=('Nozzle', 'Bed'))
        self.contact = 380, 172, 1
        app.touch.read()
        self.shot('controls-temperature-off-minus-pressed', 'controls', labels=('Heater off',), frames=1)
        self.contact = 380, 172, 0
        app.touch.read()
        self.pump(3)
        app.ctl_tab = 'move'
        app.render()
        self.shot('controls-move', 'controls', labels=('Home',))
        moon.notice = ('X axis homed', False, self.clock.monotonic())
        app.request_update()
        self.shot('toast', 'controls', labels=('X axis homed',))
        for name, message, labels in (
            ('toast-short-error', 'Move timed out', ('Move timed out',)),
            ('toast-two-line-error', 'The move didn’t finish within the time allowed. Check the printer and try again.',
             ('The move didn’t finish', 'try again.')),
        ):
            moon.notice = ('Move failed', True, self.clock.monotonic(), 'move', None, message)
            app.request_update()
            self.shot(name, 'controls', labels=labels)
        moon.notice = ('Move didn’t work: Must home axis first.', True, self.clock.monotonic())
        app.request_update()
        self.shot('dialog-command-error', 'controls', overlay=True, labels=('OK',))
        app.dismiss_toast()
        self.state(printer_state(toolhead={'homed_axes': 'xy'}))
        self.shot('controls-move-partial', 'controls', labels=('Z isn’t homed', 'Tap Home all', 'Steps in mm'))
        moon.busy['move'] = True
        app.request_update()
        self.shot('controls-move-homing', 'controls', labels=('Homing…',))
        moon.busy.pop('move')
        self.state(printer_state())
        app.nav('settings')
        self.shot('settings', 'settings', labels=('Workshop',))
        self.hold_shots('settings', 'reboot', 'Reboot')
        self.hold_shots('settings', 'stock-screen', 'Stock screen')
        self.settings_cases()

        self.state(printer_state('printing'))
        self.shot('print-printing', 'print', labels=('Lift handle',))
        self.hold_shots('print', 'stop', 'Stop')
        app.tune()
        self.shot('tune', 'print', overlay=True, labels=('Current 125%',))
        for factor, percent in ((.95, '95%'), (1.3, '130%')):
            self.state(printer_state('printing', gcode_move={'speed_factor': factor}))
            self.shot(f'tune-{percent[:-1]}', 'print', overlay=True, labels=(f'Current {percent}',))
        app.close_overlay()
        self.tune_receipts()
        self.state(printer_state('paused'))
        self.shot('print-paused', 'print')
        self.state(printer_state('paused', runout=True))
        runout = self.shot('print-runout', 'print')
        self.hold_shots('print', 'resume-override', 'Resume anyway', 'Resume')
        app.resume_warning = (1, True)
        app.render()
        name = 'print-runout-with-thumbnail'
        guarded = self.shot(name, 'print', labels=('Slot 2 · still empty',))
        well = (528, 72, 784, 208)
        if runout.crop(well).tobytes() != guarded.crop(well).tobytes():
            self.cases[name]['findings'].append({'check': 'scenario layout', 'subject': 'Runout preview',
                                                 'severity': 1, 'detail': 'Runout warning altered the preview well'})
        moving = printer_state('paused', runout=True)
        moving['mmu']['action'] = 'Loading'
        self.state(moving)
        self.shot('print-runout-moving', 'print', labels=('filament moving',))
        self.filament_recovery_cases()
        self.state(printer_state('complete'))
        self.shot('print-done', 'done', labels=('Print again',))
        for name, temp, label in (
            ('cooling', 35.8, 'Bed 36° · Cooling to 35° for removal'),
            ('just-above', 35.1, 'Bed 35° · Cooling to 35° for removal'),
            ('at-threshold', 35.0, 'Bed 35° · Ready to remove'),
            ('ready', 34.6, 'Bed 35° · Ready to remove'),
        ):
            self.state(printer_state('complete', heater_bed={'temperature': temp, 'target': 0}))
            self.shot(f'print-done-{name}', 'done', labels=(label,))
        paths = [record['path'] for record in moon.files]
        self.files([])
        moon.files_ready = moon.files_loaded = False
        supports_retry = hasattr(moon, 'retry_files')
        pending = ('Checking for the original file',) if supports_retry else ()
        self.shot('print-done-files-pending', 'done', labels=('Print again', *pending))
        if supports_retry:
            self.assert_rerun_target(enabled=False)
        seen = app.done_seen
        self.tap(204, 428)
        assert app.view[1] == ('done' if supports_retry else 'start')
        if not supports_retry:
            self.label('That file is gone')
            app.done_seen = seen
            app.render()
        self.catalogue_trace.append(f'Pending Print again tap → {app.view[1] if supports_retry else "start (file gone)"}')

        def reply(path):
            if path == '/server/files/list':
                if fail_read:
                    raise OSError('Fixture file list unavailable')
                return {'result': []}
            assert path == '/server/history/list', path
            return {'result': {'jobs': []}}

        with patch.object(self.moon, '_req', self.catalogue_request('Done', reply)), \
                patch.object(moon, '_scan_local_files', quiet):
            fail_read = True
            moon.refresh_files()
            failed = ('Couldn’t check the original file',) if supports_retry else ()
            self.shot('print-done-files-failed', 'done', labels=('Print again', *failed))
            if supports_retry:
                self.assert_rerun_target(enabled=False)
            fail_read = False
            moon.refresh_files()
        self.shot('print-done-missing', 'done', labels=('Original file', 'unavailable'))
        if supports_retry:
            self.assert_rerun_target(enabled=False)
            self.tap(494, 428)
            assert app.view[1] == 'files'
            app.done_seen = seen
            app.render()
        self.files(paths)
        self.shot('print-done-restored', 'done', labels=('Print again',))
        if supports_retry:
            self.assert_rerun_target(enabled=True)
            self.tap(204, 428)
            assert app.view[1] == 'start' and app.start_file == JOB
            app.done_seen = seen
            app.render()
        self.print_live_cases()
        self.thumbnail_cases()
        self.artwork_cases()
        self.filename_cases()
        self.catalogue_cases()

    def filename_cases(self):
        app = self.app
        arabic = 'حامل البكرة الطويل للطابعة فوق طاولة العمل حامل البكرة للطابعة (PLA 12.5).gcode.3mf'
        hebrew = 'מחזיק סליל למדפסת ליד שולחן העבודה וסליל נוסף ליד החלון 15.gcode.3mf'
        cjk = '測試スプールホルダー線軸支架印刷テスト長い名前の試作品線軸支架.gcode.3mf'
        emoji = ['Bracket 🧵.gcode.3mf', 'Bracket 😀.gcode.3mf', 'Bracket 👩‍🔧.gcode.3mf']
        left, right = 'workshop/a/Bracket.gcode.3mf', 'workshop/b/Bracket.gcode.3mf'
        updated = hasattr(self.main, 'refresh_file_title')
        self.state(printer_state())
        app.done_seen = app.print_seq
        self.files([arabic, hebrew, cjk, *emoji])
        app.nav('files')
        improved = hasattr(sys.modules['ui_type'], 'filename_rtl')
        expects = ['[U+1F9F5]', '[U+1F600]'] if updated and not improved else []
        if updated:
            expects += ['測試'] if os.environ.get('KOBRA_HOST_CJK_FONT') else ['◇' if improved else '[U+6E2C]']
            # Assert the visual word order and connected Arabic form at the right edge.
            expects += ['ﻞﻣﺎﺣ', 'קיזחמ']
        self.shot('files-international-names', 'files', labels=expects, check_glyphs=True)

        for suffix, path in (('arabic', arabic), ('hebrew', hebrew), ('cjk', cjk)):
            app.open_start(path)
            self.shot(f'start-long-{suffix}', 'start', check_glyphs=True)
            app.show_start_filename(path)
            labels = ('Full filename', 'PLA 12.5') if updated and suffix == 'arabic' else ('Full filename',)
            self.shot(f'filename-long-{suffix}', 'start', overlay=True, labels=labels, check_glyphs=True)
            app.close_overlay()

        state = printer_state('printing')
        state['print_stats']['filename'] = arabic
        self.state(state)
        self.shot('print-international-name', 'print', check_glyphs=True)
        self.state(printer_state())
        app.done_seen = app.print_seq
        self.files([left, right])
        app.nav('files')
        self.shot('files-duplicate-names', 'files', labels=('…/a/', '…/b/') if updated else ('Bracket',))
        for suffix, path in (('a', left), ('b', right)):
            app.open_start(path)
            self.shot(f'start-duplicate-name-{suffix}', 'start', labels=(f'…/{suffix}/',) if updated else ())
            app.show_start_filename(path)
            self.shot(f'filename-duplicate-name-{suffix}', 'start', overlay=True, labels=(path,) if updated else ())
            app.close_overlay()
        self.hold_shots('start', 'delete-duplicate-name', 'Delete')

    def filename_followup_cases(self):
        app, lv = self.app, self.lv
        persian = 'می\u200cسازد.gcode'
        paths = [persian, 'Thread 👩\u200d🔧.gcode', 'Bracket 𐌰.gcode']
        improved = hasattr(sys.modules['ui_type'], 'filename_rtl')
        shaped = 'ﺩﺯﺎﺳﯽﻣ'

        def check_alignment(value, align, root=None):
            label = self.label(value, root)
            assert lv._lvgl.lv_obj_calculate_style_text_align(label._pointer, 0, value.encode()) == align.value, value

        self.state(printer_state())
        app.done_seen = app.print_seq
        self.files(paths)
        app.nav('files')
        self.shot('files-joining-and-missing-glyphs', 'files', check_glyphs=True,
                  labels=(shaped, 'Thread ◇', 'Bracket ◇') if improved else ())
        if improved:
            check_alignment(shaped, lv.TEXT_ALIGN.RIGHT)
        app.nav('home')
        self.shot('home-persian-name', 'home', check_glyphs=True, labels=(shaped,) if improved else ())
        if improved:
            check_alignment(shaped, lv.TEXT_ALIGN.RIGHT)

        app.open_start(persian)
        self.shot('start-persian-name', 'start', check_glyphs=True, labels=(shaped,) if improved else ())
        if improved:
            check_alignment(shaped, lv.TEXT_ALIGN.RIGHT)
        app.show_start_filename(persian)
        self.shot('filename-persian-gcode', 'start', overlay=True, check_glyphs=True,
                  labels=(shaped + '.gcode',) if improved else ('Full filename',))
        if improved:
            check_alignment(shaped + '.gcode', lv.TEXT_ALIGN.RIGHT, app.overlay)
        app.close_overlay()
        self.files(['Plain bracket.gcode'])
        app.nav('files')
        self.pump()
        check_alignment('Plain bracket', lv.TEXT_ALIGN.LEFT)

        # Marks and descenders from the fallback faces can overhang an Inter line.
        for script, path, title in (('arabic', ACCENTED_JOB, _VISUAL_ACCENTED_TITLE),
                                    ('hebrew', POINTED_HEBREW_JOB, _VISUAL_POINTED_TITLE)):
            self.files([path])
            app.nav('files')
            self.shot(f'files-{script}-marks', 'files', labels=(title,), check_glyphs=True)
            app.nav('home')
            self.shot(f'home-{script}-marks', 'home', labels=(title,), check_glyphs=True)
            app.open_start(path)
            self.shot(f'start-{script}-marks', 'start', labels=(title,), check_glyphs=True)
            app.show_start_filename(path)
            self.shot(f'filename-{script}-marks', 'start', overlay=True, labels=('Full filename',), check_glyphs=True)
            app.close_overlay()

    def assert_rerun_target(self, *, enabled):
        # The topic label is nested in the button's text column.
        action = self.label('Print again').get_parent().get_parent()
        assert self.layout.rect(action) == (16, 392, 392, 464)
        assert action.has_flag(self.lv.OBJ_FLAG.CLICKABLE) == enabled

    def catalogue_request(self, scenario, reply):
        def request(path, method='GET', params=None, **_kwargs):
            query = '?' + urlencode(params, quote_via=quote) if params else ''
            self.catalogue_trace.append(f'{scenario} {method} {path}{query}')
            return reply(path)
        return request

    def catalogue_cases(self):
        app, moon = self.app, self.app.moon
        supports_retry = hasattr(moon, 'retry_files')
        self.state(printer_state())
        app._dismiss_done()
        self.files([])
        moon.files_ready = moon.files_loaded = False
        app.nav('files')
        self.shot('files-catalogue-loading', 'files', labels=('Loading files',))
        response = None
        started, release, finished = Event(), Event(), Event()

        def reply(path):
            if path == '/server/history/list':
                return {'result': {'jobs': []}}
            assert path == '/server/files/list', path
            if response is None:
                raise self.moon.MoonReplyError('Fixture incomplete file-list reply')
            if supports_retry and hold_retry:
                started.set()
                assert release.wait(5), 'Retry did not complete'
            return {'result': response}

        hold_retry = False
        with patch.object(self.moon, '_req', self.catalogue_request('Files', reply)), \
                patch.object(moon, '_scan_local_files', quiet), patch.object(moon, '_read_net', quiet):
            moon.refresh_files()
            expected_failure = ('Couldn’t load files', 'Retry') if supports_retry else ('No print files yet',)
            self.shot('files-catalogue-failed', 'files', labels=expected_failure)
            self.state(printer_state(stale=True))
            self.shot('files-catalogue-offline', 'files',
                      labels=('Printer connection unavailable',) if supports_retry else ('No print files yet',))
            if supports_retry:
                moon.retry_files()
                assert not moon.files_retrying
            self.state(printer_state())
            response = [{'path': JOB.replace('.gcode.3mf', '.gcode'), 'modified': EPOCH, 'size': 400_000}]

            if supports_retry:
                listing = moon.refresh_files

                class RetryFinished(Exception):
                    pass

                def refresh(**kwargs):
                    listing(**kwargs)
                    # The production loop runs for the life of the app. This fixture
                    # owns one dispatch and stops before the loop can poll again.
                    raise RetryFinished

                def run_retry():
                    try:
                        self.moon.Moon._refresh_loop(moon)
                    except RetryFinished:
                        finished.set()

                # Isolate the dispatch from work queued by the surrounding cases.
                with (patch.object(moon, '_background', Event()),
                      patch.object(moon, '_refresh_work', set()),
                      patch.object(moon, '_file_events', []),
                      patch.object(moon, '_light_check', None),
                      patch.object(moon, 'refresh_files', refresh)):
                    self.tap(452, 384)
                    moon.retry_files()
                    assert moon._refresh_work == {'files_retry'}
                    hold_retry = True
                    start = len(self.catalogue_trace)
                    worker = Thread(target=run_retry, name='fixture-catalogue-retry', daemon=True)
                    moon._background.set()
                    worker.start()
                    try:
                        assert started.wait(5), 'Retry never reached the file-list request'
                        moon.retry_files()
                        assert not moon._refresh_work
                        self.shot('files-catalogue-retrying', 'files', labels=('Loading files',), fixture_worker=worker)
                    finally:
                        release.set()
                        worker.join(timeout=5)
                        assert not worker.is_alive(), 'Retry worker did not stop'
                    assert finished.is_set(), 'Retry worker did not publish its result'
                assert self.catalogue_trace[start:] == ['Files GET /server/files/list?root=gcodes']
            else:
                self.shot('files-catalogue-retrying', 'files', labels=expected_failure)
                moon.refresh_files()
            self.shot('files-catalogue-recovered', 'files', labels=('Lift handle',))

            response = None
            moon.refresh_files()
            self.shot('files-catalogue-retained', 'files',
                      labels=('Lift handle', 'Load failed', 'Retry') if supports_retry else ('Lift handle',))
            if hasattr(moon, 'files_subscription'):
                retry = self.label('Retry').get_parent().get_parent()
                sort = self.label('Newest').get_parent() if app.sort == 'new' else self.label('A to Z').get_parent()
                assert self.layout.rect(retry) == (424, 72, 528, 120)
                assert self.layout.rect(sort)[1::2] == (72, 120)
                assert self.layout.hit_box(retry, self.layout.rect(retry.get_parent())) == (424, 64, 528, 128)
                assert self.layout.hit_box(sort, (0, 0, *SIZE))[2] < 424
                with patch.object(moon, '_refresh_work', set()), patch.object(moon, 'files_retrying', False):
                    self.tap(476, 65)  # Expanded target above the visible pill.
                    assert moon._refresh_work == {'files_retry'}

    def reprint_catalogue_cases(self):
        app, moon = self.app, self.app.moon
        guarded = hasattr(moon, 'files_subscription')
        self.state(printer_state())
        app._dismiss_done()
        app.nav('home')
        self.files([JOB])
        moon.history = [{'filename': JOB}]
        self.pump(75)  # Finish any pending Home idle-return animation before sampling.
        self.shot('home-recent-file-present', 'home', labels=('LAST PRINT', 'Print again'))
        title = self.label('Print again')
        title_rect = self.layout.rect(title)
        action_rect = self.layout.rect(title.get_parent().get_parent())
        self.files([])
        for pending, case, caption in (
                (False, 'missing', 'Original file unavailable'),
                (True, 'loading', 'Checking for the original file…')):
            moon.files_ready = not pending
            moon.files_ver += 1
            moon.notify()
            self.shot(f'home-recent-file-{case}', 'home',
                      labels=('LAST PRINT', 'Print again', *((caption,) if guarded else ())))
            title = self.label('Print again')
            again = title.get_parent().get_parent()
            assert self.layout.rect(title) == title_rect
            assert self.layout.rect(again) == action_rect
            assert again.has_flag(self.lv.OBJ_FLAG.CLICKABLE) == (not guarded)
            for x, y in ((612, 276), (612, 160)):  # Both the action and the recent card.
                self.tap(x, y)
                assert app.view[1] == ('home' if guarded else 'start')
                if not guarded:
                    self.label('That file is gone')
                    app.nav('home')
        moon.history = []
        self.files([JOB])
        self.state(printer_state('printing'))
        self.state(printer_state('complete'))

        rows = moon.files
        fail_read = cross_reconnect = False

        def reconnect():
            self.state(printer_state('complete', stale=True))
            moon._subscription_ready_at = self.clock.monotonic()
            self.state(printer_state('complete'))

        def reply(path):
            if path == '/server/history/list':
                return {'result': {'jobs': []}}
            assert path == '/server/files/list', path
            if cross_reconnect:
                reconnect()
            if fail_read:
                raise OSError('Fixture file list unavailable')
            return {'result': rows}

        def checked_again(case, *, pending):
            caption = ('Checking for the original file',) if guarded and pending else ()
            self.shot(f'print-done-reconnect-{case}', 'done', labels=('Print again', *caption))
            self.assert_rerun_target(enabled=not (guarded and pending))

        with patch.object(self.moon, '_req', self.catalogue_request('Reconnect', reply)), \
                patch.object(moon, '_scan_local_files', quiet):
            moon.refresh_files()
            reconnect()
            checked_again('before-relist', pending=True)
            seen = app.done_seen
            self.tap(204, 428)
            assert app.view[1] == ('done' if guarded else 'start')
            app.done_seen = seen
            app.render()

            cross_reconnect = True
            moon.refresh_files()
            cross_reconnect = False
            checked_again('crossed-request', pending=True)

            revision = moon.files_ver
            moon.refresh_files()
            if guarded:
                assert moon.files_ver == revision + 1 and moon.files is rows
            checked_again('unchanged-list', pending=False)

            reconnect()
            fail_read = True
            moon.refresh_files()
            self.shot('print-done-reconnect-failed', 'done', labels=('Couldn’t check the original file',))
            self.assert_rerun_target(enabled=False)
            fail_read = False
            moon.refresh_files()
            checked_again('recovered', pending=False)

    def artwork_cases(self):
        app, moon = self.app, self.app.moon
        self.state(printer_state())
        app.done_seen = app.print_seq
        app.browse = True
        moon.light = False
        app.nav('home')
        self.pump()
        hero = app.current.hero3d
        hero.suspend()
        hero.position = 15
        decoded = hero.frames.read_contact(hero._frame_key())
        assert decoded.error is None
        hero._publish(decoded)
        assert hero.frame == 15 and hero.shows_display_status
        self.shot('home-ready-oblique', 'home', labels=('Kobra S1',))

        self.state(printer_state(mmu={**MMU, 'gate_status': [1, 0, 0, 1]}))
        app.nav('filament')
        self.shot('filament-mixed-bays', 'filament', labels=('Empty',))

    def print_live_cases(self):
        self.state(printer_state())
        warming = printer_state('printing', heating=True)
        self.state(warming)
        self.shot('print-nozzle-heat-up', 'print', labels=('Nozzle heat-up', '65%'))
        self.state(dict(warming, extruder={'temperature': 220, 'target': 220},
                        heater_bed={'temperature': 24, 'target': 60}))
        self.shot('print-bed-heat-up', 'print', labels=('Bed heat-up', '40%'))
        self.state(dict(warming, extruder={'temperature': 220, 'target': 220}))
        self.shot('print-zero-starting', 'print', labels=('Layer 0 / 123', '0%'))

        self.app.moon._meta[JOB]['time'] = 90_000
        for name, progress, layer, duration, labels in (
            ('overnight', .12, 15, 10_800, ('Ends tomorrow around', 'Layer 15 / 123')),
            ('near-end', .996, 122, 10_805, ('99%', 'Layer 122 / 123')),
            ('finishing', 1.0, 123, 10_811, ('Finishing', 'Waiting for completion', '100%')),
        ):
            state = printer_state('printing')
            state['print_stats'].update(print_duration=duration, info={'current_layer': layer, 'total_layer': 123})
            state['virtual_sdcard'] = state['display_status'] = {'progress': progress}
            self.state(state)
            self.shot('print-' + name, 'print', labels=labels)
            self.pump(180)
        self.state(printer_state('complete'))
        self.shot('print-after-finishing', 'done')

        self.state(printer_state('printing'))
        self.app.browse = True
        self.app.nav('controls')
        self.shot('controls-move-locked', 'controls', labels=('Locked during print', 'Home all', 'Motors off', 'Z · Bed'))
        self.material_cases()

    def home_retry_cases(self):
        app, moon = self.app, self.app.moon
        # The fixture also runs against the pre-feedback baseline.
        feedback = hasattr(moon, 'retry_status')
        self.state(printer_state())
        near_end = printer_state('printing', virtual_sdcard={'progress': .9999})
        self.state(near_end)
        app.browse = True
        app.nav('home')
        self.shot('home-near-end', 'home', labels=('Printing', '99%', 'Back to print'))

        finishing = dict(near_end, virtual_sdcard={'progress': 1.0})
        moon._publish_state(finishing)
        self.shot('home-finishing', 'home',
                  labels=('Finishing' if feedback else 'Printing', '100%', 'Back to print'))
        moon._publish_state(dict(finishing, print_stats=dict(finishing['print_stats'], state='paused')))
        self.shot('home-paused-at-100', 'home', labels=('Paused', '100%', 'Back to print'))
        self.state(printer_state('complete'))
        self.shot('home-after-finishing', 'done')

        self.state(printer_state('printing'))
        self.state({'online': False})
        self.shot('offline-retry-idle', 'offline', labels=('Retry connection', 'A print was running.'))
        self.tap(612, 348)
        self.shot('offline-retry-pending', 'offline',
                  labels=('Connecting…' if feedback else 'Retry connection', 'A print was running.'))
        if feedback:
            # No subscription worker runs in the matrix. Deliver its failure on this frame.
            moon._connection_retry = 'connecting', moon.retry_deadline()
            moon._failed_subscription(OSError('Fixture subscription failed'))
        self.shot('offline-retry-failed', 'offline',
                  labels=('Retry connection', 'Retry couldn’t connect.' if feedback else 'Can’t reach the printer',
                          'A print was running.'))
        self.tap(612, 348)
        if feedback:
            moon._connection_retry = None, None  # Successful subscription status.
        self.state(printer_state('printing'))
        self.shot('offline-retry-succeeded', 'print', labels=('PRINTING', 'Pause'))

    def material_cases(self):
        app, moon = self.app, self.app.moon
        materials = [
            'Carbon Fiber Reinforced Nylon PA12', 'Polycarbonate High Temperature PC Blend',
            'PETG High Flow Matte', 'Thermoplastic Polyurethane 95A',
        ]
        aliases = ('PA12-CF', 'PC Blend', 'PETG HF', 'TPU 95A')
        mmu = {**MMU, 'gate': 1, 'filament': 'loaded', 'gate_material': materials}
        app.done_seen = app.print_seq
        self.files([JOB])
        moon._meta[JOB]['tools'] = [
            {'t': i, 'type': name, 'color': int(color, 16)}
            for i, (name, color) in enumerate(zip(materials, MMU['gate_color']))
        ]
        self.state(printer_state(mmu=mmu))
        app.nav('home')
        self.shot('home-long-materials', 'home', labels=aliases)
        app.nav('filament')
        self.shot('filament-long-materials', 'filament', labels=aliases)
        app.open_start(JOB)
        self.shot('start-long-materials', 'start', labels=aliases)
        app.pick_slot(JOB, app.plan(JOB, moon.meta(JOB))[1])
        self.shot('picker-long-materials', 'start', overlay=True,
                  labels=('Choose filament slot', 'File needs · White PC Blend', *aliases))
        app.close_overlay()
        self.state(printer_state('printing', mmu=mmu))
        app.back_to_print()
        self.shot('print-long-material', 'print', labels=('PC Blend',))

    def start_unverified_cases(self):
        app, moon = self.app, self.app.moon
        supported = (Path(self.main.__file__).parent / 'start_review.py').is_file()
        metadata = moon._meta.pop(JOB)
        moon._meta_fail[JOB] = time.time()
        app.open_start(JOB)
        labels = ('Filament and slots unverified.', 'Review & start', 'Slot 1') if supported else ('Start print',)
        self.shot('start-unreadable-details', 'start', labels=labels)
        if supported:
            self.tap(340, 428)
        self.shot('start-unreadable-review', 'start', overlay=supported,
                  labels=('Start without verified details?', 'Planned slot 1', 'Hold 1 s') if supported else ())

        moon._meta[JOB] = metadata
        moon._meta_fail.pop(JOB)
        moon.meta_ver += 1
        moon.notify()
        self.shot('start-details-arrived', 'start', overlay=supported,
                  labels=('File details or slot plan changed.', 'Close to review') if supported else ())
        app.close_overlay()

        moon._meta[JOB] = {**metadata, 'tools': [metadata['tools'][0], {**metadata['tools'][1], 'type': ''}]}
        moon.meta_ver += 1
        moon.notify()
        app.render()
        self.shot('start-partial-details', 'start', labels=labels)
        moon._meta[JOB] = metadata
        moon.meta_ver += 1
        moon.notify()

    def thumbnail_cases(self):
        app, moon = self.app, self.app.moon
        app.done_seen = app.print_seq
        self.state(printer_state())
        dark, missing = 'Dark vent.gcode.3mf', 'No thumbnail.gcode.3mf'
        self.files([dark, missing])
        moon._meta[dark]['thumb'] = self.dark_thumbnail
        moon._meta[missing].pop('thumb')
        app.nav('files')
        self.shot('files-thumbnail-states', 'files', labels=('No preview',))

        self.state(printer_state('printing'))
        self.shot('print-thumbnail-loading', 'print')
        moon._meta[JOB] = {'_revision': (JOB, 0, 0)}
        app.render()
        self.shot('print-thumbnail-unavailable', 'print', labels=('No preview',))


def check_assets(app):
    # Catch an unhydrated checkout before LVGL silently falls back to placeholder art.
    for name in ('boot-assets/startup.raw', 'boot-assets/hero.raw', 'assets/ace/base.z',
                 'assets/icons/icons.pack', 'hero/kobra_printer/manifest.json',
                 'fonts/Filename-Arabic.ttf', 'fonts/Filename-Hebrew.ttf'):
        path = app / name
        if path.is_file():
            with path.open('rb') as asset:
                if asset.read(42).startswith(b'version https://git-lfs.github.com/spec/v1'):
                    raise RuntimeError(f'Missing LFS data for {path}. Populate the local Git LFS cache first.')


def render_worker(source, output):
    check_assets(source / 'app')
    with tempfile.TemporaryDirectory(prefix='kobra-render-') as temporary:
        work = Path(temporary)
        renderer = Renderer(output)
        try:
            renderer.install(source, work)
            renderer.matrix()
            renderer.home_retry_cases()
            renderer.filename_followup_cases()
            renderer.reprint_catalogue_cases()
            renderer.check_threads('after final capture')
        finally:
            for path in work.glob('app.log*'):
                (output / path.name).write_bytes(path.read_bytes())
        tracebacks = sum(path.read_text(encoding='utf-8').count('Traceback (most recent call last)')
                         for path in output.glob('app.log*'))
        data = {'cases': renderer.cases, 'tracebacks': tracebacks, 'network_attempts': renderer.network_attempts,
                'catalogue_trace': renderer.catalogue_trace}
        (output / 'audit.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        rss = {'rss_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}
        (output / 'metrics.json').write_text(json.dumps(rss, indent=2) + '\n', encoding='utf-8')


class Git:
    def __init__(self, root):
        self.root = root
        self.temp = Path(tempfile.gettempdir()).resolve()
        if self.usable('git'):
            self.executable = 'git'
            return
        if 'microsoft' not in os.uname().release.lower():
            raise RuntimeError(f'--baseline needs Git and Git LFS that can read the checkout at {root}')
        if not self.usable('git.exe'):
            raise RuntimeError(f'--baseline needs Git and Git LFS that can read {root}. '
                               'Install Git LFS in WSL or make Git for Windows with Git LFS available on PATH.')
        self.executable = 'git.exe'
        windows_temp = subprocess.check_output(['cmd.exe', '/d', '/c', 'echo %TEMP%'], cwd='/mnt/c', text=True).strip()
        self.temp = self.host_path(windows_temp).resolve()

    def usable(self, executable):
        try:
            return all(subprocess.run([executable, *args], cwd=self.root, capture_output=True).returncode == 0
                       for args in (('rev-parse', '--show-toplevel'), ('lfs', 'version')))
        except FileNotFoundError:
            return False

    def host_path(self, path):
        if self.executable == 'git.exe':
            path = subprocess.check_output(['wslpath', '-u', path], text=True).strip()
        return Path(path)

    def run(self, *args, cwd=None, pass_fds=()):
        return subprocess.check_output([self.executable, *args], cwd=cwd or self.root, encoding='utf-8',
                                       pass_fds=pass_fds,
                                       env={**os.environ, 'GIT_LFS_SKIP_SMUDGE': '1', 'GIT_NO_LAZY_FETCH': '1',
                                            'GIT_TERMINAL_PROMPT': '0'}).strip()

    def prune_baselines(self):
        # Git's general prune can remove other users' worktrees. Only reclaim our registered staging paths.
        for record in self.run('worktree', 'list', '--porcelain', '-z').split('\0\0'):
            heading, _, attributes = record.partition('\0')
            raw = heading.removeprefix('worktree ')
            candidate = Path(raw)
            if candidate.name != 'tree' or not candidate.parent.name.startswith(BASELINE_PREFIX):
                continue
            # A WSL and a Windows Git process can share a repository but record different path styles.
            if self.executable == 'git.exe' and raw.startswith('/') and not raw.startswith('//'):
                continue
            if self.executable == 'git' and not candidate.is_absolute():
                continue
            tree = self.host_path(raw)
            stage = tree.parent
            reported_stale = any(field.startswith('prunable ') for field in attributes.split('\0'))
            # Git may expand the Windows short path returned for %TEMP%.
            in_temp = stage.parent.is_dir() and stage.parent.samefile(self.temp)
            if not in_temp or stage.is_symlink() or tree.is_symlink():
                if reported_stale and not tree.exists():
                    self.run('worktree', 'remove', '--force', raw)
                continue
            # DrvFS locks reached through a short path and its long alias can be independent.
            stage = self.temp / stage.name
            tree = stage / 'tree'
            try:
                lease = (stage / 'lease').open('rb')
            except FileNotFoundError:
                if reported_stale and not tree.exists():
                    self.run('worktree', 'remove', '--force', raw)
                continue
            with lease:
                try:
                    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                # Another invocation may have removed this worktree while we were reading the list.
                if stage.is_dir() and (tree.is_dir() or reported_stale):
                    self.run('worktree', 'remove', '--force', raw, pass_fds=(lease.fileno(),))
                    shutil.rmtree(stage)

    @contextmanager
    def worktree(self, commit):
        with tempfile.TemporaryDirectory(prefix=BASELINE_PREFIX, dir=self.temp) as temporary:
            tree = Path(temporary) / 'tree'
            git_path = str(tree)
            if self.executable == 'git.exe':
                git_path = subprocess.check_output(['wslpath', '-w', git_path], text=True).strip()
            with (tree.parent / 'lease').open('xb') as lease:
                fcntl.flock(lease, fcntl.LOCK_EX)
                held = (lease.fileno(),)
                self.run('worktree', 'add', '--quiet', '--detach', '--no-checkout', git_path, commit, pass_fds=held)
                try:
                    # LFS needs the baseline's attributes even in this app-only checkout.
                    self.run('checkout', 'HEAD', '--', '.gitattributes', 'app', cwd=tree, pass_fds=held)
                    hero = 'native/hero_display/hero_display.c'
                    if self.run('ls-tree', 'HEAD', hero, cwd=tree, pass_fds=held):
                        self.run('checkout', 'HEAD', '--', hero, cwd=tree, pass_fds=held)
                    self.run('lfs', 'checkout', 'app/**', cwd=tree, pass_fds=held)
                    yield tree, held
                finally:
                    self.run('worktree', 'remove', '--force', git_path, pass_fds=held)


def run_render(source, output, *, pass_fds=()):
    output.mkdir()
    started = time.perf_counter()
    log = output / 'renderer.log'
    try:
        with log.open('w', encoding='utf-8') as stream:
            result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--worker', str(source), str(output)],
                                    stdout=stream, stderr=subprocess.STDOUT, timeout=WORKER_TIMEOUT, pass_fds=pass_fds,
                                    env={**os.environ, 'PYTHONHASHSEED': '0'})
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f'Render exceeded {WORKER_TIMEOUT} s. See {log}') from error
    if result.returncode:
        raise RuntimeError(f'Render failed ({result.returncode}). See {log}\n' + log.read_text()[-3000:])
    data = json.loads((output / 'audit.json').read_text(encoding='utf-8'))
    data.update(json.loads((output / 'metrics.json').read_text(encoding='utf-8')))
    data['renderer_tracebacks'] = log.read_text(encoding='utf-8').count('Traceback (most recent call last)')
    data['seconds'] = time.perf_counter() - started
    print(f'{output.name}: {len(data["cases"])} cases, {data["seconds"]:.1f} s, '
          f'{data["rss_mib"]:.1f} MiB peak RSS, {data["tracebacks"]} app tracebacks', flush=True)
    return data


def compare(output, cases, baseline_ref, current_ref):
    diff_dir = output / 'diff'
    diff_dir.mkdir()
    rows = []
    for case in cases:
        paths = [output / run / f'{case}.png' for run in ('baseline', 'current', 'diff')]
        with Image.open(paths[0]) as before, Image.open(paths[1]) as after:
            red, green, blue = ImageChops.difference(before, after).split()
            mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda pixel: 255 if pixel else 0)
            changed = mask.histogram()[255]
            diff = ImageOps.grayscale(after).point(lambda pixel: pixel // 4).convert('RGB')
            diff.paste('#ff4693', (0, 0, *SIZE), mask)
            diff.save(paths[2], compress_level=1)
        rows.append((case, changed, paths))

    # Keep changed panels at 4× and bound each PNG's decoded size, even if every case changes.
    pages = []
    unchanged = []
    font = ImageFont.load_default(size=18)
    for row in rows:
        if row[1]:
            pages.append(([row], 4))
        else:
            unchanged.append(row)
    pages.extend((unchanged[i:i + 4], 1) for i in range(0, len(unchanged), 4))
    links = {}
    for index, (page, scale) in enumerate(pages, 1):
        width, height = (value * scale for value in SIZE)
        canvas = Image.new('RGB', (3 * width + 64, len(page) * (height + 52) + 24), '#15181c')
        draw = ImageDraw.Draw(canvas)
        filename = 'contact-sheet.png' if index == 1 else f'contact-sheet-{index:02}.png'
        for line, (case, changed, paths) in enumerate(page):
            links[case] = filename
            y = line * (height + 52) + 12
            for column, (label, path) in enumerate(zip(('Baseline', 'Current', 'Diff'), paths)):
                x = 16 + column * (width + 16)
                detail = f'{case} | {label} | {changed / (SIZE[0] * SIZE[1]):.2%} changed'
                draw.text((x, y + 8), detail, fill='white', font=font)
                with Image.open(path) as image:
                    canvas.paste(image.resize((width, height), Image.Resampling.NEAREST), (x, y + 36))
        canvas.save(output / filename, compress_level=1)

    html = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Kobra screen comparison</title>',
            '<style>body{font:16px system-ui;background:#15181c;color:#eee;margin:24px} article{margin:24px 0}'
            'section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}figure{margin:0}'
            'img{width:100%;image-rendering:pixelated}a{color:#9dc8ff}.changed{color:#ff8eb7}</style>',
            '<h1>Kobra screen comparison</h1>', f'<p>Baseline <code>{escape(baseline_ref)}</code> · '
            f'Current <code>{escape(current_ref)}</code> · Magenta marks changed RGB pixels.</p>',
            '<p><a href="baseline/audit.json">Baseline audit</a> · <a href="current/audit.json">Current audit</a></p>']
    percentages = {}
    for case, changed, paths in rows:
        percent = percentages[case] = 100 * changed / (SIZE[0] * SIZE[1])
        css = 'changed' if changed else ''
        html.append(f'<article><h2 class="{css}">{case} · {percent:.2f}% ({changed:,} pixels)</h2>'
                    f'<p><a href="{links[case]}">PNG sheet</a></p><section>')
        for label, path in zip(('Baseline', 'Current', 'Diff'), paths):
            relative = path.relative_to(output).as_posix()
            html.append(f'<figure><a href="{relative}"><img loading="lazy" src="{relative}" alt="{label} {case}">'
                        f'</a><figcaption>{label}</figcaption></figure>')
        html.append('</section></article>')
    (output / 'contact-sheet.html').write_text('\n'.join(html) + '\n', encoding='utf-8')
    (output / 'diff-percent.json').write_text(json.dumps(percentages, indent=2) + '\n', encoding='utf-8')
    return percentages


def failures(current, baseline, max_rss, max_diff, percentages, *, smoke=False):
    failed = False
    for case, result in current['cases'].items():
        previous = baseline['cases'][case]['findings'] if baseline else ()
        old = defaultdict(deque)
        for item in sorted(previous, key=lambda item: item['severity'], reverse=True):
            if 'known' not in item:
                old[item['check'], item['subject']].append(item['severity'])
        for item in sorted(result['findings'], key=lambda item: item['severity'], reverse=True):
            if 'known' in item:
                print(f'known {case} {item["check"]}: {item["detail"]}. {item["known"]}')
                continue
            severities = old[item['check'], item['subject']]
            existing = bool(severities) and item['severity'] <= severities[0]
            if existing:
                severities.popleft()
            if smoke:
                print(f'layout {case} {item["check"]}: {item["detail"]}')
                continue
            prefix = 'existing' if existing else 'FAIL'
            print(f'{prefix} {case} {item["check"]}: {item["detail"]}')
            failed |= not existing
    for run in (current, baseline):
        if run is None:
            continue
        if run['tracebacks'] or run['renderer_tracebacks']:
            print('FAIL traceback (see app.log and renderer.log)')
            failed = True
        if run['network_attempts']:
            print(f'FAIL blocked network attempts: {run["network_attempts"]}')
            failed = True
    if max_rss is not None and current['rss_mib'] > max_rss:
        print(f'FAIL peak RSS {current["rss_mib"]:.1f} MiB exceeds {max_rss:g} MiB')
        failed = True
    if max_diff is not None:
        for case, percent in percentages.items():
            if percent > max_diff:
                print(f'FAIL {case}: {percent:.2f}% changed exceeds {max_diff:g}%')
                failed = True
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--baseline', metavar='GIT_REF', help='compare with a locally available Git ref')
    mode.add_argument('--smoke', action='store_true', help='report layout findings without failing on them')
    parser.add_argument('--output', type=Path, help='new output directory (default: unique directory in /tmp)')
    parser.add_argument('--max-rss-mib', type=float, help='fail when the current renderer exceeds this peak RSS')
    parser.add_argument('--max-diff-percent', type=float, help='fail if any case exceeds this pixel change percentage')
    parser.add_argument('--worker', nargs=2, metavar=('SOURCE', 'OUTPUT'), help=argparse.SUPPRESS)
    args = parser.parse_args()
    binding = os.environ.get('KOBRA_HOST_LVGL')
    if not binding or not (Path(binding) / 'lvgl').is_dir():
        parser.error('set KOBRA_HOST_LVGL to the directory containing the host lvgl package')
    try:
        os.environ['KOBRA_HERO_CODEC_LIB'] = str(require_hero_codec(ROOT))
    except SystemExit as error:
        print(f'screens: {error}', file=sys.stderr)
        return 2
    if args.worker:
        faulthandler.dump_traceback_later(WORKER_TIMEOUT - 10)
        try:
            render_worker(*map(Path, args.worker))
        except LeakedThreads as error:
            print(error, file=sys.stderr, flush=True)
            # Python would otherwise wait for leaked non-daemon threads on exit.
            os._exit(2)
        faulthandler.cancel_dump_traceback_later()
        return 0
    if args.max_diff_percent is not None and (not args.baseline or not 0 <= args.max_diff_percent <= 100):
        parser.error('--max-diff-percent requires --baseline and a number from 0 to 100')
    if args.max_rss_mib is not None and not 0 < args.max_rss_mib < float('inf'):
        parser.error('--max-rss-mib must be a positive finite number')
    try:
        baseline = None
        percentages = {}
        if args.baseline:
            git = Git(ROOT)
            commit = git.run('rev-parse', '--verify', '--end-of-options', f'{args.baseline}^{{commit}}')
            git.prune_baselines()
        output = args.output or Path(tempfile.mkdtemp(prefix='kobra-screens-'))
        if args.output:
            output.mkdir(parents=True)
        output = output.resolve()
        print(f'Screen report: {output}', flush=True)
        current = run_render(ROOT, output / 'current')
        if args.baseline:
            with git.worktree(commit) as (tree, held):
                baseline = run_render(tree, output / 'baseline', pass_fds=held)
            if current['cases'].keys() != baseline['cases'].keys():
                raise RuntimeError('Baseline and current renders produced different case sets')
            percentages = compare(output, current['cases'], f'{args.baseline} ({commit[:12]})',
                                  f'{git.run("rev-parse", "--short", "HEAD")} + working tree')
            print(f'{sum(bool(p) for p in percentages.values())}/{len(percentages)} changed cases · '
                  f'{current["rss_mib"] - baseline["rss_mib"]:+.1f} MiB peak RSS · {output / "contact-sheet.html"}')
        return failures(current, baseline, args.max_rss_mib, args.max_diff_percent, percentages, smoke=args.smoke)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f'screens: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
