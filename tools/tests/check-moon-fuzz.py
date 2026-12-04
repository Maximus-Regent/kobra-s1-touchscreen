#!/usr/bin/env python3
"""Drive App and the real Moon workers with seeded HTTP and WebSocket inputs."""

import argparse
from collections import deque
import io
import json
import os
from pathlib import Path
import queue
import random
import socket
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from host_app import host_lvgl, stage_app


ROOT = Path(__file__).resolve().parents[2]
FILE = 'قطعة 🐙.gcode'
RUNOUT = 'Filament runout on slot 2'
BAD_FILENAMES = ('/absolute.gcode', 'folder/../outside.gcode', 'x' * 256 + '.gcode', ['bad'])
VALUES = (None, True, [], {}, [None, -1, {'bad': []}], {'invalid': True}, '\ud800\0',
          float('nan'), float('inf'), -float('inf'), -1e308, 1e308, '1e900')


def no_network(event, _args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto', 'socket.gethostbyname'):
        raise AssertionError(f'Unexpected network access: {event}')


class Fixture:
    def __init__(self, source, work):
        os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                          KOBRA_ADAPTIVE_RAM='0', KOBRA_CACHE=str(work / 'thumbs'),
                          KOBRA_MOONRAKER='http://127.0.0.1:1')
        appdir = work / 'app'
        appdir.mkdir()
        stage_app(appdir, source)
        self.pointer = (0, 0, False)
        self.main, self.moon, self.lv = host_lvgl(appdir, lambda: self.pointer)
        from moonwire import PING, PONG, TEXT, WebSocket
        from ui_priority import Foreground
        import moon_payload

        self.payload = moon_payload
        self.PING, self.PONG, self.TEXT = PING, PONG, TEXT
        self.wires = queue.Queue()
        self.requests = deque()
        self.posts = []
        self.command_replies = deque()
        self.lamp = False
        self.light_read_error = False
        self.version_replies = {}
        self.version_reads = []
        self.pongs = set()
        self.auto_reply = True
        self.when = 10
        self.peer = None
        self.objects = {}
        self.failures = []
        threading.excepthook = lambda info: self.failures.append((info.thread.name, info.exc_value))
        self.status = {
            'print_stats': {'state': 'standby', 'filename': FILE, 'message': '', 'print_duration': 45,
                            'info': {'current_layer': 3, 'total_layer': 80}},
            'webhooks': {'state': 'ready', 'state_message': ''},
            'idle_timeout': {'state': 'Idle'}, 'heaters': {'available_heaters': ['extruder', 'heater_bed']},
            'extruder': {'temperature': 23.1, 'target': 0}, 'heater_bed': {'temperature': 24, 'target': 0},
            'fan': {'speed': .51}, 'gcode_move': {'speed_factor': 1}, 'toolhead': {'homed_axes': 'xyz'},
            'virtual_sdcard': {'progress': .42}, 'display_status': {'progress': .42},
            'mmu': {'action': 'Idle', 'gate': 1, 'num_gates': 4, 'gate_status': [1, 0, 1, 0],
                    'gate_color': ['e53935'] * 4, 'gate_material': ['PLA'] * 4, 'filament': 'Loaded',
                    'ttg_map': [0, 1, 2, 3], 'reason_for_pause': ''},
            'mmu_machine': {'unit_0': {'dryer_status': 'stop', 'dryer_remaining': 0}},
        }
        self.files = [{'path': FILE, 'modified': 1700000000, 'size': 125}]
        self.metadata = {'estimated_time': 200}
        self.history = []

        def connect(_base):
            sock, server = socket.socketpair()
            self.wires.put(WebSocket(server, client=False))
            return WebSocket(sock, client=True)

        def pointer(app):
            device = self.lv.evdev_create(self.lv.INDEV_TYPE.POINTER, None)
            device.set_display(app.disp)
            return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

        self.moon.WebSocket.connect = connect
        self.moon.urllib.request.urlopen = self.urlopen
        self.moon.Moon._read_net = lambda _client: None
        Foreground.set_nice = lambda *_: None
        self.main.App.create_pointer = pointer
        self.main.App.create_display_pipeline = lambda _: None
        self.app = self.main.App()
        self.client = self.app.moon
        self.ticks = time.monotonic()
        self.log = appdir / 'app.log'
        self.immediate = self.live = 0
        notify, live_notify = self.client.notify, self.client.live_notify

        def notify_wrapper():
            self.immediate += 1
            notify()

        def live_wrapper():
            self.live += 1
            live_notify()

        self.client.notify, self.client.live_notify = notify_wrapper, live_wrapper
        self.wait(lambda: self.fresh() and bool(self.objects) and self.client.files_ready)
        # Since #73 the refresh loop runs in the named 'moon-refresh' thread.
        self.workers = tuple(t for t in threading.enumerate() if t.name == 'moon-refresh' or any(
            f'({name})' in t.name for name in ('_subscribe', '_refresh_loop', '_meta_loop', '_job_loop')))
        assert len(self.workers) == 6, self.workers

    def urlopen(self, request, timeout):
        url = urlsplit(request.full_url)
        path = url.path
        if request.method != 'GET':
            self.posts.append((request.method, path))
            reply = self.command_replies.popleft() if self.command_replies else {'result': 'ok'}
            if callable(reply):
                reply = reply(timeout)
            return io.BytesIO(reply if isinstance(reply, bytes) else json.dumps(reply).encode())
        if path in self.version_replies:
            self.version_reads.append((path, timeout))
            return io.BytesIO(self.version_replies[path])
        if path == '/printer/objects/query':
            result = {'status': self.status}
        elif path == '/server/files/list':
            result = self.files
        elif path == '/server/files/metadata':
            filename, = parse_qs(url.query)['filename']
            if self.payload.path(filename) is None:
                self.failures.append(('invalid metadata request', filename))
            result = self.metadata() if callable(self.metadata) else self.metadata
        elif path == '/server/history/list':
            result = {'jobs': self.history}
        elif path == '/machine/device_power/devices':
            if self.light_read_error:
                raise TimeoutError('synthetic light read timeout')
            result = {'devices': [{'device': 'chamber_light', 'status': 'on' if self.lamp else 'off'}]}
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps({'result': result}).encode())

    def fresh(self):
        return self.client.state.get('online') and not self.client.state.get('stale')

    def snapshot(self, request, when=None):
        self.objects = request['params']['objects']
        state = {name: {key: self.status[name][key] for key in fields if key in self.status[name]}
                 for name, fields in self.objects.items() if name in self.status}
        self.peer.send_json({'id': request['id'], 'result': {'status': state,
                                                            'eventtime': self.when if when is None else when}})

    def resume_snapshots(self):
        self.auto_reply = True
        while self.requests:
            self.snapshot(self.requests.popleft())

    def pump(self):
        assert not self.failures, self.failures
        if self.peer is None:
            try:
                self.peer = self.wires.get_nowait()
            except queue.Empty:
                pass
        if self.peer is not None:
            while True:
                try:
                    frame = self.peer.receive(0)
                except OSError:
                    self.disconnect()
                    break
                if frame is None:
                    break
                opcode, data = frame
                if opcode == self.TEXT:
                    request = json.loads(data)
                    assert request['method'] == 'printer.objects.subscribe', request
                    if self.auto_reply:
                        self.snapshot(request)
                    else:
                        self.requests.append(request)
                elif opcode == self.PONG:
                    self.pongs.add(data)
        now = time.monotonic()
        ticks = int((now - self.ticks) * 1000)
        self.lv.tick_inc(ticks)
        self.ticks += ticks / 1000
        self.app.handle_wake()
        self.lv.timer_handler()

    def wait(self, condition, timeout=5):
        end = time.monotonic() + timeout
        while True:
            self.pump()
            if condition():
                return
            assert time.monotonic() < end, (self.client.state, self.app.view, self.posts, self.failures)
            time.sleep(.004)

    def drain(self):
        token = f'a{self.when}-{len(self.pongs)}'.encode()
        self.peer.send(self.PING, token)
        self.wait(lambda: token in self.pongs)

    def delta(self, patch, when=None):
        if when is None:
            self.when += 1
            when = self.when
        return {'method': 'notify_status_update', 'params': [patch, when]}

    def publish(self, patch):
        self.peer.send_json(self.delta(patch))
        self.drain()

    def change(self, **objects):
        for name, value in objects.items():
            self.status[name].update(value)
        self.publish(objects)

    def touch(self, x, y, seconds):
        self.pointer = x, y, True
        end = time.monotonic() + seconds
        self.wait(lambda: time.monotonic() >= end)
        self.pointer = x, y, False
        end = time.monotonic() + .2
        self.wait(lambda: time.monotonic() >= end)

    def disconnect(self):
        self.peer.close()
        self.peer = None

    def labels(self, node=None):
        node = self.app.scr if node is None else node
        if not node.has_flag(self.lv.OBJ_FLAG.HIDDEN):
            if isinstance(node, self.lv.label):
                yield node.get_text()
            for i in range(node.get_child_count()):
                yield from self.labels(node.get_child(i))


