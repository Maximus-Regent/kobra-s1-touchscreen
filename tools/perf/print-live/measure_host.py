"""Measure live telemetry with perf-lab's virtual clock and native partial LVGL flushes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time
from types import SimpleNamespace
from urllib.parse import urlencode

from live_fixture import PRINT_CADENCE_S, http_result, status_snapshot

TRACK = Path(__file__).resolve().parent
sys.path.insert(0, str(TRACK.parent / 'perf-lab'))
from worker import Host  # noqa: E402


class LiveReplay:
    def __init__(self):
        self.step = None

    def request(self, path, method='GET', params=None, timeout=6):
        if method != 'GET':
            raise AssertionError(f'unexpected write {method} {path}')
        if path == '/printer/objects/query':
            status = status_snapshot(self.step or 0)
            if self.step is None:
                status['print_stats'].update(state='standby', filename='')
            return {'result': {'status': status}}
        if params:
            path += '?' + urlencode(params)
        result = http_result(path, self.step or 0, 2048 + (self.step or 0))
        if result is None:
            raise AssertionError(f'unexpected read {path}')
        return {'result': result}


def run(args, root):
    host = Host(SimpleNamespace(root=root, app=args.app, host=Path('/home/z/design-host'),
                                mode='native', render_mode='partial', buffer_rows=48, buffer_count=1))
    host.fake = LiveReplay()
    (root / 'gcodes').mkdir()
    host.boot()
    host.view('home')
    lv = host.lv
    resets = Counter()
    regions = Counter()
    rectangles = []
    native, ffi = lv._lvgl, lv.ffi
    fb = ffi.buffer(ffi.new('uint8_t[]', 800 * 480 * 4)) if args.shot or args.verify else None

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, area, pixels):
        box = area.x1, area.y1, area.x2, area.y2
        rectangles.append(box)
        # Read back the same dirty rectangles in graphical checks.
        if fb is not None:
            x1, y1, x2, y2 = box
            row_bytes = (x2 - x1 + 1) * 4
            values = ffi.buffer(pixels, row_bytes * (y2 - y1 + 1))
            for y in range(y1, y2 + 1):
                dest, source = (y * 800 + x1) * 4, (y - y1) * row_bytes
                fb[dest:dest + row_bytes] = values[source:source + row_bytes]
        native.lv_display_flush_ready(display)

    host.app.disp.set_flush_cb(flush)
    host.fake.step = 0
    host.publish_status()
    host.drive(500)
    host.view('print')
    if host.app.failed_view is not None:
        raise RuntimeError((root / 'app.log').read_text())
    if args.shot:
        from PIL import Image
        Image.frombytes('RGB', (800, 480), fb[:], 'raw', 'BGRX').save(args.shot)
    if args.verify:
        verify(host, rectangles, fb)
        return {'verification': 'rounded readings, local progress, reverse progress, Tune backdrop, pause/resume'}

    original_text, original_region = lv.label.set_text, host.main.Region.update

    def measured_text(label, value):
        if value.startswith(('Nozzle ', 'Bed ', 'Layer ', 'Speed ', 'left · done ')):
            key = value.split(' ', 1)[0]
        elif value.endswith('%'):
            key = 'percent'
        elif value.endswith('m') and value[0].isdigit():
            key = 'remaining'
        else:
            key = value
        resets[key] += 1
        return original_text(label, value)

    def measured_region(region, key, draw, *values):
        changed = original_region(region, key, draw, *values)
        if changed:
            regions[draw.__name__] += 1
        return changed

    reads = []
    count = round(args.seconds / args.cadence)
    if args.mutations:
        lv.label.set_text, host.main.Region.update = measured_text, measured_region
    try:
        for i in range(1, count + 1):
            elapsed = i * args.cadence
            rectangles.clear()
            host.fake.step = elapsed
            host.publish_status()
            before = time.process_time_ns()
            host.drive(round(args.cadence * 1000))
            reads.append({'elapsed_s': elapsed, 'ui_cpu_ns': time.process_time_ns() - before,
                          'rectangles': rectangles.copy()})
    finally:
        lv.label.set_text, host.main.Region.update = original_text, original_region
    log = (root / 'app.log').read_text()
    if 'Traceback' in log:
        raise RuntimeError(log)

    sample_count = count // round(1 / args.cadence)
    per_second = [Counter() for _ in range(sample_count)]
    for row in reads:
        bucket = per_second[int((row['elapsed_s'] - args.cadence) // 1)]
        bucket['cpu_ns'] += row['ui_cpu_ns']
        bucket['pixels'] += sum((x2 - x1 + 1) * (y2 - y1 + 1) for x1, y1, x2, y2 in row['rectangles'])
    return {
        'seconds': args.seconds, 'cadence_s': args.cadence,
        'pixels_s_mean': sum(row['pixels'] for row in per_second) / args.seconds,
        'pixels_s_median': statistics.median(row['pixels'] for row in per_second),
        'cpu_ms_s_median': statistics.median(row['cpu_ns'] for row in per_second) / 1e6,
        'cpu_ms_s_mean': sum(row['cpu_ns'] for row in per_second) / args.seconds / 1e6,
        'label_writes': dict(resets), 'region_rebuilds': dict(regions), 'updates': reads,
    }


def verify(host, rectangles, fb):
    app = host.app

    def publish(**objects):
        host.fake.step = 0
        host.publish_status()
        app.moon.state.update(objects)
        rectangles.clear()
        host.drive(650)

    def fill_pixel(x):
        offset = (343 * 800 + x) * 4
        return bytes(fb[offset:offset + 3])

    original = fill_pixel(260)
    publish(extruder={'temperature': 221.1, 'target': 221}, heater_bed={'temperature': 59.9, 'target': 60})
    assert not rectangles, ('sub-degree change caused a flush', rectangles)
    publish(virtual_sdcard={'progress': .32}, display_status={'progress': .32})
    dirty_bar = [r for r in rectangles if r[1] <= 359 and 326 <= r[3]]
    assert dirty_bar and max(x2 - x1 + 1 for x1, _, x2, _ in dirty_bar) < 40, dirty_bar
    assert fill_pixel(260) != original, 'progress fill did not move'
    publish()
    assert fill_pixel(260) == original, 'reverse progress left stale fill pixels'
    host.gesture('dialog.open')
    assert app.overlay is not None
    before = bytes(fb)
    publish(extruder={'temperature': 224.0, 'target': 221}, virtual_sdcard={'progress': .42})
    assert before == bytes(fb), 'Tune backdrop changed during telemetry'
    host.gesture('dialog.close')
    assert app.overlay is None
    stats = status_snapshot(0)['print_stats']
    publish(print_stats=dict(stats, state='paused', message='Waiting for filament'))
    assert app.cache['pause_sub'] == 'Waiting for filament'
    publish(print_stats=stats)
    host.view('print')
    assert app.cache['run_sub'].startswith('left · done ')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=lambda s: Path(s).resolve())
    parser.add_argument('--cadence', type=float, choices=(PRINT_CADENCE_S, 1.0), default=PRINT_CADENCE_S)
    parser.add_argument('--seconds', type=int, default=100)
    parser.add_argument('--shot', type=lambda s: Path(s).resolve())
    parser.add_argument('--mutations', action='store_true', help='count setters in a separate diagnostic run')
    parser.add_argument('--verify', action='store_true', help='verify native dirty regions and Tune freeze')
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error('--seconds must be positive')
    with tempfile.TemporaryDirectory(prefix='print-live-') as tmp:
        output = run(args, Path(tmp))
    print(json.dumps(output))
