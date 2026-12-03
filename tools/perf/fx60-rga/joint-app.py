"""Instrument the staged L8 app without changing either measured pager."""
import json
import os
from pathlib import Path
import signal
import struct
import sys
import threading
import time


sys.path.insert(0, os.getcwd())
import main
import kms_display as kms
from instant_nav import RailSnapshots

if hasattr(main, 'UiPriority'):
    class BenchmarkPriority(main.UiPriority):
        def __init__(self):
            super().__init__(boost=False)
            self.base = 0

    main.UiPriority = BenchmarkPriority

try:
    from ui_transition import FrameProducer, STEPS
except ImportError:
    FrameProducer = None
    STEPS = {'slide': 22, 'fade': 17}


trace = Path(sys.argv[1]).open('w', buffering=1)
trace_lock = threading.Lock()
effect = sys.argv[2]
engine = sys.argv[3]
expected = STEPS.get(effect, 0)
tabs = {('browse', tab) for tab in ('home', 'files')}
active = None
serial = 0
tagged = {}
cut_pages = {}
queue, drain, submit = kms.Display.queue, kms.Display.drain_events, kms.Scanout.submit
submit_page = kms.Scanout._submit
present_snapshot, start = kms.Scanout.present_snapshot, RailSnapshots.start
activate = RailSnapshots.activate
candidate_snapshot = RailSnapshots.candidate
pager_start = kms.Scanout.start_transition
complete_flip = kms.Scanout._complete
if FrameProducer is not None:
    producer_init, next_frame = FrameProducer.__init__, FrameProducer.next_frame
last_sequence = None


def emit(kind, **values):
    with trace_lock:
        print(json.dumps(dict(event=kind, ns=time.monotonic_ns(), **values)), file=trace)


class EventSource:
    # Only kms_display uses this proxy. The event parser and reads stay intact.
    def __getattr__(self, name):
        return getattr(os, name)

    def read(self, fd, count):
        global last_sequence
        data = os.read(fd, count)
        pos = 0
        while pos + 8 <= len(data):
            event, size = struct.unpack_from('=II', data, pos)
            if size < 8 or pos + size > len(data):
                break
            if event == 2 and size >= 32:
                last_sequence, = struct.unpack_from('=I', data, pos + 24)
                break
            pos += size
        return data


def recorded_start(self, previous, entry):
    global active, serial
    if engine == 'cut':
        return start(self, previous, entry)
    tracked = (self.transition is None and not self.backend.busy and previous.key in tabs and entry.screen.key in tabs)
    if not tracked:
        return start(self, previous, entry)
    if (self.effect != effect or (engine != 'serial' and self.neon is None) or
            (engine == 'serial' and self.compose is None)):
        raise RuntimeError(f'Requested {engine} {effect} was unavailable')
    begin, cpu = time.monotonic_ns(), time.thread_time_ns()
    serial += 1
    active = dict(run=serial, tab=entry.screen.key[1], begin_ns=begin, thread_cpu_start=cpu,
                  slots=expected, submitted=0, frames=[], phases={})
    accepted = start(self, previous, entry)
    if accepted:
        phase = active['phases']
        prepared_ns = phase.get('pager_enter_ns', time.monotonic_ns())
        emit('start', run=serial, tab=active['tab'], begin_ns=begin, prep_ns=prepared_ns - begin)
    else:
        tagged.clear()
        active = None
    return accepted


def recorded_pager_start(self, producer, on_finished, **settings):
    if active is not None:
        active['pager'] = self
        active['phases'].update(pager_enter_ns=time.monotonic_ns(), initially_pending=self._pending is not None,
                                initially_prepared=self._prepared is not None)
    result = pager_start(self, producer, on_finished, **settings)
    if active is not None:
        active['phases']['pager_return_ns'] = time.monotonic_ns()
    return result


def recorded_activate(self, screen, *args):
    if active is not None:
        active['phases'].setdefault('activate_enter_ns', time.monotonic_ns())
    return activate(self, screen, *args)