def frames(f):
    newer = f.delta({'extruder': {'temperature': 152.4}})
    older = f.delta({'extruder': {'temperature': 31.5}}, f.when - 1)
    encoded = json.dumps(newer).encode()
    assert 2 < len(encoded) < 126
    # Split a TCP header and fragment a text message across websocket frames.
    # The last chunk coalesces the continuation, an older message and a duplicate.
    left, right = encoded[:17], encoded[17:]
    f.peer.sock.sendall(b'\x01')
    f.pump()
    f.peer.sock.sendall(bytes([len(left)]) + left)
    f.pump()
    wire = bytes([0x80, len(right)]) + right
    for event in (older, newer):
        body = json.dumps(event).encode()
        wire += bytes([0x81, len(body)]) + body
    live_before = f.live
    f.peer.sock.sendall(wire)
    f.drain()
    assert f.client.state['extruder']['temperature'] == 152.4
    assert f.live == live_before + 1, f.live
    f.publish({'extruder': {'temperature': 152.41}})
    assert f.live == live_before + 1, 'sub-display jitter woke LVGL'
    assert f.client.state['extruder']['temperature'] == 152.41
    for stamp in (None, float('nan'), float('inf'), [], -float('inf')):
        f.peer.send_json({'method': 'notify_status_update', 'params': [{'extruder': {'temperature': 15}}, stamp]})
    f.drain()
    assert f.client.state['extruder']['temperature'] == 152.41


