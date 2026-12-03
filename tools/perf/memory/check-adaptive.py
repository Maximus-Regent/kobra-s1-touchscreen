"""Exercise real allocation and the Printmode event gates on loopback."""
import json
import logging
import mmap
import os
from pathlib import Path
from struct import pack
import sys
import time
from types import SimpleNamespace
import zlib


ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'app'), str(ROOT / 'tools'), '/home/z/design-host/pylv']
IDLE = dict(print_stats=dict(state='standby'), idle_timeout=dict(state='Idle'),
            extruder=dict(target=0), heater_bed=dict(target=0), mmu=dict(action='Idle'))


def publish(*, event=None, down=False, **status):
    path = ROOT / 'fixture.next'
    path.write_text(json.dumps(dict(live_print=True, fixture_start=time.monotonic(), status=status,
                                    event=event, down=down)))
    path.replace(ROOT / 'fixture.json')


def render_memory():
    with open('/proc/self/smaps_rollup') as smaps:
        return {key: int(values.split()[0]) for row in smaps for key, _, values in (row.partition(':'),)
                if key in ('Rss', 'Pss', 'Pss_Anon', 'Pss_File', 'Pss_Shmem')}


def exercise(app, ui, thumbnail, counters, updates, baseline):
    import memory_budget as policy

    def until(predicate, seconds=20):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            delay = ui.lv.timer_handler()
            if app.ui_wake.fd in app.ui_wake.wait(app.pointer.fd, None, min(delay, 20)):
                if hasattr(app, 'handle_wake'):
                    app.handle_wake()
                else:
                    app.ui_wake.drain()
                    app.request_update()
            if predicate():
                return
        raise AssertionError((app.view, app.printmode.__dict__, app.memory_budget.__dict__,
                              len(app.files_thumbs.ready), ui._thumb_cache.bytes, counters,
                              {key: getattr(app, key, None) for key in ('growth_pending', 'growth_signals',
                                'growth_files_ready', 'growth_files_page', 'prebuild_views')},
                              tuple(app.snapshots.entries) if app.snapshots is not None else None,
                              len(app.screens), len(ui.MOTION.tracks)))

    work = Path(__file__).parent / 'pictures'
    work.mkdir(exist_ok=True)
    image = work / 'base.png'
    def chunk(kind, data):
        return pack('>I', len(data)) + kind + data + pack('>I', zlib.crc32(kind + data))

    image.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', pack('>IIBBBBB', 256, 232, 8, 2, 0, 0, 0)) +
                      chunk(b'IDAT', zlib.compress((b'\0' + b'\x20\x80\xff' * 256) * 232)) + chunk(b'IEND', b''))
    records, metadata = [], {}
    for index in range(128):
        filename = f'preview-{index}.gcode'
        source = work / f'{index}.png'
        os.link(image, source)
        records.append(dict(path=filename, modified=index, size=1000))
        metadata[filename] = dict(thumb=str(source), thumb_w=256, thumb_h=232)
    app.sorted_files = lambda: records
    app.files_page = 2
    original_lookup = app.moon.file_metadata
    app.moon.file_metadata = lambda key: metadata.get(key[0]) or original_lookup(key)
    files, cache = app.files_thumbs, ui._thumb_cache
    disk = Path(files.directory)
    disk.mkdir(exist_ok=True, parents=True)
    tile = b'\x20\x80\xff\xff' * (thumbnail.PIXEL_BYTES // 4)
    for record in records:
        (disk / thumbnail.files_cache_name(ui.file_revision(record))).write_bytes(tile)
    mem = {'total': 59 * 1024, 'override': None}

    def available():
        if mem['override'] is not None:
            return mem['override']
        return mem['total'] - (cache.bytes + len(files.ready) * thumbnail.PIXEL_BYTES) // 1024

    policy.available_kib = thumbnail.available_kib = available
    policy.psi_avg10 = lambda: None  # The recorded printer kernel lacks PSI.

    def state(phase, start=None):
        memory = render_memory()
        rss = memory['Rss']
        print(json.dumps(dict(phase=phase, rss_kib=rss, vmrss_kib=vmrss(),
                              model_available_kib=available(), rollup=memory,
                              files=len(files.ready), previews=cache.bytes, snapshots=len(app.snapshots.entries),
                              seconds=None if start is None else time.monotonic() - start)), flush=True)
        return rss

    def vmrss():
        with open('/proc/self/status') as status:
            return next(int(line.split()[1]) for line in status if line.startswith('VmRSS:'))

    def rich(label, seconds=25):
        until(lambda: not app.printmode.lean_requested() and app.snapshots is not None and
              len(app.snapshots.entries) == 5 and len(files.ready) == 30 and cache.bytes >= 3 * 1024 * 1024,
              seconds)
        state(label)

    def lean(label, start, *, max_seconds=2):
        until(lambda: app.printmode.lean_requested() and not app.printmode.shed_pending and
              not app.snapshots.entries and not files.ready and cache.bytes == 0, max_seconds + .05)
        assert time.monotonic() - start < max_seconds
        return state(label, start)

    rich('rich_fill')
    if hasattr(app, 'growth_pending'):
        until(lambda: not app.growth_pending and app.memory_budget.growth_blocked_at is not None)
        parked_bytes = cache.bytes
        mem['total'] += 2 * 1024
        observe_until = time.monotonic() + 1.1
        until(lambda: time.monotonic() >= observe_until, 2)
        assert not app.growth_pending and cache.bytes == parked_bytes
        state('under_4_mib_stays_parked')
        app.wake_on_press()
        touched_at = time.monotonic()
        mem['total'] += 3 * 1024
        until(lambda: time.monotonic() >= touched_at + 1.9, 2.5)
        assert app.growth_pending and cache.bytes == parked_bytes
        state('touch_cooldown_holds_growth', touched_at)
        until(lambda: cache.bytes > parked_bytes, 4)
        assert time.monotonic() - touched_at >= 2
        state('over_4_mib_rearms', touched_at)
        until(lambda: not app.growth_pending)
    else:
        until(lambda: not app.memory_budget.can_grow(4352) or policy.rss_kib() >= policy.CEILING_KIB - 4352)
    floor_rss = state('growth_stopped')
    assert available() >= policy.GROW_KIB and floor_rss < policy.CEILING_KIB + 1024
    # Model another system process consuming the 4 MiB we had reserved for the
    # next PNG job. No cache is manually freed before the print event.
    temporary_system_use = available() - (48 * 1024 + 128)
    mem['total'] -= temporary_system_use
    app.memory_budget.previous = None
    state('near_floor_before_print')
    started = time.monotonic()
    publish()
    lean('print_shed', started)
    until(lambda: app.view[0] == 'print' and vmrss() <= 42 * 1024,
          max(.05, 2 - (time.monotonic() - started)))
    assert time.monotonic() - started < 2
    state('lean_rss_gate', started)
    # Measure after the deferred retirement callback and stock app idle trim.
    until(lambda: app.heap_trim.last_trim >= started, 5)
    state('print_settled')

    mem['total'] += temporary_system_use
    publish(**IDLE)
    until(lambda: not app.printmode.lean_requested(), 13)
    assert time.monotonic() - app.printmode.idle_since >= 10
    if app.view[0] == 'done':
        app._dismiss_done()
        app.nav('home')
    rich('after_print_idle')

    mem['total'] += 25 * 1024  # The stock process exits in the headroom model.
    before = cache.bytes
    until(lambda: cache.bytes >= before + 2 * 1024 * 1024)
    state('extra_headroom_used')
    started = time.monotonic()
    publish(event='notify_filelist_changed', **IDLE)
    lean('upload_shed', started)
    assert not app.printmode.lean
    rich('after_upload_idle')

    started = time.monotonic()
    publish(event='notify_klippy_ready', **IDLE)
    lean('klipper_reconnect_shed', started)
    rich('after_reconnect_idle')

    publish(down=True, **IDLE)
    until(lambda: app.st().get('stale') or not app.moon.state.get('online'))
    started = time.monotonic()
    publish(**IDLE)
    until(lambda: app.printmode.memory_event_at > started and not app.printmode.shed_pending and
          not files.ready and cache.bytes == 0 and len(app.snapshots.entries) <= 1)
    assert time.monotonic() - app.printmode.memory_event_at < 2
    state('moonraker_reconnect_shed', app.printmode.memory_event_at)
    rich('after_moonraker_idle', seconds=32)

    # Trigger each memory tier without relying on the test machine's free RAM.
    policy.psi_avg10 = lambda: 6.0
    until(lambda: app.memory_budget.level == 1 and cache.bytes == 0 and not files.ready, 2)
    state('psi_soft_shed')
    policy.psi_avg10 = lambda: None
    mem['override'] = 39 * 1024
    until(lambda: app.memory_budget.level == 2 and len(app.snapshots.entries) == 1, 2)
    state('hard_pressure_shed')


def app_exercise():
    import ctypes as ct
    import instant_nav
    import kms_display as kms
    import main as ui
    import moon
    import thumb_cache as thumbnail
    import ui_transition
    from nice_host_display import use_headless_display

    publish(**IDLE)
    ui.App.backlight = ui.App.keep_stock_paused = lambda *_: None
    ui.App.reset_touch_axes = staticmethod(lambda: None)
    moon.GCODES = str(ROOT / 'gcodes')
    moon.CACHE = str(ROOT / 'cache')
    moon.Moon._read_net = lambda _: None
    ui_transition.__file__ = str(ROOT / 'tools/ui_transition.py')
    instant_nav.SnapshotRenderer.__init__ = lambda *_: None
    # The ownership, lifetime and mmap accounting are real. Pixel rendering
    # and transition presentation are exercised by the separate DRM replay.
    instant_nav.SnapshotRenderer.render = lambda _r, _root, _scratch, pixels: ct.memset(
        int(ui.lv.ffi.cast('uintptr_t', pixels)), 0, kms.SIZE)
    use_headless_display(ui)
    if os.environ.get('DEBUG_GROWTH'):
        service = ui.App.service_growth

        def trace_service(app, timer):
            lines = []

            def trace(frame, event, arg):
                if frame.f_code is service.__code__:
                    if event == 'line':
                        lines.append(frame.f_lineno)
                    return trace
                return None

            sys.settrace(trace)
            try:
                return service(app, timer)
            finally:
                sys.settrace(None)
                print('GROWTH', lines, app.growth_pending, app.growth_files_page, len(app.files_thumbs.ready),
                      app.idle_work_deadline() - time.monotonic(), flush=True)

        ui.App.service_growth = trace_service
    app = ui.App()

    scanout = kms.Scanout.__new__(kms.Scanout)
    scanout._ffi = ui.lv.ffi
    scanout._device = SimpleNamespace(fd=-1, library=SimpleNamespace(drmModeRmFB=lambda *_: 0),
                                      close_handle=lambda _: None)
    scanout._front = scanout._pending = scanout._transition = scanout._writable = scanout._prepared = None
    scanout._snapshots = []

    def allocate():
        fd = os.memfd_create('adaptive-host-snapshot')
        os.ftruncate(fd, kms.SIZE)
        mapping = mmap.mmap(fd, kms.SIZE)
        page = kms.Page(fd, fd, kms.STRIDE, ui.lv.ffi.from_buffer('uint8_t[]', mapping))
        snapshot = kms.Snapshot(page, fd, mapping)
        snapshot.sync = lambda **_: None
        scanout._snapshots.append(snapshot)
        return snapshot

    scanout.allocate_snapshot = allocate
    app.display_pipeline.scanout = scanout
    app.display_pipeline.snapshot_scratch = None
    exercise(app, ui, thumbnail, {}, [], False)


if __name__ == '__main__':
    app_exercise()
