"""Run the staged L8 correctness and paired scanout timing under an integ lock."""
import argparse
from contextlib import contextmanager
import ctypes as ct
import fcntl
from http.server import ThreadingHTTPServer
import json
import mmap
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import threading
import time
from urllib.request import ProxyHandler, build_opener
from zlib import crc32

import exercise
import files_detector as files_detector
import panel_l8_fixture as fixture
import panel_state as panel
import rp


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
RUNTIME = Path('/tmp/integ')
LOCK = Path('/tmp/panel.lock/owner')
BASE = 'http://127.0.0.1:7199'
OPENER = build_opener(ProxyHandler({}))
POINTS = {k: p for k, p in zip(('home', 'filament', 'files', 'controls', 'settings'),
                              ((52, 48), (52, 126), (52, 205), (52, 286), (52, 442)))}
PAGE = {(False, 0): (680, 86), (False, 1): (748, 86),
        (True, 0): (680, 93), (True, 1): (748, 93)}
APP_PID = RUNTIME / 'app.pid'
TICKS = os.sysconf('SC_CLK_TCK')
IDLE_SECONDS = 60
LOADER_KEYS = ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'PYTHONPATH')
VENDOR_LIBRARY_PATH = '/ac_lib/lib/third_lib'
NATIVE_LIBRARIES = ('libavutil.so', 'libswscale.so', 'libdrm.so', 'libpng16.so', 'libc.so', 'libuClibc-')
loader_overrides = {}


def metric(kind, **fields):
    with (ROOT / 'metrics.jsonl').open('a') as out:
        print(json.dumps(dict(kind=kind, t=time.monotonic(), **fields)), file=out)


def available():
    with open('/proc/meminfo') as stats:
        return int(next(line.split()[1] for line in stats if line.startswith('MemAvailable:')))


def health(stock, app=None, floor=60 * 1024):
    panel.stock_paused(stock)
    free = available()
    if free <= floor:
        raise RuntimeError(f'MemAvailable {free} KiB reached the {floor} KiB floor')
    rss = None
    if app is not None:
        with open(f'/proc/{app}/status') as status:
            rss = int(next(line.split()[1] for line in status if line.startswith('VmRSS:')))
    return dict(rss_kib=rss, mem_available_kib=free)


def ticks(pid):
    fields = panel.process(pid)
    return int(fields[11]) + int(fields[12])


def thread_ticks(pid):
    tasks = Path(f'/proc/{pid}/task')
    samples = []
    for task in tasks.iterdir():
        try:
            name, stat = (task / 'stat').read_text().rsplit(') ', 1)
        except (FileNotFoundError, ProcessLookupError):
            continue
        fields = stat.split()
        samples.append(dict(tid=int(task.name), name=name.split('(', 1)[1],
                            start_ticks=int(fields[19]), nice=int(fields[16]),
                            cpu_ticks=int(fields[11]) + int(fields[12])))
    return samples


def camera_running():
    for line in subprocess.check_output(['ps'], text=True).splitlines():
        fields = line.split()
        if len(fields) > 4 and Path(fields[4]).name == 'mjpg_streamer':
            return int(fields[0])
    raise RuntimeError('Camera streamer is missing; leave the panel untouched')


def abort(*_):
    raise TimeoutError('Panel time limit or signal reached')


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def config(path, data):
    exercise.atomic(str(path), json.dumps(data))


def assert_clean(run):
    diagnostics = 0
    for path in (run / 'app.out', run / 'app.log'):
        if not path.is_file():
            continue
        handled_record = False
        counted = False
        for line in path.read_bytes().splitlines():
            if line[:4].isdigit() and line[4:5] == b'-':
                handled_record = any(marker in line for marker in (
                    b'ui.files WARNING Files scaler lookup ', b'ui.files WARNING Files native scaler failed ',
                    b'ui.files WARNING Files thumbnail ', b'ui WARNING Thumbnail decoder lookup ',
                    b'ui WARNING Cannot cache thumbnail '))
                counted = False
            if b'Exception ignored from cffi callback' in line or b'EVIOCGRAB' in line:
                raise RuntimeError(f'App error in {path}')
            if line.startswith(b'Traceback'):
                if not handled_record:
                    raise RuntimeError(f'Unexpected app traceback in {path}')
                if not counted:
                    diagnostics += 1
                    counted = True
    if diagnostics:
        metric('handled_thumbnail_diagnostics', run=run.name, tracebacks=diagnostics)