def telemetry(f, seed, cases):
    f.change(print_stats={'state': 'printing'})
    f.wait(lambda: f.app.view[0] == 'print' and 'fan' in f.objects)
    f.publish({'extruder': {'temperature': -1e308, 'target': 1e308},
               'virtual_sdcard': {'progress': 1e308}, 'gcode_move': {'speed_factor': 1e308}})
    assert f.app.heater('extruder') == (0, 350)
    assert f.app.progress() == 1
    assert f.client.state['gcode_move']['speed_factor'] == 5
    f.wait(lambda: '500%' in f.labels())
    f.publish({'virtual_sdcard': {'progress': -1}, 'display_status': {'progress': -1}})
    assert f.app.progress() == 0
    seq = f.app.print_seq
    for invalid in (None, {}, ['complete'], 'future_print_state'):
        f.publish({'print_stats': {'state': invalid}})
        f.wait(lambda: f.client.state.get('stale') and 'Retrying…' in f.labels())
        assert f.app.print_seq == seq and not f.posts
        f.publish({'print_stats': {'state': 'printing'}})
        assert f.fresh()
    rng = random.Random(seed)
    fields = [(name, key) for name, values in f.objects.items() for key in values
              if name in f.status and key in f.status[name]]
    for index in range(cases):
        obj, key = fields[index % len(fields)]
        bad = VALUES[index % len(VALUES)] if index < len(VALUES) else rng.choice(VALUES)
        patch = {obj: bad if index % 7 == 0 else {key: bad}}
        f.publish(patch)
        assert 0 <= f.app.progress() <= 1 and len(f.app.gates()) <= 16, patch
        assert all(0 <= value <= 350 for value in f.app.heater('extruder')), patch
        assert not f.posts, patch
        f.publish({obj: f.status[obj]})
    # The firmware error screen classifies a real message. Non-text messages use the fallback.
    f.change(webhooks={'state': 'shutdown', 'state_message': ['invalid']})
    f.wait(lambda: f.app.view[0] == 'error')
    assert f.app.err_msg() == 'The printer firmware stopped.'
    f.change(webhooks={'state_message': 'Move out of range'})
    assert f.main.error_copy(f.app.err_msg(), '', '', jog=True)[0] == 'That move would go past the printer’s limits'
    assert not f.posts
    f.change(webhooks={'state': 'ready', 'state_message': ''}, print_stats={'state': 'standby'})
    f.wait(lambda: f.app.view[0] == 'done')
    f.app._dismiss_done()
    f.app.nav('home')
    f.wait(lambda: f.app.view[0] == 'browse')


