"""Measure the final integrated stack inside the same guarded panel lease."""

from contextlib import contextmanager
import json
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import panel_design as capture
import panel_l8 as panel


RAIL = ('filament', 'files', 'controls', 'settings')
IDLE_SECONDS = 60
LEAN_SECONDS = 30
LEAN_RSS_LIMIT_KIB = 42 * 1024
LEAN_CPU_P95_LIMIT_PCT = 6.0
CHECK_LEAN_GATES = True
FRAME_SECONDS = 1 / 76.22
PRESS_TRIALS = 32
FILES_TRIALS = 24
FADE_TRIALS = 20
RAIL_SETTLED = (panel.spans(116, 16, 186, 27, 2) + panel.spans(766, 130, 10, 320, 8))


class MemorySamples:
    def __init__(self):
        self.rows = []
        self.arm = 'preflight'
        self.lock = threading.Lock()
        self.stop = threading.Event()

    def sample(self, arm=None):
        with self.lock:
            if arm is not None:
                self.arm = arm
            self.rows.append(dict(t=time.monotonic(), arm=self.arm, mem_available_kib=panel.available()))

    def monitor(self):
        while not self.stop.wait(.2):
            self.sample()

    @contextmanager
    def collect(self):
        self.sample()
        thread = threading.Thread(target=self.monitor, name='perf-memavailable', daemon=True)
        thread.start()
        try:
            yield self
        finally:
            self.stop.set()
            thread.join()
            self.sample('restored' if (panel.ROOT / 'restored').is_file() else 'session-end')
            with (panel.ROOT / 'perf-memory.jsonl').open('w') as out:
                for row in self.rows:
                    print(json.dumps(row), file=out)

    @contextmanager
    def measure(self, arm):
        previous = self.arm
        self.sample(arm)
        try:
            yield
        finally:
            self.sample()
            self.sample(previous)


def memory():
    keys = {'CmaReleased', 'CmaFree', 'CmaTotal'}
    fields = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name, value = line.split(':', 1)
        if name in keys:
            fields[name] = int(value.split()[0])
    return fields


def sample_idle(stock, pid, run, seconds=IDLE_SECONDS):
    begin = time.monotonic()
    process_samples, usage = [], []
    peak_rss = 0
    for second in range(seconds + 1):
        time.sleep(max(0, begin + second - time.monotonic()))
        ticks = panel.ticks(pid)
        stamp = time.monotonic()
        health = panel.health(stock, pid)
        if process_samples:
            previous_time, previous_ticks = process_samples[-1]
            usage.append(100 * (ticks - previous_ticks) / panel.TICKS / (stamp - previous_time))
        process_samples.append((stamp, ticks))
        peak_rss = max(peak_rss, health['rss_kib'])
        panel.metric('idle_threads' if second == 0 else 'idle_health', run=run, second=second,
                     ticks_per_second=panel.TICKS, threads=panel.thread_ticks(pid),
                     sample_at=stamp, process_cpu_ticks=ticks, cma=memory(), **health)
    first, last = process_samples[0], process_samples[-1]
    elapsed = last[0] - first[0]
    result = dict(seconds=elapsed, cpu_pct=100 * (last[1] - first[1]) / panel.TICKS / elapsed,
                  cpu_p95_pct=sorted(usage)[ceil(.95 * len(usage)) - 1], cpu_samples_pct=usage,
                  peak_rss_kib=peak_rss)
    panel.metric('idle', run=run, **result)
    return result


