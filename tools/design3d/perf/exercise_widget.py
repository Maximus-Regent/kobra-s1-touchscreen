"""Panel gestures, evidence captures, and timing within the running test app."""
import json
import os
import signal
import statistics
import sys
import threading
import time
import zlib
from pathlib import Path
from urllib.request import urlopen

from cold_profile import evict_rest_data
from fake_moon import server
from panel_input import Framebuffer, Touch


RESULTS = Path(os.environ['KOBRA_RESULTS'])
OWNER_COLORS = ('FFFFFF', '9EA6B4', '212721', '0086D6')


def overlay(light='on', color='FFFFFF'):
    data = {'light': light, 'status': {'print_stats': {'state': 'standby'}}}
    if color is not None:
        data['status']['mmu'] = {
            'gate_status': [1, 1, 1, 0], 'gate_material': ['PETG', 'PLA', 'PLA', 'PLA'],
            'gate_color': (color, *OWNER_COLORS[1:]), 'gate': 0, 'filament': 'Loaded', 'num_gates': 4,
        }
    Path('fake.new').write_text(json.dumps(data))
    Path('fake.new').replace('fake.json')


def metrics():
    proc = Path('/proc/self')
    status = {line.split(':', 1)[0]: int(line.split()[1]) for line in (proc / 'status').read_text().splitlines()
              if line.startswith(('VmRSS:', 'VmHWM:'))}
    return time.monotonic(), time.process_time(), status


def rows(stem='widget'):
    path = RESULTS / (stem + '-frames.log')
    lines = path.read_text().splitlines() if path.is_file() else []
    return [line.split() for line in lines if len(line.split()) == 7]


def wait_for(predicate, description, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.035)
    raise RuntimeError(f'Timed out waiting for {description}')


def wait_proxy(url):
    def ready():
        try:
            with urlopen(url + '/test-ready', timeout=.19) as reply:
                return reply.status == 200 and json.load(reply).get('ready') is True
        except (OSError, ValueError):
            return False

    wait_for(ready, 'fake Moonraker HTTP 200', timeout=20)
    print('Fake Moonraker is ready', flush=True)


def wait_app(stem):
    def ready():
        try:
            recorded_pid = Path(os.environ['KOBRA_PID_PATH']).read_text().strip()
        except OSError:
            return False
        return recorded_pid == str(os.getpid()) and rows(stem)

    wait_for(ready, 'app PID and first LVGL flush', timeout=20)
    print('App PID and first LVGL flush confirmed', flush=True)


def view(expected, stem='widget', timeout=8):
    def reached():
        recent = rows(stem)
        return recent[-1] if recent and recent[-1][1] == expected else None

    return wait_for(reached, expected, timeout)


def save_capture(pixels, name):
    if os.environ.get('KOBRA_TEST_SAMPLE') == '1':
        name = name.replace('home-printer-', 'home-printer-sample-', 1)
    compressor = zlib.compressobj(1)
    with (RESULTS / f'design3d-{name}.bgra.z').open('wb') as out:
        for start in range(0, len(pixels), 65536):
            out.write(compressor.compress(pixels[start:start + 65536]))
        out.write(compressor.flush())


def screenshot(fb, panel, name):
    with panel.frame_lock:
        save_capture(fb.memory, name)


def drag(touch, start, end):
    touch.frame(start, True)
    deadline = time.monotonic() + .10
    for i in range(1, 21):
        time.sleep(max(0, deadline + .4 * i / 20 - time.monotonic()))
        touch.frame(tuple(round(a + (b - a) * i / 20) for a, b in zip(start, end)))