def catalog(f):
    long_name = 'مرحبا/' + '🚀' * 55 + '.gcode'
    f.files = [{'path': f'folder/part-{i:05}.gcode', 'modified': i, 'size': i} for i in range(10_000)]
    f.files.extend([{'path': FILE, 'modified': 1700000001, 'size': 250},
                    {'path': FILE, 'modified': 0, 'size': 1}, {'path': long_name},
                    {'path': 'x' * 9000}, {'path': '../other.gcode'}, {'path': '/absolute.gcode'},
                    {'path': '\ud800\0.gcode'}, {'path': ['bad']}, None])
    f.history = [None, {}, {'filename': '../bad'}, {'filename': FILE}]
    f.metadata = {'estimated_time': float('nan'), 'filament_weight_total': 1e308, 'layer_count': [],
                  'filament_type': 'PLA;' * 80_000, 'referenced_tools': [None, -1, 0, 0, {}, 1e308],
                  'thumbnails': [None, {'width': 128, 'height': 128, 'relative_path': '../ignore.png'}] * 5000}
    notice = {'method': 'notify_filelist_changed', 'params': [{'action': 'modify_file',
              'item': {'root': 'gcodes', 'path': {'bad': []}}, 'source_item': [1]}]}
    f.peer.send_json(notice)
    f.wait(lambda: len(f.client.files) == 10_002 and f.client.history == [{'filename': FILE, 'exists': True}])
    assert len({item['path'] for item in f.client.files}) == 10_002
    assert long_name in f.client._by_path and f.client._by_path[FILE]['size'] == 250
    # An old cached estimate belongs to the old file revision.
    updated = f.client._by_path[FILE]
    f.wait(lambda: f.client.file_metadata(f.moon.file_revision(updated)) is not None)
    metadata = f.client.meta(FILE)
    assert metadata['time'] is None and metadata['weight'] == 100_000 and len(metadata['tools']) == 1
    assert not metadata.get('thumb')
    release_metadata = threading.Event()

    def oversized_metadata():
        assert release_metadata.wait(4)
        return {'filament_type': 'X' * (2 * 1024 * 1024)}

    f.metadata = oversized_metadata
    modified = {'path': FILE, 'root': 'gcodes', 'modified': 1700000010, 'size': 300}
    notice = {'method': 'notify_filelist_changed', 'params': [{'action': 'modify_file', 'item': modified}]}
    try:
        f.peer.send_json(notice)
        f.wait(lambda: f.client._by_path[FILE]['size'] == 300)
        f.client.meta(FILE)  # Queues the changed revision. The earlier values stay up until it loads.
    finally:
        release_metadata.set()
    f.wait(lambda: FILE in f.client._meta_fail)  # The oversized reply is refused, not stored.
    assert f.client._meta[FILE]['weight'] == 100_000
    f.metadata = {}
    f.files.append(modified)
    f.peer.send_json(notice)
    f.peer.send_json({'method': 'notify_filelist_changed', 'params': [{'action': 'modify_file',
                      'item': dict(modified, modified=1700000000, size=125)}]})
    f.peer.send_json({'method': 'notify_filelist_changed', 'params': [{'item': [1]}]})
    f.drain()
    assert f.client._by_path[FILE]['size'] == 300
    f.touch(50, 124, .065)
    f.wait(lambda: f.app.view == ('browse', 'filament') and 'mmu_machine' in f.objects)
    f.publish({'mmu_machine': {'unit_0': {'dryer_status': {}, 'dryer_temp': 'NaN',
                                        'dryer_target_temp': -1000, 'dryer_remaining': 1e308}}})
    assert f.app.dryer() == {'on': False, 'temp': 0, 'target': 0, 'left': 2678400}
    f.publish({'mmu_machine': {'unit_0': ['wrong']}})
    assert f.app.dryer() == {'on': False, 'temp': 0, 'target': 0, 'left': 0}
    f.touch(50, 204, .065)
    f.wait(lambda: f.app.view == ('browse', 'files'))
    assert not f.posts