@contextmanager
def timed_app(command, env, stock, label):
    out = capture.RUN / label
    out.mkdir()
    panel.APP_PID.unlink(missing_ok=True)
    (capture.RUN / 'app.ready').unlink(missing_ok=True)
    with (out / 'app.out').open('w') as log:
        proc = subprocess.Popen(command, cwd=capture.SOURCE, env=dict(env, KOBRA_LOG_PATH=str(out / 'app.log')),
                                stdout=log, stderr=log)
    try:
        def ready():
            if proc.poll() is not None:
                raise RuntimeError(f'{label} exited before readiness: {proc.returncode}')
            try:
                logged_pid = int(panel.APP_PID.read_text())
            except (FileNotFoundError, ValueError):
                # The child opens the pidfile before writing its PID.
                return False
            if logged_pid != proc.pid:
                return False
            fb, allocator, _ = panel.rp.fbid()
            return fb and allocator and 'fbcon' not in allocator

        panel.wait_ready(ready, timeout=20)
        panel.panel.check_openers(stock, proc.pid)
        panel.metric('perf_started', arm=label, pid=proc.pid, cma=memory(), **panel.health(stock, proc.pid))
        yield proc, out
    finally:
        panel.stop(proc)
        with (out / 'kms-restore.log').open('w') as log:
            subprocess.run(panel.restore_command('l8-kms'), env=env, stdout=log, stderr=log,
                           timeout=6, check=True)
        panel.assert_clean(out)


def rail_times(reader, stock, pid, *, count=24, arm=None, content=None):
    # Include stable body samples so a matching title in mid-transition cannot end a trial.
    panel.CONTENT = content or (panel.spans(116, 16, 186, 27, 2)
                     + panel.spans(120, 124, 660, 6, 3)
                     + panel.spans(773, 125, 9, 336, 7))
    expected = {'home': reader.settle(selected='home')}
    for tab in RAIL:
        reader.tap(panel.POINTS[tab], timeout=2)
        expected[tab] = reader.settle(selected=tab)
    reader.tap(panel.POINTS['home'], expected['home'], timeout=2)
    missing = []
    for index in range(count):
        for tab in RAIL:
            result = reader.tap(panel.POINTS[tab], expected[tab], timeout=2)
            panel.metric('rail', tab=tab, index=index, arm=arm, result=result, **panel.health(stock, pid))
            if result is None:
                missing.append((tab, index))
            if reader.tap(panel.POINTS['home'], expected['home'], timeout=2) is None:
                raise panel.MeasurementError('Home did not return after the timed rail tap')
    return expected, missing


def stale_controls(reader, reference):
    zone = panel.spans(380, 20, 48, 25, 1)
    if reader.tap(panel.POINTS['controls'], reference['controls'], timeout=2) is None:
        raise panel.MeasurementError('Cannot establish the old Controls temperature')
    old = reader.sample(zone)[3]
    if reader.tap(panel.POINTS['home'], reference['home'], timeout=2) is None:
        raise panel.MeasurementError('Cannot leave Controls hidden for the stale probe')
    panel.config(capture.CONFIG, {'plain': True, 'status': {'extruder': {'temperature': 86}}})

    def changed():
        current = reader.sample(zone)[3]
        return current if current != old else None

    new = panel.wait_ready(changed, timeout=5)
    x, y = panel.POINTS['controls']
    panel.rp.touch(reader.event, x, y, True, 600)
    try:
        time.sleep(.055)
    finally:
        released = time.monotonic()
        panel.rp.touch(reader.event, x, y, False, 0)
    first_stale = None
    max_gap = 0
    previous = released
    while time.monotonic() - released < 2:
        now, fb, content, temp, _ = reader.sample(zone)
        max_gap = max(max_gap, now - previous)
        previous = now
        if content == reference['controls']:
            if temp == new:
                stale = 0 if first_stale is None else (now - first_stale) * 1000
                panel.metric('stale_controls', stale_ms=stale, destination_ms=(now - released) * 1000,
                             sample_gap_ms=max_gap * 1000, fb=fb)
                if stale > FRAME_SECONDS * 1000:
                    raise panel.MeasurementError(f'Controls displayed stale temperature for {stale:.1f} ms')
                if max_gap > FRAME_SECONDS:
                    raise panel.MeasurementError(f'Controls scanout sampling gap exceeded one frame ({max_gap * 1000:.1f} ms)')
                return
            if temp == old and first_stale is None:
                first_stale = now
        time.sleep(.002)
    raise panel.MeasurementError('Never observed the updated Controls temperature on scanout')