def recorded_candidate(self, previous, screen, parts_changed, stamp):
    entry = candidate_snapshot(self, previous, screen, parts_changed, stamp)
    if entry is not None:
        return entry
    app = parts_changed.__self__
    key = screen.key if screen is not None else app.rail_target
    if key not in tabs or previous is None or previous.key not in tabs:
        return None
    cached = self.entries.get(key)
    moon = app.moon
    last = getattr(screen, 'last_parts', None)
    invalid = []
    if last is not None and hasattr(app, 'files_thumbs'):
        live = (app._state, app.frame_pending, moon.files_ver, moon.meta_ver, moon.net,
                moon.busy.get('filament'), moon.busy.get('move'), moon.busy.get('dryer'))
        invalid = [i for i, (a, b) in enumerate(zip(last, live)) if a is not b and (i in (0, 4) or a != b)]
        if getattr(screen, 'files_ready', app.files_thumbs.ready) is not app.files_thumbs.ready:
            invalid.append('files_ready')
        if getattr(screen, 'files_read_ahead', app.files_thumbs.allow_read_ahead) != app.files_thumbs.allow_read_ahead:
            invalid.append('files_read_ahead')
    app.missed_view = key
    emit('cache-miss', tab=key[1], dirty=getattr(cached, 'dirty', None),
         revision=(getattr(cached, 'revision', None), getattr(screen, 'snapshot_revision', None)),
         same_screen=cached is not None and cached.screen is screen,
         stamp=(getattr(cached, 'stamp', None), stamp(screen) if screen is not None else None),
         parts_changed=screen is not None and parts_changed(screen), changed_parts=invalid,
         pager_busy=self.backend is not None and self.backend.busy,
         target_busy=screen is not None and hasattr(self, 'view_busy') and self.view_busy(screen))
    return None


def recorded_init(self, *args, **kwargs):
    if active is not None:
        active['phases']['producer_init_enter_ns'] = time.monotonic_ns()
    producer_init(self, *args, **kwargs)
    if active is not None:
        active['phases']['producer_init_return_ns'] = time.monotonic_ns()


def recorded_frame(self, t):
    first = active is not None and 'first_next_enter_ns' not in active['phases']
    if active is not None:
        active['offered_slot'] = round(t * self.slots)
    if first:
        active['phases']['first_next_enter_ns'] = time.monotonic_ns()
        cpu = time.thread_time_ns()
    page = next_frame(self, t)
    if first:
        active['phases']['first_next_return_ns'] = time.monotonic_ns()
        active['phases']['first_next_cpu_ns'] = time.thread_time_ns() - cpu
    return page


def recorded_submit(self, page, *, wait=True, shadow_current=False):
    if active is not None:
        transition = self._transition
        slot = active.get('offered_slot', active['submitted'] + 1)
        final = shadow_current or (transition is not None and slot == transition.slots)
        if final:
            slot = expected
        tagged[page.fb_id] = (active['run'], slot, final)
        active['submitted'] = slot
    return submit(self, page, wait=wait, shadow_current=shadow_current)


def recorded_snapshot(self, snapshot):
    if active is not None and not self.busy:
        tagged[snapshot.page.fb_id] = (active['run'], expected, True)
    return present_snapshot(self, snapshot)


def recorded_page_submit(self, page):
    target = getattr(self, 'joint_cut_target', None)
    if target is not None:
        cut_pages[page.fb_id] = target
        self.joint_cut_target = None
    return submit_page(self, page)


def recorded_queue(self, fb_id):
    issued = time.monotonic_ns()
    queue(self, fb_id)
    tag = tagged.pop(fb_id, None)
    self.joint_pending = (tag, fb_id, issued)
    self.joint_cut_pending = cut_pages.pop(fb_id, None)
    if tag is not None and tag[1] == 1:
        active['phases']['first_queue_return_ns'] = time.monotonic_ns()