def replies_and_guards(f):
    f.change(print_stats={'state': 'paused', 'message': RUNOUT}, mmu={'reason_for_pause': RUNOUT})
    f.wait(lambda: f.app.view[0] == 'print' and any('Slot 2 ran out of filament.' in s for s in f.labels()))
    assert any('Resume anyway' in s for s in f.labels()), tuple(f.labels())
    f.touch(136, 428, .12)
    assert not f.posts
    f.publish({'mmu': {'reason_for_pause': {'unexpected': True}}})
    f.wait(lambda: 'Retrying…' in f.labels())
    labels = tuple(f.labels())
    assert any('waiting for status' in s for s in labels), labels
    assert not any('Resume anyway' in s for s in labels), labels
    f.touch(136, 428, 1.12)
    assert not f.posts and f.client.command('resume') is None
    f.publish({'mmu': {'reason_for_pause': RUNOUT}})
    f.change(mmu={'action': 'Loading'})
    f.wait(lambda: any('Filament moving' in s for s in f.labels()))
    f.touch(136, 428, 1.1)
    assert not f.posts
    f.change(mmu={'action': 'Idle'})
    f.wait(lambda: any('Slot 2 ran out of filament.' in s for s in f.labels()))
    started, disconnect = threading.Event(), threading.Event()

    def timeout_reply(_timeout):
        started.set()
        assert disconnect.wait(4), 'no reconnect while command was outstanding'
        raise TimeoutError('synthetic command timeout')

    f.command_replies.append(timeout_reply)
    f.touch(136, 428, 1.2)
    f.wait(started.is_set)
    assert f.posts == [('POST', '/printer/print/resume')]
    f.auto_reply = False
    f.disconnect()
    f.wait(lambda: f.client.state.get('stale') and 'Retrying…' in f.labels())
    f.resume_snapshots()
    f.wait(f.fresh)
    assert not f.client.command('resume').finished
    disconnect.set()
    f.wait(lambda: f.fresh() and f.client.notice and f.client.notice[5] == 'Resume · no reply')
    assert f.posts == [('POST', '/printer/print/resume')], f.posts
    f.change(print_stats={'state': 'printing', 'message': ''}, mmu={'reason_for_pause': ''})
    for raw in (b'{', b'null', b'[]', b'{"result": null}', b'{"result": true}',
                b'{"result": "ok", "error": {"message": "no answer from the printer"}}'):
        f.command_replies.append(raw)
        command = f.client.send('pause', what='Pause')  # Deliberate actions exercise the job worker.
        f.wait(lambda: command.finished)
        assert command.failed, raw
    assert [path for _, path in f.posts].count('/printer/print/pause') == 6, f.posts
    assert f.client.command('pause') is None