def ace_selection(reader, reference):
    manifest = json.loads((capture.SOURCE / 'assets/ace/manifest.json').read_text())
    led = []
    for slot in ('1', '2'):
        area = manifest['leds'][slot]
        led.extend(panel.spans(104 + area['x'], 72 + area['y'], area['w'], area['h'], 2))
    ring = panel.spans(485, 92, 3, 32, 1) + panel.spans(485, 164, 3, 32, 1)
    if reader.tap(panel.POINTS['filament'], reference['filament'], timeout=2) is None:
        raise panel.MeasurementError('Cannot open Filament for ring and LED verification')
    reader.settle(selected='filament')
    time.sleep(.25)
    for trial in range(12):
        x, y = 620, 176 if trial % 2 == 0 else 104
        raw = reader.sample()[-1]
        before = panel.signature(raw, ring), panel.signature(raw, led)
        panel.rp.touch(reader.event, x, y, True, 700 + trial)
        try:
            time.sleep(.055)
            raw = reader.sample()[-1]
            pressed = panel.signature(raw, ring), panel.signature(raw, led)
            if pressed != before:
                panel.metric('ace_press_art', trial=trial, ring=(pressed[0] != before[0]),
                             led=(pressed[1] != before[1]))
            before = pressed
        finally:
            released = time.monotonic()
            panel.rp.touch(reader.event, x, y, False, 0)
        ring_at = led_at = ring_fb = led_fb = None
        previous, max_gap = released, 0
        while time.monotonic() - released < 1.6:
            now, fb, _, _, raw = reader.sample()
            max_gap = max(max_gap, now - previous)
            previous = now
            if ring_at is None and panel.signature(raw, ring) != before[0]:
                ring_at, ring_fb = now, fb
            if led_at is None and panel.signature(raw, led) != before[1]:
                led_at, led_fb = now, fb
            if ring_at is not None and led_at is not None:
                break
            time.sleep(.002)
        if ring_at is None or led_at is None:
            raise panel.MeasurementError('Filament selection requires both the ring and bay LED')
        panel.metric('ace_selection', trial=trial, ring_ms=(ring_at - released) * 1000,
                     led_ms=(led_at - released) * 1000, ring_fb=ring_fb, led_fb=led_fb,
                     max_gap_ms=max_gap * 1000)
        if ring_at != led_at or max_gap > FRAME_SECONDS:
            raise panel.MeasurementError('Filament ring and LED alignment was not verified at one-frame resolution')
        time.sleep(.18)


def lean_state():
    request = capture.RUN / 'lean-request'
    state_path = capture.RUN / 'lean-observed.json'
    since = time.monotonic_ns()
    request.touch()

    def updated():
        if request.is_file() or not state_path.is_file():
            return None
        row = json.loads(state_path.read_text())
        return row if row['ns'] >= since else None

    return panel.wait_ready(updated, timeout=6)


