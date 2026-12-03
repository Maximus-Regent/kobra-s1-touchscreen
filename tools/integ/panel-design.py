"""Capture r5 scanout and the boot handoff while holding the integ panel lease."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from zlib import compress, crc32

import panel_l8 as panel


ROOT = panel.ROOT
SOURCE = ROOT / 'l8-kms'
CAPTURES = ROOT / 'design-captures'
RUN = ROOT / 'design-run'
CONFIG = RUN / 'capture.json'
SIZE = 800 * 480 * 4
PROXY_PORT = 7199


def save_frame(name, pixels):
    if len(pixels) != SIZE:
        raise RuntimeError(f'{name}: expected a full 800×480 scanout')
    (CAPTURES / (name + '.bgra.z')).write_bytes(compress(pixels, 1))
    print(f'Captured {name}', flush=True)


def capture_state(name, *, timeout=5):
    observed = RUN / 'frame.observed'
    request = RUN / 'frame.request'
    observed.unlink(missing_ok=True)
    panel.exercise.atomic(str(request), name)
    end = time.monotonic() + timeout
    error = 'app did not return an observation'
    while time.monotonic() < end:
        if not request.is_file() and observed.is_file():
            state = json.loads(observed.read_text())
            if state['name'] == name and state['ready']:
                if not state['error']:
                    return state
                error = state['error']
                observed.unlink()
                panel.exercise.atomic(str(request), name)
        time.sleep(.085)
    raise RuntimeError(f'{name}: {error}')


def capture(reader, name):
    observation = capture_state(name)
    pixels, fb = scanout_frame(reader, name, observation)
    save_frame(name, pixels)
    panel.metric('design_capture', name=name, framebuffer=fb)


def scanout_frame(reader, name, observation):
    fb = reader.current()
    if fb not in observation['owned']:
        raise RuntimeError(f'{name}: active CRTC framebuffer {fb} is outside candidate pages')
    return reader._map(fb)[:], fb


def run_plan(stock, pid):
    plan = (ROOT / 'design-plan.txt').read_text().splitlines()
    reader = panel.ActiveDrm()
    event = panel.open_touch()
    remembered = None
    try:
        for line in plan:
            if not line or line.startswith('#'):
                continue
            command, _, data = line.partition(' ')
            if command == 'fake':
                panel.config(CONFIG, json.loads(data))
            elif command == 'wait':
                time.sleep(float(data))
            elif command == 'shot':
                capture(reader, data)
            elif command == 'remember_frame':
                remembered = crc32(reader._map(reader.current()))
            elif command == 'assert_frozen':
                if remembered is None or crc32(reader._map(reader.current())) != remembered:
                    raise RuntimeError('Pixels changed under the open Tune dialog')
                panel.metric('design_assertion', name='Tune backdrop stays frozen')
            elif command in ('tap', 'tap_expected', 'capture_hold', 'wake'):
                x, y, *names = data.split()
                x, y = int(x), int(y)
                if command == 'capture_hold':
                    observation = capture_state(names[0])
                if command == 'wake' and (RUN / 'brightness').read_text() != '70':
                    raise RuntimeError('Wake capture expected the panel to be dimmed')
                panel.rp.touch(event, x, y, True, 1)
                try:
                    time.sleep(.33 if command == 'capture_hold' else .12)
                    if command == 'capture_hold':
                        pixels, fb = scanout_frame(reader, names[0], observation)
                finally:
                    panel.rp.touch(event, x, y, False, 0)
                if command == 'capture_hold':
                    save_frame(names[0], pixels)
                    panel.metric('design_capture', name=names[0], framebuffer=fb)
                elif command == 'tap_expected':
                    capture_state(names[0])
                elif command == 'wake':
                    panel.wait_ready(lambda: (RUN / 'brightness').read_text() == '255', timeout=3)
                    capture(reader, names[0])
            else:
                raise RuntimeError(f'Unexpected design plan command: {command}')
            panel.metric('design_health', **panel.health(stock, pid))
    finally:
        event.close()
        panel.close_drm(reader)


def boot_frames(env):
    stage = RUN / 'boot.stage'
    receipt = RUN / 'boot.receipt'
    panel.exercise.atomic(str(stage), 'starting\n')
    env.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt),
               KOBRA_BOOT_PARENT=str(os.getpid()))
    with (RUN / 'boot.log').open('w') as log:
        proc = subprocess.Popen(['nice', '-n', '19', './boot-player', '--stage', str(stage),
                                 '--handoff', str(receipt)], cwd=SOURCE, env=env, stdout=log, stderr=log)
    try:
        for state, body in (('starting', 'starting\n'), ('connecting', 'connecting\nLab\n'),
                            ('loading', 'loading\n')):
            if proc.poll() is not None:
                raise RuntimeError(f'Boot player exited before {state}: {proc.returncode}')
            panel.exercise.atomic(str(stage), body)
            time.sleep(.60)
            with open('/dev/fb0', 'rb', buffering=0) as display:
                save_frame('r5-boot-' + state, display.read(SIZE))
    except BaseException:
        panel.stop(proc)
        raise
    env['KOBRA_BOOT_PID'] = str(proc.pid)
    return proc


def candidate(env, stock):
    pid_path = panel.APP_PID
    pid_path.unlink(missing_ok=True)
    with (RUN / 'app.out').open('w') as log:
        app = subprocess.Popen(app_command(), cwd=SOURCE, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        def ready():
            if app.poll() is not None:
                raise RuntimeError(f'Design app exited before readiness: {app.returncode}')
            if not (RUN / 'app.ready').is_file() or not pid_path.is_file():
                return False
            fb, allocator, _ = panel.rp.fbid()
            return fb and allocator and 'fbcon' not in allocator

        panel.wait_ready(ready, timeout=20)
        if int(pid_path.read_text()) != app.pid:
            raise RuntimeError('Design capture PID does not match the launched app')
        panel.panel.check_openers(stock, app.pid)
        run_plan(stock, app.pid)
        for name in ('boot-handoff', 'boot-first-home'):
            save_frame('r5-' + name, (RUN / (name + '.bgra')).read_bytes())
    finally:
        try:
            panel.stop(app)
            assert_clean_capture()
        finally:
            with (RUN / 'kms-restore.log').open('w') as log:
                subprocess.run(panel.restore_command('l8-kms'), env=env, stdout=log, stderr=log,
                               timeout=6, check=True)


def assert_clean_capture():
    for path in (RUN / 'app.out', RUN / 'app.log'):
        if not path.is_file():
            continue
        traceback = None
        for line in path.read_text(errors='replace').splitlines():
            if 'Exception ignored from cffi callback' in line or 'EVIOCGRAB' in line:
                raise RuntimeError(f'Input or LVGL error in {path}')
            if line.startswith('Traceback'):
                if traceback is not None:
                    raise RuntimeError(f'Unexpected app traceback in {path}')
                traceback = line
            elif traceback is not None and line and not line.startswith(' '):
                if line != 'RuntimeError: Deliberate design capture fallback':
                    raise RuntimeError(f'Unexpected app traceback in {path}: {line}')
                traceback = None
        if traceback is not None:
            raise RuntimeError(f'Incomplete app traceback in {path}')


def app_command():
    return [sys.executable, '-B', str(panel.TOOLS / 'panel_design_app.py')]


def restore(owner, stock):
    if panel.LOCK.read_text().strip() != owner:
        raise RuntimeError('The capture no longer owns the panel lock')
    deployed, supervisors = panel.panel.deployed_processes()
    if not deployed and not supervisors:
        panel.restore(stock)
    else:
        pid = panel.panel.normal(stock)
        print(f'Deployed app already restored (PID {pid})', flush=True)
    (ROOT / 'restored').touch()


def run_session(owner, stock, *, budget=380):
    panel.preflight(owner, stock)
    tint = SOURCE / 'hero_tint_worker'
    if tint.is_file() and not os.access(tint, os.X_OK):
        raise RuntimeError('The staged native tint worker must be executable')
    CAPTURES.mkdir()
    RUN.mkdir()
    panel.RUNTIME.mkdir(exist_ok=True)
    panel.config(CONFIG, {'status': {'webhooks': {'state': 'startup'}}})
    os.environ.update(KOBRA_CAPTURE_DIR=str(RUN))
    from panel_design_fixture import server

    env = dict(panel.loader_environment('l8-kms'), PYTHONPATH=os.pathsep.join(map(str, (SOURCE, panel.TOOLS))),
               KOBRA_LVGL_STOCK='1', KOBRA_MOONRAKER=panel.BASE, KOBRA_CACHE=str(RUN / 'cache'),
               KOBRA_CAPTURE_DIR=str(RUN), KOBRA_APP_PID_PATH=str(panel.APP_PID),
               KOBRA_LOG_PATH=str(RUN / 'app.log'), KOBRA_INTEG_FIXTURE_GCODES=str(ROOT / 'gcodes'),
               KOBRA_FBCON_STATE=str(panel.RUNTIME / 'fbcon'), KOBRA_INSTANT_NAV_EFFECT='cut')
    for name in ('KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_BOOT_PID', 'KOBRA_HERO_INTRO', 'KOBRA_TAB'):
        env.pop(name, None)
    with server(RUN, PROXY_PORT) as proxy:
        panel.BASE = env['KOBRA_MOONRAKER'] = f'http://127.0.0.1:{proxy.server_port}'
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        panel.wait_ready(panel.proxy_ready)
        for sig in (signal.SIGALRM, signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, panel.abort)
        signal.alarm(max(1, budget - (int(time.time()) - int(owner.split()[-1]))))
        boot = None
        try:
            panel.panel.normal(stock)
            (ROOT / 'swap-started').touch()
            panel.stop_deployed(stock)
            boot = boot_frames(env)
            candidate(env, stock)
            if panel.kernel_failed():
                raise RuntimeError('Kernel error during design capture')
        finally:
            signal.alarm(0)
            for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            try:
                if boot is not None:
                    panel.stop(boot)
            finally:
                if (ROOT / 'swap-started').is_file():
                    restore(owner, stock)


if __name__ == '__main__':
    run_session(sys.argv[1], int(sys.argv[2]))