def malformed_paused(f):
    """Unreadable paused status is shown as unknown: Resume is locked and nothing is sent."""
    sent = list(f.posts)
    f.client.notice = None  # The earlier failed Pause commands can leave a modal error card up.
    f.app.hide_toast(immediate=True)
    f.wait(lambda: not f.app.modal_open())
    f.change(print_stats={'state': 'paused', 'message': 'Paused by you'}, mmu={'reason_for_pause': ''})
    f.wait(lambda: f.app.view[0] == 'print' and 'Resume' in f.labels() and f.fresh())
    assert not any('waiting for status' in s for s in f.labels()), tuple(f.labels())
    unreadable = {'unexpected': True}, ['x'], 7
    cases = ((('print_stats', 'message'), (*unreadable, 'x' * 5000)),
             (('mmu', 'reason_for_pause'), (*unreadable, 'x' * 5000)),
             (('mmu', 'action'), unreadable))
    for (obj, key), values in cases:
        good = f.status[obj][key]
        for bad in values:
            f.publish({obj: {key: bad}})
            f.wait(lambda: f.client.state.get('stale') and 'Retrying…' in f.labels())
            labels = tuple(f.labels())
            assert 'Resume' in labels and any('waiting for status' in s for s in labels), (obj, key, labels)
            assert not f.client.resume_allowed(f.client.state)
            f.touch(136, 428, .12)
            f.touch(136, 428, 1.12)
            assert list(f.posts) == sent and f.client.command('resume') is None, (obj, key, f.posts)
            f.publish({obj: {key: good}})
            f.wait(lambda: f.fresh() and not any('waiting for status' in s for s in f.labels()))
    assert f.client.resume_allowed(f.client.state)
    f.change(print_stats={'state': 'printing', 'message': ''})


def malformed_filename(f):
    sent = list(f.posts)
    for state in ('printing', 'paused'):
        for bad in BAD_FILENAMES:
            f.change(print_stats={'state': state, 'filename': bad})
            assert f.fresh() and f.client.state['print_stats']['filename'] == ''
            assert f.app.cur_file() == ''
            assert f.client.resume_allowed(f.client.state) == (state == 'paused')
    assert not any('waiting for status' in label for label in f.labels())
    f.change(print_stats={'state': 'complete'})
    f.wait(lambda: f.app.view[0] == 'done')
    assert f.app.last_print['file'] == ''
    # The reconnect above can finish before its queued file-list read.
    f.wait(lambda: 'Original file unavailable' in f.labels())
    assert f.main.rerun_state(f.client, False) == 'missing'
    labels = tuple(f.labels())
    assert 'Original file unavailable' in labels and 'Print again' in labels, labels
    f.touch(204, 428, .12)
    assert f.app.view[0] == 'done'
    assert f.posts == sent