def lean_print(stock, pid, reader):
    from r4_fixture import DEFAULT_FILES, FILE

    rich = lean_state()
    before = panel.health(stock, pid)
    status = dict(print_stats=dict(state='printing', filename=FILE, print_duration=240,
                                   info={'current_layer': 14, 'total_layer': 119}),
                  virtual_sdcard={'progress': .33}, heater_bed={'temperature': 60, 'target': 60},
                  extruder={'temperature': 220, 'target': 220})
    files = DEFAULT_FILES + [f'Lean fixture {i:02}.gcode' for i in range(18)]
    trigger = time.monotonic()
    panel.config(capture.CONFIG, {'plain': True, 'status': status, 'files': files,
                                  'lean_telemetry_start': trigger})

    def entered():
        row = lean_state()
        return row if row['lean'] and row['view'] == ['print', 'print'] else None

    start = panel.wait_ready(entered, timeout=12)
    entered_at = time.monotonic() - trigger
    time.sleep(max(0, trigger + 3 - time.monotonic()))
    elapsed_since_trigger = time.monotonic() - trigger
    at_three = panel.health(stock, pid)
    panel.metric('lean_at_three', elapsed_seconds=elapsed_since_trigger, entered_seconds=entered_at, **at_three)
    first_label_at = time.monotonic_ns()
    steady = sample_idle(stock, pid, 'lean-print', LEAN_SECONDS)
    last_label_at = time.monotonic_ns()
    after = lean_state()
    labels = [stamp for stamp in after['labels'] if first_label_at <= stamp <= last_label_at]
    gaps = [(b - a) / 1_000_000_000 for a, b in zip(labels, labels[1:])]
    elapsed = (last_label_at - first_label_at) / 1_000_000_000
    panel.metric('lean_steady', before=before, rich=rich, after=panel.health(stock, pid), state=after,
                 redraw_count=len(labels), seconds=elapsed, redraw_hz=len(labels) / elapsed,
                 min_redraw_gap=min(gaps, default=None), cma=memory())

    for point in ((76, 34), panel.POINTS['filament'], panel.POINTS['files']):
        if reader.tap(point, timeout=2) is None:
            raise panel.MeasurementError('Cannot navigate the menu during the fake lean print')
    first = lean_state()
    if first['view'] != ['browse', 'files'] or first['files_prefetch']:
        raise panel.MeasurementError('Lean Files menu or cache admission did not settle')
    reader.tap((752, 96), timeout=2)
    second = lean_state()
    if second['files_page'] != first['files_page'] + 1:
        raise panel.MeasurementError('The forward page button did not move exactly one page in LEAN')

    swipe = ((244, 280), (302, 280), (370, 280), (430, 280))
    panel.rp.touch(reader.event, *swipe[0], True, 799)
    try:
        for point in swipe[1:]:
            time.sleep(.045)
            panel.rp.touch(reader.event, *point, True, 799)
    finally:
        panel.rp.touch(reader.event, *swipe[-1], False, 0)
    time.sleep(.35)
    third = lean_state()
    panel.metric('lean_files', start_page=first['files_page'], next_page=second['files_page'],
                 swipe_page=third['files_page'], state=third)
    if third['files_page'] != first['files_page'] or third['files_prefetch']:
        raise panel.MeasurementError('Files swipe did not make exactly one lean page change')

    if reader.tap(panel.POINTS['home'], timeout=2) is None:
        raise panel.MeasurementError('Cannot return to Home during the fake lean print')
    before_drag = lean_state()
    if before_drag['view'] != ['browse', 'home'] or before_drag['hero_frame'] is None:
        raise panel.MeasurementError('Cannot verify the held hero on the retained Home view')
    hero = panel.spans(108, 62, 318, 404, 7)
    pixels_before = reader.sample(hero)[3]
    drag = ((224, 240), (256, 240), (288, 240), (320, 240), (352, 240))
    moved = False
    panel.rp.touch(reader.event, *drag[0], True, 800)
    try:
        for point in drag[1:]:
            time.sleep(.05)
            panel.rp.touch(reader.event, *point, True, 800)
            moved |= reader.sample(hero)[3] != pixels_before
    finally:
        panel.rp.touch(reader.event, *drag[-1], False, 0)
    final = lean_state()
    moved |= reader.sample(hero)[3] != pixels_before
    panel.metric('lean_nav', state=final, hero_pixels_changed=moved, **panel.health(stock, pid))
    if (not final['lean'] or final['speculative'] or final['shed_pending'] or final['hero_motion']
            or final['tint_running'] or final['files_prefetch'] or final['entries'] > 1
            or final['transition_count'] != start['transition_count']
            or final['capture_count'] != start['capture_count']
            or moved or final['hero_frame'] != before_drag['hero_frame']
            or len(labels) < LEAN_SECONDS or len(labels) > int(elapsed * 2) + 1):
        raise panel.MeasurementError('The fake print did not hold the lean mode invariants')
    if CHECK_LEAN_GATES and (entered_at > 3 or at_three['rss_kib'] > LEAN_RSS_LIMIT_KIB or
                             steady['cpu_p95_pct'] > LEAN_CPU_P95_LIMIT_PCT):
        raise panel.MeasurementError('LEAN RSS at +3 seconds or UI process CPU p95 missed its target')