def recorded_drain(self):
    global last_sequence
    last_sequence = None
    timestamp = drain(self)
    if timestamp is None:
        return None
    tag, fb_id, queued = self.joint_pending
    self.joint_presented = fb_id, last_sequence, timestamp
    if self.joint_cut_pending is not None:
        scanned = self.read_crtc(self.original.crtc_id).buffer_id
        if scanned != fb_id or last_sequence is None:
            raise RuntimeError(f'Cut framebuffer {fb_id} was not confirmed by the CRTC')
        emit('cut-presented', tab=self.joint_cut_pending, fb=fb_id, sequence=last_sequence, frame_ns=timestamp)
        self.joint_cut_pending = None
    if tag is None:
        return timestamp
    run, slot, final = tag
    if active is None or run != active['run'] or last_sequence is None:
        raise RuntimeError('DRM completion did not match the instrumented transition')
    seen = time.monotonic_ns()
    row = dict(slot=slot, fb=fb_id, sequence=last_sequence, timestamp_ns=timestamp, queued_ns=queued, seen_ns=seen)
    active['frames'].append(row)
    if len(active['frames']) == 1:
        active['phases'].update(first_flip_ns=timestamp, first_seen_ns=seen)
        emit('first', run=run, tab=active['tab'], frame=row)
    if final:
        scanned = self.read_crtc(self.original.crtc_id).buffer_id
        if scanned != fb_id:
            raise RuntimeError(f'Expected framebuffer {fb_id}, DRM scanned {scanned}')
        pager = active.get('pager')
        transition = None if pager is None else pager._transition
        active['watchdog'] = getattr(transition, 'first_timed_out', False)
        active['paced'] = bool(transition is not None and getattr(transition.producer, 'pace_late_slots', False))
        active['endpoint_seen'] = True
    return timestamp


def recorded_complete(self, *args, **kwargs):
    global active
    run = active if active is not None and active.get('endpoint_seen') else None
    if run is not None:
        start_cpu = time.thread_time_ns()
    result = complete_flip(self, *args, **kwargs)
    if run is not None:
        end_cpu = time.thread_time_ns()
        run['phases']['endpoint_callback_cpu_ns'] = end_cpu - start_cpu
        emit('complete', run=run['run'], tab=run['tab'], begin_ns=run['begin_ns'],
             cpu_ns=end_cpu - run['thread_cpu_start'], frames=run['frames'], planned=expected,
             phases=run['phases'], watchdog=run['watchdog'], paced=run['paced'])
        tagged.clear()
        active = None
    return result