def filename_flips(f):
    warning = 'Slot 2 · still empty'
    resume = 'POST', '/printer/print/resume'
    sent = list(f.posts)
    f.change(print_stats={'state': 'paused', 'filename': FILE, 'message': RUNOUT},
             mmu={'reason_for_pause': RUNOUT})
    f.wait(lambda: 'Resume anyway' in f.labels())
    seq = f.app.print_seq
    f.touch(136, 428, .12)
    assert f.posts == sent
    # replies_and_guards exercises the timed hold. Start here at its confirmed action.
    token = f.client.runout_token
    assert token is not None
    f.app.act('resume', what='Resume', runout_hold=token)
    f.wait(lambda: len(f.posts) > len(sent))
    assert f.posts == sent + [resume], f.posts
    # The hold completes while the first printing reply has no filename.
    f.change(print_stats={'state': 'printing', 'filename': '', 'message': ''},
             mmu={'reason_for_pause': ''})
    f.wait(lambda: f.app.pending is None)
    assert f.app.print_seq == seq and f.app.resume_warning is not None
    for name in (FILE, BAD_FILENAMES[0], FILE, '', FILE):
        f.change(print_stats={'filename': name})
        assert f.fresh() and f.app.print_seq == seq
        assert f.app.resume_warning is not None
    f.wait(lambda: warning in f.labels())

    f.change(print_stats={'state': 'paused', 'filename': BAD_FILENAMES[0], 'message': RUNOUT},
             mmu={'reason_for_pause': RUNOUT, 'action': 'Loading'})
    f.wait(lambda: warning in f.labels() and 'filament moving' in f.labels())
    assert not f.client.resume_allowed(f.client.state) and f.client.runout_token is not None
    assert not f.client.resume_allowed(f.client.state, runout_hold=f.client.runout_token)
    f.touch(136, 428, 1.15)
    assert f.posts == sent + [resume] and f.app.print_seq == seq
    f.change(print_stats={'filename': FILE, 'state': 'complete', 'message': ''},
             mmu={'reason_for_pause': '', 'action': 'Idle'})
    f.wait(lambda: f.app.view[0] == 'done')
    f.change(print_stats={'state': 'printing', 'filename': FILE})
    f.wait(lambda: f.app.view[0] == 'print')
    assert f.app.print_seq == seq + 1 and f.app.resume_warning is None
    assert warning not in f.labels()


def light_timeout_after_change(f):
    f.wait(lambda: f.client.light is False)
    f.light_read_error = True
    started, release = threading.Event(), threading.Event()

    def switch_on(_timeout):
        started.set()
        assert release.wait(5), 'no queued light follow-up'
        f.lamp = True
        return {'result': 'ok'}

    def switch_off(_timeout):
        f.lamp = False
        raise TimeoutError('synthetic timeout after switching the light off')

    sent = list(f.posts)
    f.command_replies.extend((switch_on, switch_off))
    first = f.client.send('light', on=True, what='Light')
    try:
        f.wait(started.is_set)
        final = f.client.send('light', on=False, what='Light')
    finally:
        release.set()
    f.wait(lambda: final.finished and f.client._light_preview is None)
    assert first.result is True and final.failed and final.result is None
    assert f.posts == sent + [('POST', '/machine/device_power/device')] * 2
    assert f.client.notice[5] == 'Light · no reply'
    assert f.client.light_status(time.monotonic()) == (f.lamp, False)
    f.light_read_error = False


def missing_filament_readback(f):
    f.change(print_stats={'state': 'paused', 'message': RUNOUT},
             mmu={'reason_for_pause': RUNOUT, 'gate_status': [1, 1, 1, 0], 'filament': 'Unloaded'})
    assert not f.client.resume_allowed(f.client.state)
    sent = list(f.posts)
    # The command query has a valid gate, but the requested filament field is absent.
    filament = f.status['mmu'].pop('filament')
    try:
        command = f.client.send('filament', gate=1, cool=False, recovering=True, what='Load')
        f.wait(lambda: command.finished)
    finally:
        f.status['mmu']['filament'] = filament
    assert command.failed and 'Invalid filament readback' in f.client.notice[0]
    assert f.posts == sent + [('POST', '/printer/gcode/script')]
    assert not f.client.resume_allowed(f.client.state)


def invalid_metadata_path(f):
    path = 'missing-metadata.gcode'
    f.metadata = []
    f.client.meta(path)
    f.wait(lambda: path in f.client._meta_fail)
    unavailable = f.client.meta(path)
    assert unavailable['failed']
    for bad in BAD_FILENAMES:
        assert f.client.meta(bad) == unavailable
    assert f.client.meta('') == {}