def wait_ready(check, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(.10)
    raise TimeoutError('Readiness deadline expired')


def proxy_ready():
    try:
        with OPENER.open(BASE + '/bench-ready', timeout=.12) as response:
            return json.load(response) == {'fake': True}
    except (OSError, ValueError):
        return False


def app_command(correctness):
    return [sys.executable, '-B', str(TOOLS / 'probe.py') if correctness else 'main.py']


def exercise_command():
    return [sys.executable, '-B', str(TOOLS / 'exercise.py')]


def restore_command(source):
    return [sys.executable, '-B', str(ROOT / source / 'kms_restore.py')]


def loader_environment(source=None):
    env = dict(os.environ)
    for key, value in loader_overrides.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    if source is not None and (ROOT / source / 'vendor-library-path').is_file():
        inherited = env.get('LD_LIBRARY_PATH')
        env['LD_LIBRARY_PATH'] = f'{inherited}:{VENDOR_LIBRARY_PATH}' if inherited else VENDOR_LIBRARY_PATH
    return env


def native_library_paths(pid):
    with open(f'/proc/{pid}/maps') as maps:
        paths = {fields[5] for line in maps if len(fields := line.split(None, 5)) == 6
                 and fields[5].startswith('/')}
    return sorted(path.strip() for path in paths if Path(path).name.startswith(NATIVE_LIBRARIES))


def symbol_commands():
    probe = str(TOOLS / 'symbols.py')
    lvgl = '/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/lvgl-arm-linux-uclibc.so'
    return [('isolated', ['python3', '-I', '-B', probe]),
            ('app-context worker', ['python3', '-B', probe, '--app-env', lvgl, 'libdrm.so.2',
                                    str(ROOT / 'l8-kms/fx_snapshot.so'), str(TOOLS / 'libinstant_fx.so'),
                                    str(TOOLS / 'ui_transition.so')])]


def diagnose_symbols():
    start = time.monotonic()
    with (ROOT / 'symbols.log').open('w') as out:
        for variant, command in symbol_commands():
            print(f'[{variant}]', file=out, flush=True)
            remaining = 2.8 - (time.monotonic() - start)
            if remaining <= 0:
                print('Probe time budget exhausted', file=out, flush=True)
                break
            env = os.environ if variant == 'isolated' else loader_environment('l8-kms')
            try:
                result = subprocess.run(command, env=env, stdout=out, stderr=out,
                                        timeout=min(1.4, remaining), cwd=ROOT)
                print(f'Exit status {result.returncode}', file=out, flush=True)
            except subprocess.TimeoutExpired as error:
                print(f'{type(error).__name__} {error!r}', file=out, flush=True)
    metric('symbols', seconds=time.monotonic() - start)


@contextmanager
def launch(source, name, priority, stock, owner, correctness=False):
    run = ROOT / 'bench-results' / name
    run.mkdir(parents=True)
    os.chdir(run)
    fixture.CONFIG = run / 'fake.json'
    config(fixture.CONFIG, dict(status=exercise.STATUS, metrics=not correctness))
    (run / 'source').write_text(source)
    APP_PID.unlink(missing_ok=True)
    env = dict(loader_environment(source), KOBRA_MOONRAKER=BASE, NO_PROXY='127.0.0.1', no_proxy='127.0.0.1',
               KOBRA_APP_PID_PATH=str(APP_PID), KOBRA_LOG_PATH=str(run / 'app.log'),
               KOBRA_BENCH_RUN=str(run), KOBRA_BENCH_OWNER=owner,
               KOBRA_FBCON_STATE=str(RUNTIME / 'fbcon'), KOBRA_PERF='0', KOBRA_LVGL_STOCK='1',
               KOBRA_INSTANT_NAV_EFFECT='cut', KOBRA_DIM_AFTER='1800', TZ='EST5EDT,M3.2.0,M11.1.0',
               KOBRA_INTEG_FIXTURE_GCODES=str(ROOT / 'gcodes'))
    for key in ('KOBRA_TAB', 'KOBRA_DEMO', 'KOBRA_RESTORE_NICE', 'KOBRA_HOTPATH_TUNING',
                'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_INSTANT_NAV', 'KOBRA_PROFILE_STARTUP'):
        env.pop(key, None)
    with (run / 'app.out').open('w') as output:
        launched = time.monotonic()
        proc = subprocess.Popen(['nice', '-n', str(priority), *app_command(correctness)],
                                cwd=ROOT / source, env=env, stdout=output, stderr=output)
        try:
            drm = None
            waiting_for = 'app-ready and PID files'

            def ready():
                nonlocal drm, waiting_for
                if proc.poll() is not None:
                    raise RuntimeError(f'{name} exited before readiness, status {proc.returncode}')
                health(stock)
                if not ((run / 'app.ready').exists() and APP_PID.exists()):
                    return None
                fb, allocator, _ = rp.fbid()
                waiting_for = 'a candidate KMS framebuffer'
                if not fb or not allocator or 'fbcon' in allocator:
                    return None
                waiting_for = 'connected Home dot on scanout'
                if drm is None:
                    drm = ActiveDrm()
                fb = drm.current()
                if not home_connected(drm._map(fb)):
                    return None
                return fb, allocator

            try:
                fb, allocator = wait_ready(ready)
            except TimeoutError as error:
                raise MeasurementError(f'{name} timed out waiting for {waiting_for}') from error
            finally:
                if drm is not None:
                    close_drm(drm)
            if APP_PID.read_text().strip() != str(proc.pid) or int(panel.process(proc.pid)[16]) != priority:
                raise RuntimeError(f'{name} PID or nice verification failed')
            panel.check_openers(stock, proc.pid)
            metric('started', run=name, source=source, nice=priority, fb=fb, allocator=allocator,
                   launch_to_scanout_ms=(time.monotonic() - launched) * 1000,
                   **health(stock, proc.pid))
            metric('native_libraries', run=name, phase='ready', paths=native_library_paths(proc.pid))
            yield proc.pid, run
            metric('native_libraries', run=name, phase='measured', paths=native_library_paths(proc.pid))
        finally:
            stop(proc)
            with (run / 'kms-restore.log').open('w') as out:
                subprocess.run(restore_command(source),
                               env=env, stdout=out, stderr=out, timeout=6, check=True)
            APP_PID.unlink(missing_ok=True)
            assert_clean(run)
            panel.stopped(stock)


def arm_plan(base, candidate, third, third_source, followup=False, idle_attribution=False):
    if followup:
        plan = [('B1', 'l8', candidate, True), ('C1', third_source, third, True),
                ('C2', third_source, third, idle_attribution), ('B2', 'l8', candidate, False)]
        if not idle_attribution:
            plan.append(('A2', 'ready', base, False))
        return plan
    arms = [('A', 'ready', base), ('B', 'l8', candidate)]
    if third is not None:
        arms.append(('C', third_source, third))
    return [(f'{arm}{block}', source, nice, block == 1)
            for block, order in ((1, arms), (2, arms[1:] + arms[:1])) for arm, source, nice in order]


def spans(x, y, w, h, stride):
    return [slice(((479 - row) * 800 + (800 - x - w)) * 4,
                  ((479 - row) * 800 + (800 - x)) * 4) for row in range(y, y + h, stride)]


def signature(raw, strips):
    signature = 0
    for strip in strips:
        signature = crc32(raw[strip], signature)
    return signature


def offset(x, y):
    return ((479 - y) * 800 + 799 - x) * 4


def home_connected(raw):
    blue, green, red = raw[offset(129, 30):offset(129, 30) + 3]
    return green >= 110 and green >= max(red, blue) + 24


def close_drm(drm):
    for mapping in drm.maps.values():
        mapping.close()
    os.close(drm.fd)


# Stable heading pixels identify the completed navigation flip, including blank Home.
# Exclude press feedback, Home previews and live values from the destination sample.
CONTENT = spans(110, 15, 195, 28, 2)


class ActiveDrm(rp.Drm):
    def _map(self, fb):
        try:
            return super()._map(fb)
        except (OSError, RuntimeError, ValueError):
            # GETFB can provide a PRIME-only handle for Instant-nav's CMA snapshots.
            command = rp.FbCmd(fb_id=fb)
            fcntl.ioctl(self.fd, 0xC01C64AD, command)
            shared = ct.c_int()
            self.lib.drmPrimeHandleToFD.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
            try:
                if self.lib.drmPrimeHandleToFD(self.fd, command.handle, os.O_CLOEXEC, ct.byref(shared)):
                    raise OSError(ct.get_errno(), f'Cannot map active KMS framebuffer {fb}')
                try:
                    self.maps[fb] = mmap.mmap(shared.value, command.pitch * command.height, prot=mmap.PROT_READ)
                finally:
                    os.close(shared.value)
            finally:
                fcntl.ioctl(self.fd, 0x40086409, struct.pack('=II', command.handle, 0))
            return self.maps[fb]


def open_touch():
    return open('/dev/input/event0', 'wb', buffering=0)


class Scanout:
    def __init__(self):
        self.drm = ActiveDrm()
        self.event = open_touch()
        self.track = 0
        self.thumbs_ready = True

    def close(self):
        self.event.close()
        close_drm(self.drm)

    def sample(self, press=()):
        fb = self.drm.current()
        raw = self.drm._map(fb)  # Fail on an inaccessible KMS page rather than read fb0.
        return time.monotonic(), fb, signature(raw, CONTENT), signature(raw, press), raw

    def tap(self, point, expected=None, initial=None, timeout=1.6, press=False, files=None, cards_only=False,
            expected_thumbs=None):
        self.track += 1
        zone = spans(20, max(1, point[1] - 25), 64, 50, 3) if press else ()
        _, _, start_content, start_press, raw = self.sample(zone)
        if files is not None:
            prior_pager = files_detector.pager_signature(raw, files)
            prior_titles, prior_thumbs = files_detector.signatures(raw, files)
        if initial is not None and start_content != initial:
            Path('unexpected-initial.raw').write_bytes(raw[:])
            raise MeasurementError(f'Wrong screen before tap at {point}: {start_content} != {initial}')
        down = time.monotonic()
        rp.touch(self.event, *point, True, self.track)
        first, released, result, previous, gap = None, None, None, down, 0.0
        files_first = cards_down = cards_fb = None
        try:
            while time.monotonic() < down + timeout:
                if released is None and time.monotonic() >= down + .055:
                    released = time.monotonic()
                    rp.touch(self.event, *point, False, 0)
                now, fb, content, feedback, raw = self.sample(zone)
                gap = max(gap, now - previous)
                previous = now
                if press and first is None and released is None and feedback != start_press:
                    first = now
                if released is None:
                    time.sleep(.002)
                    continue
                if files is not None:
                    pager = files_detector.pager_signature(raw, files)
                    titles, thumbnails = files_detector.signatures(raw, files)
                    advanced = pager != prior_pager and titles != prior_titles
                    destination = advanced and (expected is None or titles == expected)
                    if advanced and (expected_thumbs is None or destination) and files_first is None:
                        files_first = (now - released) * 1000
                        cards_down = (now - down) * 1000
                        cards_fb = fb
                    six_ready = all(files_detector.bright(a) and a != b for a, b in zip(thumbnails, prior_thumbs))
                    if expected_thumbs is not None:
                        six_ready = six_ready and thumbnails == expected_thumbs
                    complete = destination and (cards_only or six_ready)
                else:
                    complete = content == expected if expected is not None else content != start_content
                if complete:
                    result = dict(first_ms=(first - down) * 1000 if first is not None else None,
                                  destination_ms=(now - released) * 1000, down_ms=(now - down) * 1000,
                                  fb=fb, max_sample_gap_ms=gap * 1000)
                    if files is not None:
                        result.update(cards_ms=files_first, cards_down_ms=cards_down, cards_fb=cards_fb,
                                      page_changed=True)
                        if not six_ready:
                            result['destination_ms'] = result['down_ms'] = None
                    break
                time.sleep(.002)
        finally:
            if released is None:
                rp.touch(self.event, *point, False, 0)
        if expected_thumbs is not None and result is None and cards_down is not None:
            return dict(cards_ms=files_first, cards_down_ms=cards_down, cards_fb=cards_fb,
                        destination_ms=None, down_ms=None,
                        max_sample_gap_ms=gap * 1000, page_changed=True)
        return result

    def settle(self, thumbs=None, selected=None, *, allow_missing_thumbs=False, early_thumb_floor=None):
        end = time.monotonic() + 6
        stable = None
        last_conditions = None
        while time.monotonic() < end:
            now, fb, content, _, raw = self.sample()
            thumbnail_pixels = [list(raw[position:position + 3]) for position in (thumbs or ())]
            bright = [max(pixel) > 90 for pixel in thumbnail_pixels]
            x, y = POINTS[selected]
            rail_pixel = list(raw[offset(x - 36, y):offset(x - 36, y) + 3])
            selected_ok = max(rail_pixel) > 38
            if stable is None or stable[0] != content:
                stable = content, now
            stable_ms = (now - stable[1]) * 1000
            stable_ok = stable_ms >= 180
            conditions = selected_ok, stable_ok, *bright
            if conditions != last_conditions:
                metric('calibration', run=Path.cwd().name, selected=selected, fb=fb, signature=content,
                       rail_pixel=rail_pixel, selected_ok=selected_ok, stable_ms=stable_ms, stable_ok=stable_ok,
                       thumbnail_pixels=thumbnail_pixels, thumbnail_bright=bright, mem_available_kib=available())
                last_conditions = conditions
            if selected_ok and stable_ok and all(bright):
                return content
            if (allow_missing_thumbs and early_thumb_floor is not None and selected_ok and stable_ok
                    and available() < early_thumb_floor):
                self.thumbs_ready = False
                metric('calibration_cards_only', run=Path.cwd().name, selected=selected,
                       thumbnail_bright=bright, mem_available_kib=available())
                return content
            time.sleep(.025)
        Path(f'calibration-{selected}-timeout.raw').write_bytes(raw[:])
        metric('calibration_timeout', run=Path.cwd().name, selected=selected, fb=fb, signature=content,
               rail_pixel=rail_pixel, selected_ok=selected_ok, stable_ms=stable_ms, stable_ok=stable_ok,
               thumbnail_pixels=thumbnail_pixels, thumbnail_bright=bright, mem_available_kib=available())
        if allow_missing_thumbs and selected_ok and stable_ok:
            self.thumbs_ready = False
            return content
        raise MeasurementError(f'Scanout calibration failed for {selected}: conditions {conditions}')


def thumbs(candidate):
    xs = (220, 447, 671)
    ys = (174, 344) if candidate else (161, 331)
    return [((479 - y) * 800 + 799 - x) * 4 for y in ys for x in xs]


class MeasurementError(RuntimeError):
    pass


def measure(stock, pid, name, source, idle):
    panel.check_grab(True)
    reader = Scanout()
    try:
        candidate = source != 'ready'
        views = {'home': reader.settle(selected='home')}
        warm_thumbs = thumbs(candidate)
        early_thumb_floor = 72 * 1024 if source in ('ready', 'l8') else None
        pages, page_titles = {}, {}
        for view in ('filament', 'files', 'controls', 'settings'):
            reader.tap(POINTS[view])
            views[view] = reader.settle(warm_thumbs if view == 'files' else None, selected=view,
                                        allow_missing_thumbs=view == 'files', early_thumb_floor=early_thumb_floor)
            if os.environ.get('KOBRA_DRY_APP_ASSETS'):
                Path(f'calibration-{view}.raw').write_bytes(reader.sample()[-1][:])
            if view == 'files':
                pages[0] = views[view]
                page_titles[0], _ = files_detector.signatures(reader.sample()[-1], candidate)
                reader.tap(PAGE[candidate, 1], files=candidate, cards_only=not reader.thumbs_ready)
                pages[1] = reader.settle(warm_thumbs, selected='files', allow_missing_thumbs=True,
                                         early_thumb_floor=early_thumb_floor)
                page_titles[1], _ = files_detector.signatures(reader.sample()[-1], candidate)
                reader.tap(PAGE[candidate, 0], page_titles[0], files=candidate, cards_only=not reader.thumbs_ready)
        if len(set(views.values())) != len(views) or len(set(page_titles.values())) != 2:
            raise MeasurementError('Reference screens are not distinct')
        reader.tap(POINTS['home'])
        views['home'] = reader.settle(selected='home')
        if idle:
            start = time.monotonic()
            cpu = ticks(pid)
            metric('idle_threads', run=name, second=0, ticks_per_second=TICKS, threads=thread_ticks(pid))
            for second in range(1, IDLE_SECONDS + 1):
                time.sleep(max(0, start + second - time.monotonic()))
                metric('idle_health', run=name, **health(stock, pid), second=second,
                       threads=thread_ticks(pid))
            duration = time.monotonic() - start
            metric('idle', run=name, seconds=duration, cpu_pct=100 * (ticks(pid) - cpu) / TICKS / duration)
            views['home'] = reader.settle(selected='home')
        order = ('filament', 'files', 'controls', 'settings', 'home') * 2 + ('filament', 'home')
        before = 'home'
        for index, target in enumerate(order):
            result = reader.tap(POINTS[target], views[target], views[before], press=True)
            metric('tab', run=name, index=index, target=target, result=result, **health(stock, pid))
            if result is None:
                _, _, observed, _, raw = reader.sample()
                Path(f'tab-{target}-failure.raw').write_bytes(raw[:])
                metric('unexpected_tab', run=name, target=target, expected=views[target], observed=observed)
                raise MeasurementError(f'{name}: destination {target} was not scanned out')
            before = target
            time.sleep(.10)
        if reader.tap(POINTS['files'], pages[0]) is None:
            raise MeasurementError(f'{name}: warm Files did not open')
        for index in range(12):
            page = 1 - index % 2
            result = reader.tap(PAGE[candidate, page], page_titles[page], pages[1 - page], files=candidate,
                                cards_only=not reader.thumbs_ready)
            metric('files', run=name, index=index, page=page, result=result, **health(stock, pid))
            if result is None:
                raise MeasurementError(f'{name}: page {page} was not scanned out')
            time.sleep(.12)
    finally:
        reader.close()


def restore(stock):
    with (ROOT / 'restore.log').open('a') as log:
        subprocess.run(['sh', 'app.sh', 'start'], cwd=panel.DEPLOYED, stdin=subprocess.DEVNULL,
                       stdout=log, stderr=log, timeout=20, check=False)
    end = time.monotonic() + 32
    while time.monotonic() < end:
        panel.stock_paused(stock)
        try:
            pid = panel.normal(stock)
        except (OSError, RuntimeError):
            time.sleep(1)
        else:
            print(f'Deployed app restored (PID {pid})', flush=True)
            return
    raise RuntimeError('Deployed app did not return; retaining lock for recovery')


def preflight(owner, stock):
    if ROOT.parent != Path('/useremain/tmp/integ') or LOCK.read_text().strip() != owner:
        raise RuntimeError('The exact integ lock and flash staging path are required')
    health(stock, floor=70 * 1024)
    deployed = panel.normal(stock)
    env = dict(entry.split(b'=', 1) for entry in (Path('/proc') / str(deployed) / 'environ').read_bytes().split(b'\0')
               if b'=' in entry)
    for key in LOADER_KEYS:
        value = env.get(os.fsencode(key))
        loader_overrides[key] = os.fsdecode(value) if value is not None else None
    metric('camera', pid=camera_running())
    with OPENER.open('http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state', timeout=2) as response:
        status = json.load(response)['result']['status']
    if status['print_stats']['state'] not in {'standby', 'complete', 'cancelled'} or status['webhooks']['state'] != 'ready':
        raise RuntimeError('Real printer must be idle before swapping the UI')
    if kernel_failed():
        raise RuntimeError('Kernel oops before test, leave the panel untouched')


def kernel_failed():
    kernel = subprocess.check_output(['dmesg'], text=True)
    return any(bad in kernel for bad in ('Oops', 'Internal error'))


def stop_deployed(stock):
    subprocess.run(['sh', 'app.sh', 'stop'], cwd=panel.DEPLOYED, timeout=16, check=True)
    panel.stopped(stock)


def serve_proxy():
    return ThreadingHTTPServer(('127.0.0.1', 7199), fixture.Handler)


def correctness(source, priority, stock, owner):
    with launch(source, 'correctness', priority, stock, owner, correctness=True) as (pid, run):
        trial = subprocess.Popen(exercise_command(), cwd=run)
        try:
            deadline = time.monotonic() + 106
            while trial.poll() is None and time.monotonic() < deadline:
                metric('correctness_health', **health(stock, pid))
                time.sleep(.5)
            if trial.poll() != 0:
                raise RuntimeError('65-assertion correctness suite failed or exceeded its time budget')
        finally:
            stop(trial)
        count = len((run / 'verified.jsonl').read_text().splitlines())
        if count != 65:
            raise RuntimeError(f'Expected 65 correctness assertions, got {count}')
        print('Verified 65 correctness assertions', flush=True)


def run_session(args):
    owner, stock = args.owner, args.stock
    preflight(owner, stock)
    RUNTIME.mkdir(exist_ok=True)
    with serve_proxy() as proxy:
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        wait_ready(proxy_ready)
        for sig in (signal.SIGALRM, signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, abort)
        signal.alarm(max(1, 405 - (int(time.time()) - int(owner.split()[-1]))))
        try:
            (ROOT / 'swap-started').touch()
            stop_deployed(stock)
            diagnose_symbols()
            failed_runs = []
            plan = arm_plan(args.base_nice, args.ui_nice, args.third_nice, args.third_source,
                            args.followup, args.idle_attribution)
            for name, source, priority, idle in plan:
                if args.followup and name == 'A2' and time.time() - int(owner.split()[-1]) > 270:
                    metric('skipped', run=name, reason='Preserve time for correctness and restore')
                    continue
                camera_running()
                try:
                    with launch(source, name, priority, stock, owner) as (pid, _):
                        measure(stock, pid, name, source, idle)
                except MeasurementError as error:
                    failed_runs.append(name)
                    metric('run_failed', run=name, error=str(error))
                    print(f'{name}: {error}', flush=True)
            correctness(args.third_source, args.ui_nice, stock, owner)
            if kernel_failed():
                raise RuntimeError('Kernel oops detected during hold')
            if failed_runs:
                raise MeasurementError(f'Incomplete timing blocks: {failed_runs}')
        finally:
            signal.alarm(0)
            for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            proxy.shutdown()
            restore(stock)
            (ROOT / 'restored').touch()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('owner')
    parser.add_argument('stock', type=int)
    parser.add_argument('--base-nice', type=int, choices=range(20), default=10)
    parser.add_argument('--ui-nice', type=int, choices=range(20), default=10)
    parser.add_argument('--third-nice', type=int, choices=range(20))
    parser.add_argument('--third-source', choices=('l8', 'l8-kms'), default='l8')
    parser.add_argument('--followup', action='store_true')
    parser.add_argument('--idle-attribution', action='store_true')
    run_session(parser.parse_args())


if __name__ == '__main__':
    main()