class PanelApp(main.App):
    ready = False
    snapshots_warm = False
    settled = 0
    next_fade_gate = 0.0
    missed_view = None

    def keep_stock_paused(self):
        pass

    def backlight(self, value):
        pass

    def reboot(self, *args, **kwargs):
        raise RuntimeError('Panel safety guard')

    to_stock = delete_file = reboot

    def startup_frame(self, event):
        result = super().startup_frame(event)
        if not self.ready and self.view == ('browse', 'home') and self.failed_view is None:
            scanout = self.display_pipeline.scanout if self.display_pipeline is not None else None
            if scanout is not None and len(scanout._pages) == 3 and scanout._front is not None:
                device = scanout._device
                fb, sequence, stamp = device.joint_presented
                observed = device.read_crtc(device.original.crtc_id).buffer_id
                if observed == fb == scanout._front.fb_id and sequence is not None:
                    self.ready = True
                    emit('ready', fb=fb, sequence=sequence, frame_ns=stamp,
                         nice=os.getpriority(os.PRIO_PROCESS, 0), pages=3)
        return result

    def start_contact(self, x, y, us):
        if self.ready:
            emit('contact', x=x, y=y, report_us=us)
        return super().start_contact(x, y, us)

    def nav(self, name, *, rail=False):
        if rail and self.ready:
            emit('nav', tab=name)
        return super().nav(name, rail=rail)

    def show_view(self, view):
        previous = self.view
        super().show_view(view)
        if self.ready and self.view != previous and self.view in tabs:
            emit('view', tab=self.view[1])

    def activate_view(self, screen):
        if self.missed_view == screen.key:
            scanout = self.display_pipeline.scanout
            if scanout is not None:
                # Tag the destination's LVGL submission, not an older flip
                # that might still be pending when the view changes.
                scanout.joint_cut_target = screen.key[1]
            self.missed_view = None
        return super().activate_view(screen)

    def next_update(self, now):
        deadline = super().next_update(now)
        self.check_snapshots(now)
        # Wake at the real snapshot idle deadline even when the fixture is
        # stable enough that no telemetry update arrives.
        waiting = not self.snapshots_warm or self.settled != serial or (effect == 'fade' and engine != 'cut')
        if waiting and active is None and not self.touching():
            return min(deadline, max(now + .10, self.last_touch + 2, self.next_fade_gate))
        return deadline

    def check_snapshots(self, now):
        snapshots = self.snapshots
        if self.ready and self.view in tabs and snapshots is not None:
            def ready(key):
                entry, screen = snapshots.entries.get(key), self.screens.get(key)
                if entry is None or screen is None or entry.screen is not screen:
                    return False
                if hasattr(snapshots, 'matches'):
                    return (snapshots.matches(entry, screen, self.snapshot_stamp(screen), snapshots.view_key(screen))
                            and not snapshots.view_busy(screen) and not self.parts_changed(screen))
                return (0, 0, 799, 479) not in entry.damage

            source = self.view[1]
            target = 'files' if source == 'home' else 'home'
            target_ready = ready(('browse', target))
            warm = target_ready and ready(self.view)
            if warm and not self.snapshots_warm and self.view == ('browse', 'home'):
                self.snapshots_warm = True
                emit('warm')
            if (active is None and
                    not self.touching() and snapshots.backend is not None and
                    not snapshots.backend.busy and now - self.last_touch >= 2):
                if warm and self.settled != serial:
                    self.settled = serial
                    emit('settled', run=serial)
                if (target_ready and effect in STEPS and now >= self.next_fade_gate
                        and not self.render_pending and not self.dimmed and not self._wake_pending
                        and self.current is self.screens.get(self.view)
                        and snapshots.backend is self.display_pipeline.scanout
                        and not getattr(snapshots, 'view_busy', lambda _screen: False)(self.current)
                        and self.toast_obj is None and not self.modal_open()
                        and self.pstate() in ('standby', 'complete')
                        and getattr(snapshots, 'allow_effect', lambda: True)()):
                    emit(f'{effect}-ready', source=source, tab=target)
                    self.next_fade_gate = now + .25


assert main.Moon.__module__ == 'moon' and os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199'
import moon
moon.GCODES = os.environ['FX60_FIXTURE_GCODES']
if effect == 'fade' and os.environ.get('FX60_PIN_RAIL_SUBSCRIPTION') == '1':
    # Static fixtures can still change the published state when the tab changes
    # its subscription. Keep the Files superset for both timed destinations.
    moon.VIEW_FIELDS['home'] = moon.VIEW_FIELDS['files']
    emit('fixture-rail-subscription', profile='files')
connect_websocket = moon.WebSocket.connect


def traced_connect(*args, **kwargs):
    try:
        websocket = connect_websocket(*args, **kwargs)
    except (OSError, ValueError) as error:
        emit('moon-websocket', connected=False, error=str(error)[:160])
        raise
    emit('moon-websocket', connected=True)
    return websocket


moon.WebSocket.connect = staticmethod(traced_connect)
kms.os = EventSource()
kms.Display.queue, kms.Display.drain_events = recorded_queue, recorded_drain
kms.Scanout.submit, kms.Scanout.present_snapshot = recorded_submit, recorded_snapshot
kms.Scanout._submit = recorded_page_submit
kms.Scanout.start_transition = recorded_pager_start
kms.Scanout._complete = recorded_complete
if FrameProducer is not None:
    FrameProducer.__init__, FrameProducer.next_frame = recorded_init, recorded_frame
RailSnapshots.start = recorded_start
RailSnapshots.activate = recorded_activate
RailSnapshots.candidate = recorded_candidate
signal.signal(signal.SIGTERM, main.stop_requested)
Path(os.environ.get('KOBRA_APP_PID_PATH', '/tmp/fx60-rga/app.pid')).write_text(str(os.getpid()))
try:
    PanelApp().run()
except Exception as error:
    emit('failure', detail=str(error))
    raise