def malformed_versions(f):
    f.client.notice = None
    info, update = '/printer/info', '/machine/update/status'
    depth = 16384
    nested = b'[' * depth + b']' * depth
    for unreadable in (b'{', nested):
        f.version_replies = {info: unreadable, update: unreadable}
        f.version_reads.clear()
        command = f.client.send('versions')
        f.wait(lambda: command.finished)
        assert not command.failed and f.client.notice is None
        assert f.client.versions_checked and f.client.versions == ('', '')
        assert f.version_reads == [(info, 2), (update, 2)]
    f.version_replies[update] = b'{"result":{"version_info":{"rinkhals":{"version":" v2026.12 "}}}}'
    command = f.client.send('versions')
    f.wait(lambda: command.finished)
    assert not command.failed and f.client.notice is None
    assert f.client.versions == ('', 'v2026.12')
    assert f.version_reads == [(info, 2), (update, 2)] * 2


def field_validation(f):
    """Every subscribed field has a validator, and valid data passes through unchanged."""
    payload, moon = f.payload, f.moon
    states = ({}, {'print_stats': {'state': 'printing'}},
              {'heaters': {'available_heaters': ['extruder', 'heater_bed', 'heater_generic chamber']}})
    for view in (*moon.VIEW_FIELDS, 'offline', 'done', 'error', 'unknown'):
        for state in states:
            objects = moon._subscription(view, state)
            for obj, fields in objects.items():
                for field in fields:
                    payload.status_field(obj, field, None)  # A missing validator raises KeyError.
            merged = moon._merge_status({'online': True}, f.status, objects)
            for obj, fields in objects.items():
                for field in fields:
                    if obj in f.status and field in f.status[obj]:
                        want = f.status[obj][field]
                        if (obj, field) == ('mmu_machine', 'unit_0'):
                            assert all(merged[obj][field][k] == v for k, v in want.items()), merged[obj]
                        else:
                            assert merged[obj][field] == want, (view, obj, field, merged[obj][field], want)


def reconnect_and_wire_errors(f):
    # A malformed document (including parser recursion failure) makes current readings stale.
    for raw in (b'{"broken":', b'[' * 16384 + b']' * 16384):
        f.auto_reply = False
        f.peer.send(f.TEXT, raw)
        f.wait(lambda: f.client.state.get('stale'))
        f.resume_snapshots()
        f.wait(lambda: f.fresh() and f.peer is not None)
    # A snapshot must not replace the fresh state with an older subscription response.
    f.auto_reply = False
    f.client.set_view('filament')
    f.wait(lambda: bool(f.requests))
    request = f.requests.popleft()
    f.snapshot(request, f.when - 2)
    f.wait(lambda: f.client.state.get('stale'))
    f.resume_snapshots()
    f.wait(f.fresh)
    assert len(f.posts) == 7


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=ROOT / 'app')
    parser.add_argument('--seed', type=int, default=7199)
    parser.add_argument('--cases', type=int, default=48)
    args = parser.parse_args()
    sys.addaudithook(no_network)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='moon-fuzz-') as tmp:
        f = Fixture(args.app.resolve(), Path(tmp))
        try:
            frames(f)
            telemetry(f, args.seed, args.cases)
            catalog(f)
            replies_and_guards(f)
            malformed_paused(f)
            field_validation(f)
            reconnect_and_wire_errors(f)
            malformed_filename(f)
            invalid_metadata_path(f)
            malformed_versions(f)
            filename_flips(f)
            light_timeout_after_change(f)
            missing_filament_readback(f)
            assert not f.failures and all(thread.is_alive() for thread in f.workers), f.failures
        finally:
            log = f.log.read_text()
            if 'Traceback (most recent call last)' in log:
                print(log)
        assert 'Traceback (most recent call last)' not in log
    print(f'PASS seed={args.seed} cases={args.cases} files=10002 workers={len(f.workers)} '
          f'notify={f.immediate} live_notify={f.live} resume=0/1/0 elapsed={time.monotonic() - start:.1f}s')


if __name__ == '__main__':
    main()
