"""Record the real presentation path without logging on the input or DRM hot paths."""

from collections import deque
import json
import logging
import struct
import time

from instant_nav import RailSnapshots
import kms_display
from kms_display import SIZE, Scanout
from main import log
from panel_l8 import signature, spans


TEMPERATURE = spans(380, 20, 48, 25, 1)


def miss_reason(snapshots, source, screen, parts_changed, stamp):
    if source is None or source.key not in snapshots.keys:
        return 'source outside rail'
    if screen is None:
        return 'destination view not built'
    if snapshots.backend is None:
        return 'KMS snapshot backend unavailable'
    cached = snapshots.entries.get(screen.key)
    if cached is None:
        return 'destination snapshot absent'
    if snapshots.view_busy(screen):
        return 'destination active or busy'
    if cached.screen is not screen:
        return 'retained destination replaced'
    if cached.dirty:
        return 'destination snapshot dirty'
    if cached.revision != screen.snapshot_revision:
        return 'destination revision changed'
    if cached.stamp != stamp(screen):
        return 'destination snapshot stamp changed'
    if cached.view_key != snapshots.view_key(screen):
        return 'destination visual state changed'
    if parts_changed(screen):
        return 'destination has unprojected widget updates'
    return 'destination failed snapshot eligibility'


def install(app, path, *, live=False, cadence=False):
    events = deque(maxlen=256)
    current = requested = cut_target = None
    cut_pages = {}
    nav, show = app.nav, app.show_view
    candidate = RailSnapshots.candidate
    start = RailSnapshots.start
    complete, submit = Scanout._complete, Scanout._submit
    activate = app.activate_view
    queue = Scanout._queue
    times = {'show_cpu_ns': 0, 'show_wall_ns': 0}
    last_sequence = {}

    class AuditDeviceOS:
        def __getattr__(self, key):
            return getattr(device_os, key)

        def read(self, fd, count):
            data = device_os.read(fd, count)
            offset = 0
            while offset + 8 <= len(data):
                event, length = struct.unpack_from('=II', data, offset)
                if length < 8 or offset + length > len(data):
                    break
                if event == 2 and length >= 32:
                    last_sequence[fd], = struct.unpack_from('=I', data, offset + 24)
                    break
                offset += length
            return data

    device_os = kms_display.os

    class RailCommit(logging.Handler):
        def emit(self, record):
            if current is None:
                return
            if record.msg == 'rail nav tab=%s effect=%s reason=%s render_ms=%.2f':
                _, effect, reason, prep_ms = record.args
                current.update(committed_effect=effect, reason=reason, prep_ms=prep_ms)
            elif record.msg.startswith('rail prep tab='):
                fields = dict(word.split('=', 1) for word in record.getMessage().split()[2:])
                for key, value in fields.items():
                    if key.endswith('_ms'):
                        fields[key] = float(value)
                fields['tap_ns'] = int(fields['tap_ns'])
                current['prep'] = fields

    handler = RailCommit()
    if live:
        log.addHandler(handler)

    def audited_nav(tab, *, rail=False):
        nonlocal requested
        requested = ('browse', tab) if rail else None
        if cadence:
            times.update(show_cpu_ns=0, show_wall_ns=0)
        return nav(tab, rail=rail)

    def audited_show(view):
        nonlocal current, requested
        old = app.view
        if view != requested or view == old or old is None or old[0] != 'browse' or view[0] != 'browse':
            return show(view)
        row = dict(begin_ns=time.monotonic_ns(), source=old[1], tab=view[1], frames=[])
        if app.snapshots is None:
            row['reason'] = 'snapshots unavailable'
        elif app.toast_obj is not None or app.modal_open():
            row['reason'] = 'modal or toast open'
        elif app.pstate() not in ('standby', 'complete'):
            row['reason'] = 'printer state blocks cached rail'
        current = row
        cpu = time.thread_time_ns() if cadence else None
        try:
            result = show(view)
        finally:
            if cadence:
                times['show_wall_ns'] += time.monotonic_ns() - row['begin_ns']
                times['show_cpu_ns'] += time.thread_time_ns() - cpu
            current = None
        if app.view == view:
            if cadence:
                row.update(times)
            requested = None
            if live:
                row['temperature'] = app.st().get('extruder', {}).get('temperature')
                row['temperature_label'] = app.current.cache.get('tb_n')
            row.setdefault('reason', 'live destination draw')
            events.append(row)
        return result

    def audited_candidate(snapshots, source, screen, parts_changed, stamp):
        entry = candidate(snapshots, source, screen, parts_changed, stamp)
        if entry is None and current is not None:
            current['reason'] = miss_reason(snapshots, source, screen, parts_changed, stamp)
        return entry

    def audited_start(snapshots, source, entry):
        if current is None:
            return start(snapshots, source, entry)
        allowed = snapshots.allow_effect()
        result = start(snapshots, source, entry)
        if result:
            backend = snapshots.backend
            transitioning = getattr(backend, '_transition', None)
            if transitioning is not None and snapshots.pipelined_active:
                current['effect'] = snapshots.effect
                current['slots'] = transitioning.slots
                transitioning.rail_audit = current
            elif not allowed:
                current['reason'] = 'animation disabled by print policy'
            elif snapshots.effect == 'cut':
                current['reason'] = ('monotonic input unavailable' if not app.pointer.monotonic_reports
                                     else 'cut selected by configuration')
            elif snapshots.neon is None:
                current['reason'] = 'native animation unavailable'
            else:
                current['reason'] = 'transition preparation fell back to destination snapshot'
            if live and transitioning is None:
                page = getattr(entry.page, 'page', None)
                if page is not None and backend._pending is page:
                    cut_pages[page.fb_id] = current
        return result

    def audited_activate(screen):
        nonlocal cut_target
        if current is not None and screen.key == ('browse', current['tab']):
            cut_target = current
        return activate(screen)

    def audited_submit(scanout, page):
        nonlocal cut_target
        result = submit(scanout, page)
        if cut_target is not None:
            cut_pages[page.fb_id] = cut_target
            cut_target = None
        return result

    def audited_queue(scanout, page):
        begin = time.monotonic_ns()
        result = queue(scanout, page)
        scanout.rail_queue = begin, time.monotonic_ns()
        return result

    def audited_complete(scanout, timestamp):
        seen = time.monotonic_ns() if cadence else None
        transition = scanout._transition
        row = getattr(transition, 'rail_audit', None)
        animated = row is not None
        page = scanout._pending
        final = animated and page is transition.final_page
        if live and row is None and page is not None:
            row = cut_pages.pop(page.fb_id, None)
            final = row is not None
        if live and final:
            pixels = scanout._ffi.buffer(page.pixels, SIZE)
            row['endpoint_temperature_crc'] = signature(pixels, TEMPERATURE)
        if row is not None and page is not None:
            frame = dict(ns=timestamp, fb=page.fb_id, final=final)
            if cadence:
                queued, returned = getattr(scanout, 'rail_queue', (None, None))
                sequence = last_sequence.get(scanout._device.fd)
                frame.update(queue_ns=queued, queue_return_ns=returned, seen_ns=seen,
                             sequence=sequence,
                             queue_to_confirm_ms=(timestamp - queued) / 1e6 if queued is not None else None)
                if row['frames'] and sequence is not None and row['frames'][-1]['sequence'] is not None:
                    frame['gap_vblanks'] = (sequence - row['frames'][-1]['sequence']) & 0xffffffff
            row['frames'].append(frame)
        result = complete(scanout, timestamp)
        if animated and page is not None:
            if final and transition.first_timed_out:
                row['reason'] = 'first-submit watchdog presented endpoint'
            elif final and len(row['frames']) == 1:
                row['reason'] = 'transition presented endpoint only'
        return result

    app.nav, app.show_view = audited_nav, audited_show
    RailSnapshots.candidate = audited_candidate
    RailSnapshots.start = audited_start
    Scanout._complete = audited_complete
    if live:
        app.activate_view = audited_activate
        Scanout._submit = audited_submit
    if cadence:
        kms_display.os = AuditDeviceOS()
        Scanout._queue = audited_queue

    def flush():
        if live:
            log.removeHandler(handler)
        with path.open('w') as out:
            for row in events:
                print(json.dumps(row), file=out)

    return flush