def press_times(reader, stock, pid):
    # Three flat points inside the selected Home rail item, clear of the icon and label.
    offsets = [panel.offset(x, y) for x, y in ((25, 36), (27, 39), (31, 40))]
    resting = bytes.fromhex('433b36')  # r5 S3
    pressed = bytes.fromhex('352e2a')  # r5 S2
    point = panel.POINTS['home']

    def fill():
        fb = reader.drm.current()
        raw = reader.drm._map(fb)
        return fb, [raw[offset:offset + 3] for offset in offsets]

    missing = []
    for index in range(PRESS_TRIALS):
        panel.wait_ready(lambda: fill()[1] == [resting] * len(offsets), timeout=.8)
        reader.track += 1
        down = time.monotonic()
        before, max_gap, visible, fb = down, 0, None, None
        panel.rp.touch(reader.event, *point, True, reader.track)
        try:
            while time.monotonic() - down < .60:
                fb, colour = fill()
                now = time.monotonic()
                max_gap, before = max(max_gap, now - before), now
                if colour == [pressed] * len(offsets):
                    visible = now
                    break
                time.sleep(.002)
            if visible is not None:
                time.sleep(max(0, down + .055 - time.monotonic()))
        finally:
            released = time.monotonic()
            panel.rp.touch(reader.event, *point, False, 0)
        panel.metric('press_feedback', arm='press', index=index, fb=fb,
                     first_ms=(visible - down) * 1000 if visible is not None else None,
                     hold_ms=(released - down) * 1000, max_sample_gap_ms=max_gap * 1000,
                     down_ns=round(down * 1e9), release_ns=round(released * 1e9),
                     frame_sample_ns=round(visible * 1e9) if visible is not None else None,
                     **panel.health(stock, pid))
        if visible is None:
            missing.append(index)
    if missing:
        raise panel.MeasurementError(f'Press-state scanout missing at taps {missing}')


def files_times(reader, stock, pid):
    detector = panel.files_detector
    arrows = ((680, 96), (752, 96))

    def scans():
        _, _, _, _, raw = reader.sample()
        titles, images = detector.signatures(raw, True)
        return (titles, images) if len(images) == 6 and all(map(detector.bright, images)) else None

    reader.tap(panel.POINTS['files'], timeout=2)
    reader.settle(selected='files')
    first = panel.wait_ready(scans, timeout=6)
    if reader.tap(arrows[1], files=True, timeout=4) is None:
        raise panel.MeasurementError('Files page 2 calibration did not show six previews')
    second = panel.wait_ready(scans, timeout=6)
    pages = (first, second)
    if first[0] == second[0] or any(a == b for a, b in zip(first[1], second[1])):
        raise panel.MeasurementError('The Files fixture pages cannot be distinguished on scanout')
    if reader.tap(arrows[0], first[0], files=True, expected_thumbs=first[1], timeout=4) is None:
        raise panel.MeasurementError('Files page 1 did not return after calibration')
    failures = []
    for index in range(FILES_TRIALS):
        page = 1 - index % 2
        expected, images = pages[page]
        result = reader.tap(arrows[page], expected, files=True, expected_thumbs=images, timeout=2)
        panel.metric('files_timing', arm='files', index=index, page=page + 1, result=result,
                     **panel.health(stock, pid))
        if result is None or result['down_ms'] is None:
            failures.append(index)
            if panel.wait_ready(scans, timeout=4) != pages[page]:
                raise panel.MeasurementError(f'Files trial {index} did not reach its destination page')
        time.sleep(.12)
    if failures:
        raise panel.MeasurementError(f'Six-thumbnail scanout missed Files trials {failures}')


