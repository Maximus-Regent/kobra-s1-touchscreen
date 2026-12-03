"""Paired Files timing using rp.py's scanout mapping and touch injection."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import panel_state
import rp
from fixture import Replay


ROOT = Path(__file__).resolve().parent
DEPLOYED = panel_state.DEPLOYED
RUNTIME = Path('/tmp/files-fast')
FLOOR = 60 * 1024
FAKE = 'http://127.0.0.1:7199'
PAGES = 13  # Two interleaved runs yield 24 cold and 24 warm changes per arm.
FILES = [{'path': f'Calibration bracket {i + 1:02d}.gcode',
          'modified': 1790000000 - i * 3600, 'size': 1220000} for i in range(PAGES * 6)]
PROXY = Replay()
PROXY.files = FILES


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        try:
            if self.path.startswith('/server/files/metadata?'):
                from urllib.parse import parse_qs, urlsplit
                file = parse_qs(urlsplit(self.path).query)['filename'][0]
                n = int(file.rsplit(' ', 1)[1].split('.')[0]) - 1
                result = {
                    'estimated_time': 900 + n * 60, 'filament_type': 'PLA', 'referenced_tools': [0],
                    'filament_colors': ['5479e6'],
                    'thumbnails': [{'width': size, 'height': size,
                                    'relative_path': f'plate-{n % 12:02d}-{size}.png'}
                                   for size in (128, 256)],
                }
                body = {'result': result}
            else:
                body = PROXY.request(self.path)
            status = 200
        except (KeyError, ValueError, RuntimeError) as exc:
            status, body = 404, {'error': {'message': str(exc)}}
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        self.send_error(403, 'Fixture is read-only')

    do_DELETE = do_POST


def available():
    return int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                    if line.startswith('MemAvailable:')))


def abort(*_):
    raise RuntimeError('Files panel hold interrupted')


def verify_health(stock, minimum=FLOOR):
    panel_state.stock_paused(stock)
    free = available()
    if free <= minimum:
        raise RuntimeError(f'MemAvailable {free} KiB fell below {minimum} KiB')
    return free


def pixel_strip(raw, x, y, width):
    offset = ((479 - y) * 800 + (800 - x - width)) * 4
    return raw[offset:offset + width * 4]


def signatures(raw, candidate):
    xs = (228, 452, 676) if candidate else (227, 450, 673)
    name_y = (244, 416) if candidate else (205, 379)
    image_y = (167, 339) if candidate else (161, 331)
    names = tuple(pixel_strip(raw, x - 95, y + dy, 180) for x in xs
                  for y in name_y for dy in range(0, 43, 3))
    thumbs = tuple(b''.join(pixel_strip(raw, x - 13, y + dy, 26) for dy in (-8, 0, 8))
                   for x in xs for y in image_y)
    return names, thumbs


def pager_signature(raw, candidate):
    x = 544 if candidate else 556
    return tuple(pixel_strip(raw, x, row, 80) for row in range(73, 105, 2))


def bright(thumb):
    return sum(max(thumb[i:i + 3]) > 72 for i in range(0, len(thumb), 4)) >= 16


def scanned(drm):
    fb = drm.current()
    try:
        return drm._map(fb)
    except (OSError, RuntimeError):
        if '[fbcon]' not in (rp.fbid()[1] or ''):
            raise
        return drm.map(fb)


def tap(drm, event, stock, candidate, point, tracking, timeout):
    raw = scanned(drm)
    previous_names, previous_thumbs = signatures(raw, candidate)
    previous_page = pager_signature(raw, candidate)
    began = time.monotonic()
    rp.touch(event, *point, True, tracking)
    released = None
    first, complete = None, None
    page_changed = False
    health = began
    while time.monotonic() - began < timeout:
        now = time.monotonic()
        if released is None and now - began >= .038:
            rp.touch(event, *point, False, 0)
            released = time.monotonic()
        if now >= health:
            verify_health(stock)
            health = now + .25
        if released is not None:
            raw = scanned(drm)
            names, thumbs = signatures(raw, candidate)
            page_changed |= pager_signature(raw, candidate) != previous_page
            if page_changed and names != previous_names:
                if first is None:
                    first = now
                if all(bright(image) and image != previous_thumbs[i] for i, image in enumerate(thumbs)):
                    if complete is None:
                        complete = now
                    if now - complete >= .12:
                        break
                else:
                    complete = None
        time.sleep(.007)
    if released is None:
        rp.touch(event, *point, False, 0)
        released = time.monotonic()
    return {
        'page_changed': page_changed,
        'cards_from_release_ms': (first - released) * 1000 if first is not None else None,
        'complete_from_release_ms': (complete - released) * 1000 if complete is not None else None,
        'complete_from_down_ms': (complete - began) * 1000 if complete is not None else None,
    }


def wait_app(proc, run, stock):
    deadline = time.monotonic() + 16
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f'staged app exited: {proc.returncode}')
        verify_health(stock)
        if (run / 'app.ready').exists():
            panel_state.check_openers(stock, proc.pid)
            return
        time.sleep(.08)
    raise RuntimeError('staged app did not reach Home')


def run_arm(arm, stock):
    candidate = arm.startswith('B')
    run = ROOT / arm
    env = dict(os.environ, KOBRA_MOONRAKER=FAKE, KOBRA_PERF='0', KOBRA_BENCH_RUN=str(run),
               KOBRA_APP_PID_PATH=str(RUNTIME / 'app.pid'), KOBRA_LVGL_STOCK='1', TZ='UTC')
    print(json.dumps({'arm': arm, 'before_app_kib': available()}), flush=True)
    with (run / 'app.out').open('w') as output:
        proc = subprocess.Popen(['nice', '-n', '10', sys.executable, '-B', str(ROOT / 'bench_app.py')],
                                cwd=run, env=env, stdout=output, stderr=output)
        try:
            wait_app(proc, run, stock)
            drm = rp.Drm()
            try:
                with open('/dev/input/event0', 'wb', buffering=0) as event:
                    track = 100
                    for phase, count, point, timeout in (
                        ('first', 1, (53, 207), 4),
                        ('cold', PAGES - 1, (752, 93), 3.0),
                        ('warm', PAGES - 1, (680, 93), 1.8),
                    ):
                        for i in range(count):
                            if phase == 'warm':
                                time.sleep(.15)
                            for attempt in range(2):
                                if proc.poll() is not None:
                                    raise RuntimeError(f'staged app exited: {proc.returncode}')
                                panel_state.check_grab(True)
                                result = tap(drm, event, stock, candidate, point, track, timeout)
                                track += 1
                                print(json.dumps(dict(result, arm=arm, phase=phase, repeat=i, attempt=attempt,
                                                      mem_available_kib=verify_health(stock))), flush=True)
                                if result['page_changed']:
                                    break
                            else:
                                raise RuntimeError(f'{arm} {phase}: page did not change')
                            if arm in ('A1', 'B1') and i == 0:
                                (run / f'{phase}.raw').write_bytes(scanned(drm)[:])
            finally:
                for buffer in drm.maps.values():
                    buffer.close()
                os.close(drm.fd)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def main():
    stock = int(sys.argv[1])
    verify_health(stock, 72 * 1024)
    panel_state.normal(stock)
    # Binding the isolated fixture must succeed before touching the deployed app.
    proxy = ThreadingHTTPServer(('127.0.0.1', 7199), FixtureHandler)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    try:
        subprocess.run(['sh', 'app.sh', 'stop'], cwd=DEPLOYED, check=True, timeout=15)
        for _ in range(20):
            if panel_state.deployed_processes() == ([], []):
                panel_state.check_openers(stock)
                break
            time.sleep(.25)
        else:
            raise RuntimeError('Deployed app remained active after stop')
        for arm in ('A1', 'B1', 'B2', 'A2'):
            run_arm(arm, stock)
    finally:
        proxy.server_close()
        subprocess.run(['sh', 'app.sh', 'start'], cwd=DEPLOYED, timeout=25)
        for _ in range(40):
            try:
                pid = panel_state.normal(stock)
                print(json.dumps({'restored': pid}), flush=True)
                break
            except (OSError, RuntimeError):
                time.sleep(.4)
        else:
            raise RuntimeError('Could not verify deployed panel restoration')


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, abort)
    signal.signal(signal.SIGINT, abort)
    main()