def timed_scrub(touch, width, height):
    x, y = (104 + width // 12, 52 + height // 3)
    stride = max(1, width * 4 // 100)
    down = touch.frame((x, y), True)
    moved = 0
    period = 33_000_000
    start = down + 100_000_000
    end = down + 4_000_000_000
    try:
        step = 1
        while step <= 116:
            deadline = start + step * period
            time.sleep(max(0, deadline - time.monotonic_ns()) / 1e9)
            step = max(step, (time.monotonic_ns() - start) // period)
            if step > 116:
                break
            ramp = step % 40
            touch.frame((x + min(ramp, 40 - ramp) * stride, y))
            moved += 1
            step += 1
        time.sleep(max(0, end - time.monotonic_ns()) / 1e9)
    finally:
        up = touch.frame(None, False)
    return down, up, moved


def distinct_frames(start_ns, end_ns, phase, stem):
    previous = None
    count = 0
    for row in rows(stem):
        stamp = int(row[0])
        if stamp > end_ns:
            break
        if row[1] != 'home':
            continue
        if stamp < start_ns:
            previous = row[2]
        elif row[3] == phase and row[2] != previous:
            count += 1
            previous = row[2]
    return count


def save(name, result):
    (RESULTS / f'{name}.log').write_text(json.dumps(result, indent=2) + '\n')


def median_p90(samples):
    values = sorted(samples)
    return [statistics.median(values), values[(9 * len(values) - 1) // 10]] if values else None


def verify(fb, touch, panel, stem):
    view('home', stem=stem)
    first = next(row for row in rows(stem) if row[1] == 'home')
    hero = panel.turntable
    assert first[2] == '0' and first[3] == 'idle' and first[6] == 'True', first
    wait_for(lambda: hero.intro_start, 'intro after rest')
    intro_peak = metrics()[2]['VmRSS']
    deadline = hero.intro_start[0] + 8
    while hero.intro_end is None and time.monotonic() < deadline:
        intro_peak = max(intro_peak, metrics()[2]['VmRSS'])
        time.sleep(.05)
    assert hero.intro_end is not None and hero.frame == 0, 'boot intro did not reach rest'
    intro_duration = hero.intro_end[0] - hero.intro_start[0]
    intro_cpu = (hero.intro_end[1] - hero.intro_start[1]) * 100 / intro_duration
    presented = hero.intro_presented[:]
    spin = hero.intro_mode == 'spin'
    path_size = hero.assets.count if spin else min(25, hero.assets.count)
    assert presented, 'no intro frames were presented'
    path = [0, *presented] if spin else presented
    jumps = [(b - a) % hero.assets.count for a, b in zip(path, path[1:]) if a != b]
    intro_frames = len(jumps) + int(not spin)
    intro_shown = len(set(path))
    wait_for(lambda: hero.variant and hero.color == int(OWNER_COLORS[0], 16), 'loaded white filament and light on')
    time.sleep(.15)
    label = os.environ.get('KOBRA_TEST_METRIC_LABEL', stem)
    shots = os.environ.get('KOBRA_TEST_FINAL_SHOTS')
    idle_rss = metrics()[2]

    touch.frame((160, 58), True)
    try:
        wait_for(lambda: hero.pressed, 'hero press on unoccupied top strip', 1)
        top_strip_hit = True
    except RuntimeError:
        top_strip_hit = False
    finally:
        touch.frame(None, False)

    scrub_a = metrics()
    down, up, moved = timed_scrub(touch, hero.assets.width, hero.assets.height)
    scrub_b = metrics()
    drag_frames = distinct_frames(down, up, 'drag', stem)
    timings = dict(zip(('base_inflate_ms', 'mask_inflate_copy_ms', 'mask_load_ms', 'patch_load_ms'),
                       (median_p90(values) for values in zip(*hero.parts_ms))))
    result = dict(first_home=first, cold_init_ms=hero.init_ms, attach_ms=hero.first_attach_ms,
                  cold_init_plus_attach_ms=hero.init_ms + hero.first_attach_ms,
                  intro_mode=hero.intro_mode, intro_seconds=intro_duration, intro_fps=intro_frames / intro_duration,
                  intro_frames_shown=intro_shown, intro_frames_in_path=path_size, intro_max_jump=max(jumps, default=0),
                  intro_cpu_pct=intro_cpu, intro_tick_ms=panel.intro_ticks, intro_rebuild_ms=panel.intro_rebuilds,
                  intro_max_handler_ms=max(panel.intro_cycles, default=0),
                  intro_peak_sampled_rss_kib=intro_peak, rss_idle=idle_rss, rss_after_drag=scrub_b[2],
                  drag_cpu_pct=(scrub_b[1] - scrub_a[1]) * 100 / (scrub_b[0] - scrub_a[0]),
                  drag_fps=drag_frames * 1e9 / (up - down), drag_frames=drag_frames,
                  drag_input_moves=moved, top_strip_hits_hero=top_strip_hit,
                  frame_load_ms=median_p90(hero.samples_ms), cached_frame_samples=hero.cached_samples,
                  draw_and_flush_ms=median_p90(panel.draws_ms), draw_samples=len(panel.draws_ms),
                  measured_frame_samples=len(hero.samples_ms), filament_color=OWNER_COLORS[0],
                  **timings)
    save(label + '-metrics', result)
    assert drag_frames > 0, 'no frames presented during the timed drag'
    print(json.dumps(result), flush=True)
    expected = len(hero.samples_ms) if label.endswith('-cached') else 0
    assert hero.samples_ms and hero.cached_samples == expected, 'mixed live/cached measurements'
    if not shots:
        return

    y = 52 + hero.assets.height // 2
    drag(touch, (104 + hero.assets.width // 6, y), (104 + hero.assets.width * 9 // 10, y))
    screenshot(fb, panel, 'home-printer-drag')
    touch.frame(None, False)


def rest_evidence(fb, panel, stem):
    view('home', stem=stem)
    hero = panel.turntable
    wait_for(lambda: hero.ok and hero.intro_pending is None and hero.phase == 'idle' and hero.frame == 0,
             'rest after intro', timeout=10)
    mmu = panel.st().get('mmu') or {}
    real_state = {field: mmu.get(field) for field in ('filament', 'gate')}
    assert real_state == {'filament': 'Unknown', 'gate': -1}, real_state
    captures = {}
    for name, light, color in (
        ('rest-on', 'on', None), ('rest-off', 'off', None),
        ('white', 'on', 'FFFFFF'), ('red', 'on', 'E53935'),
    ):
        overlay(light, color)
        expected_color = int(color, 16) if color is not None else None
        wait_for(lambda: hero.ok and hero.frame == 0 and hero.phase == 'idle'
                 and hero.variant == (light == 'on') and hero.color == expected_color,
                 f'{name} applied', timeout=10)
        time.sleep(.15)
        screenshot(fb, panel, f'home-printer-{name}')
        captures[name] = dict(light=light, color=color, from_cache=hero.from_cache)
    save('widget-evidence', dict(real_mmu=real_state, captures=captures))


def intro_tap(fb, touch, panel):
    view('home', stem='widget-tap')
    hero = panel.turntable

    def press_on_rendered_intro():
        if not panel.frame_lock.acquire(blocking=False):
            return None
        try:
            if hero.phase != 'intro' or not hero.frame or not hero.intro_presented:
                return None
            frame = hero.frame
            pixels = bytes(fb.memory)
            return touch.frame((712, 347), True), frame, pixels
        finally:
            panel.frame_lock.release()

    stamp, frame, pixels = wait_for(press_on_rendered_intro, 'rendered intro frame for tap')
    try:
        wait_for(lambda: panel.finger, 'LVGL to receive the tap press', timeout=2)
    finally:
        released = touch.frame(None, False)
    view('filament', stem='widget-tap', timeout=4)
    first = next(row for row in rows('widget-tap') if row[1] == 'filament' and int(row[0]) >= stamp)
    result = dict(phase_at_tap='intro', frame_at_tap=frame, press_to_screen_ms=(int(first[0]) - stamp) / 1e6,
                  release_to_screen_ms=(int(first[0]) - released) / 1e6,
                  selected_slot=panel.sel_slot + 1,
                  animation_stopped=hero.timer is None and hero.motion is None)
    assert result['selected_slot'] == 2 and result['animation_stopped'], result
    save('widget-tap-metrics', result)
    print(json.dumps(result), flush=True)
    save_capture(pixels, 'home-printer-intro')
    screenshot(fb, panel, 'home-printer-intro-tap')


def exercise(mode, cancelled, contact):
    stem = 'widget' if mode == 'widget' else 'widget-' + mode
    os.environ['KOBRA_TEST_STEM'] = stem
    if mode == 'fallback':
        os.environ['KOBRA_HERO_DIR'] = '/tmp/design3d/missing-hero-test'
    ready = threading.Event()

    def startup_deadline():
        if not ready.wait(20):
            print('Timed out waiting for app PID and first LVGL flush', flush=True)
            os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=startup_deadline, daemon=True).start()
    from widget_app import PanelApp

    panel = PanelApp()
    done = threading.Event()
    errors = []
    lock_owner = Path(os.environ.get('KOBRA_LOCK_OWNER', '/tmp/panel.lock/owner'))
    owner = lock_owner.read_text()
    pid_path = Path(os.environ['KOBRA_PID_PATH'])

    def verify_input():
        if (lock_owner.read_text() != owner
                or pid_path.read_text().strip() != str(os.getpid())
                or os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199'):
            raise RuntimeError('synthetic touch no longer targets the locked fake-Moonraker app')

    class TestTouch(Touch):
        def __exit__(self, *exc):
            try:
                if self.down:
                    self.frame(None, False)
            finally:
                self.device.close()

        def frame(self, point, down=None):
            if cancelled.is_set() and down is not False:
                raise InterruptedError('panel test cancelled')
            return super().frame(point, down)

    def test():
        try:
            wait_app(stem)
            ready.set()
            with Framebuffer() as fb:
                if mode in ('baseline', 'fallback'):
                    row = view('home', stem=stem)
                    assert row[6] == 'False'
                    time.sleep(3)
                    if mode == 'fallback':
                        screenshot(fb, panel, 'home-hero-missing')
                    print(f'{mode} Home RSS', metrics()[2], flush=True)
                    save(stem + '-metrics', metrics()[2])
                elif mode == 'cold':
                    row = view('home', stem=stem)
                    hero = panel.turntable
                    assert row[6] == 'True'
                    result = dict(init_ms=hero.init_ms, attach_ms=hero.first_attach_ms,
                                  init_plus_attach_ms=hero.init_ms + hero.first_attach_ms)
                    if hero.cold_profile is not None:
                        assert hero.variant and hero.color is None and hero.frame == 0
                        result['profile'] = hero.cold_profile.samples
                    save(os.environ.get('KOBRA_TEST_METRIC_LABEL', stem) + '-metrics', result)
                    print(json.dumps(result), flush=True)
                elif mode == 'evidence':
                    rest_evidence(fb, panel, stem)
                else:
                    with TestTouch(verify_input) as touch:
                        contact.append(touch)
                        try:
                            if mode == 'tap':
                                intro_tap(fb, touch, panel)
                            else:
                                verify(fb, touch, panel, stem)
                        finally:
                            contact.clear()
        except Exception as exc:
            errors.append(exc)
        finally:
            done.set()

    controller = threading.Thread(target=test, daemon=True)
    controller.start()
    panel.run_until(done)
    controller.join()
    if errors:
        raise errors[0]


def main():
    lock_owner = Path(os.environ.get('KOBRA_LOCK_OWNER', '/tmp/panel.lock/owner'))
    if lock_owner.read_text().split()[0] != 'design3d':
        raise RuntimeError('requires the design3d panel lock')
    if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
        raise RuntimeError('requires fake Moonraker')
    mode = sys.argv[1] if len(sys.argv) == 2 else 'cache'
    if mode not in ('cache', 'baseline', 'fallback', 'tap', 'cold', 'evidence'):
        raise ValueError(f'unknown test mode {mode}')
    cancelled = threading.Event()
    contact = []

    def stop(signum, _frame):
        cancelled.set()
        for touch in contact[:]:
            if touch.down:
                touch.frame(None, False)
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    if mode == 'cold':
        evict_rest_data(Path(os.environ['KOBRA_HERO_DIR']))
        print('Evicted manifest and rest-frame file data with POSIX_FADV_DONTNEED', flush=True)
    overlay(color=None if mode == 'evidence' else 'FFFFFF')
    with server() as proxy:
        worker = threading.Thread(target=proxy.serve_forever, daemon=True)
        worker.start()
        try:
            wait_proxy('http://127.0.0.1:7199')
            exercise(mode, cancelled, contact)
        finally:
            proxy.shutdown()
            worker.join()


if __name__ == '__main__':
    main()