def fades(env, stock):
    import joint_session as fx

    trace_path = capture.RUN / 'fade-trace.jsonl'
    fx.log = lambda kind, **fields: panel.metric(kind, arm='fade', **fields)
    fx_env = dict(env, KOBRA_INSTANT_NAV='1', KOBRA_TRANSITION='fade', KOBRA_INSTANT_NAV_EFFECT='fade',
                  FX60_PIN_RAIL_SUBSCRIPTION='0', FX60_FIXTURE_GCODES=env['KOBRA_INTEG_FIXTURE_GCODES'])
    fx_env.pop('KOBRA_FADE', None)
    command = ['nice', '-n', '0', sys.executable, '-B', str(panel.TOOLS / 'joint-app.py'),
               str(trace_path), 'fade', 'primed']
    with timed_app(command, fx_env, stock, 'fade') as (proc, _):
        panel.wait_ready(trace_path.is_file)
        guard = SimpleNamespace(check=lambda: panel.health(stock, proc.pid))
        trace = fx.Trace(trace_path, proc, guard)
        try:
            trace.event('ready', timeout=20)
            with panel.open_touch() as touch:
                fx.sample_fades(trace, fx.Touch(touch), count=FADE_TRIALS, allow_cache_miss=True,
                                max_attempts=FADE_TRIALS * 2, timeout=120)
        finally:
            trace.stream.close()
    trials = [row for line in (panel.ROOT / 'metrics.jsonl').read_text().splitlines()
              if (row := json.loads(line))['kind'] == 'trial' and row.get('arm') == 'fade']
    if len(trials) != FADE_TRIALS or any(row['verdict'] != 'completed' or not row['frames'] for row in trials):
        raise panel.MeasurementError('The complete per-frame fade cohort or visible watchdog gate failed')


def perf_candidate(env, stock, samples):
    from panel_design_fixture import TIMING_FILES

    env.pop('KOBRA_INSTANT_NAV_EFFECT', None)
    env['KOBRA_TIMED_PANEL'] = '1'
    panel.metric('perf_memory_before_app', cma=memory(), **panel.health(stock))
    failures = []
    samples.sample('between-arms')

    def check(phase, fn, *args):
        try:
            return fn(*args)
        except (panel.MeasurementError, TimeoutError) as error:
            failures.append(phase)
            panel.metric('measurement_failure', phase=phase, error=str(error))
            print(f'{phase}: {error}', flush=True)

    panel.config(capture.CONFIG, {'files_timing': True, 'files': TIMING_FILES})
    with samples.measure('press-files-setup'), timed_app(capture.app_command(), env, stock, 'press-files') as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            with samples.measure('press'):
                check('press feedback', press_times, reader, stock, proc.pid)
            with samples.measure('files'):
                check('Files cards and thumbnails', files_times, reader, stock, proc.pid)
        finally:
            reader.close()
    panel.config(capture.CONFIG, {'plain': True})
    with samples.measure('fade'):
        check('fade trace', fades, env, stock)

    with samples.measure('rail'), timed_app(capture.app_command(), env, stock, 'rail') as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            sample_idle(stock, proc.pid, 'cold-home')
            references = check('rail', lambda: rail_times(reader, stock, proc.pid, content=RAIL_SETTLED))
            if references is not None:
                views, missing = references
                if missing:
                    failures.append('rail sample count')
                    panel.metric('measurement_failure', phase='rail sample count', missing=missing)
                check('Controls freshness', stale_controls, reader, views)
                check('ACE selection', ace_selection, reader, views)
            reader.tap(panel.POINTS['home'], timeout=2)
            reader.settle(selected='home')
            sample_idle(stock, proc.pid, 'warm-home')
            check('lean print', lean_print, stock, proc.pid, reader)
        finally:
            reader.close()
    if failures:
        raise panel.MeasurementError('Incomplete verification: ' + ', '.join(failures))


def latency(values, expected):
    numbers = sorted(value for value in values if value is not None)
    result = dict(attempts=len(values), observed=len(numbers), expected=expected)
    if len(numbers) == len(values) == expected:
        result.update(p50_ms=median(numbers), p95_ms=numbers[ceil(.95 * len(numbers)) - 1])
    return result


def write_perf_summary(samples):
    raw = panel.ROOT / 'metrics.jsonl'
    rows = [json.loads(row) for row in raw.read_text().splitlines()] if raw.is_file() else []
    presses = [r['first_ms'] for r in rows if r['kind'] == 'press_feedback']
    pages = [(r['result'] or {}) for r in rows if r['kind'] == 'files_timing']
    fades = [r for r in rows if r['kind'] == 'trial' and r.get('arm') == 'fade']
    grouped = {}
    for row in samples.rows:
        arm, available = row['arm'], row['mem_available_kib']
        grouped[arm] = min(available, grouped.get(arm, available))
    with (panel.ROOT / 'fade-frames.jsonl').open('w') as out:
        for trial in fades:
            for frame in trial['frames']:
                print(json.dumps(dict(trial=trial['trial'], attempt=trial['attempt'], tab=trial['tab'], **frame)),
                      file=out)
    result = dict(press_down_to_scanned_state=latency(presses, PRESS_TRIALS),
                  files_down_to_cards=latency([row.get('cards_down_ms') for row in pages], FILES_TRIALS),
                  files_down_to_six_thumbnails=latency([row.get('down_ms') for row in pages], FILES_TRIALS),
                  memavailable_kib=dict(session_min=min(grouped.values()), per_arm_min=grouped,
                                        samples=len(samples.rows), interval_ms=200),
                  fades=dict(executed=len(fades), expected=FADE_TRIALS,
                             observed_frames=sum(len(t['frames']) for t in fades),
                             visible_mid_fade_cuts=sum(t['verdict'] == 'mid-fade-cut' for t in fades),
                             pre_submit_cuts=sum(r['kind'] == 'fade-pre-submit-cut' for r in rows),
                             cache_misses=sum(r['kind'] == 'rail-cache-miss' for r in rows)))
    at_three = next((row for row in rows if row['kind'] == 'lean_at_three'), None)
    steady = next((row for row in rows if row['kind'] == 'idle' and row['run'] == 'lean-print'), None)
    result['lean_print'] = dict(at_three=at_three, steady=steady, rss_limit_kib=LEAN_RSS_LIMIT_KIB,
                                cpu_p95_limit_pct=LEAN_CPU_P95_LIMIT_PCT)
    (panel.ROOT / 'perf-summary.json').write_text(json.dumps(result, indent=2) + '\n')


def run_perf(owner, stock, check_idle=None):
    capture.boot_frames = lambda _: None
    samples = MemorySamples()

    def restored(lease, pid):
        samples.sample('restore')
        restore(lease, pid)

    restore = capture.restore
    capture.restore = restored
    capture.candidate = lambda env, pid: perf_candidate(env, pid, samples)
    try:
        with samples.collect():
            if check_idle is not None:
                check_idle()
            capture.run_session(owner, stock, budget=390)
    finally:
        write_perf_summary(samples)


if __name__ == '__main__':
    from stock_idle_preflight import IDLE_STATES, preflight

    def check_idle():
        print(preflight(states=IDLE_STATES, minimum_kib=70 * 1024), flush=True)

    run_perf(sys.argv[1], int(sys.argv[2]), check_idle)
