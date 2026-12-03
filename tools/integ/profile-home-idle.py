"""Profile the real retained UI on the host against one identical idle fixture."""

from contextlib import chdir
import json
import os
from pathlib import Path
import pstats
import shutil
import signal
import subprocess
import sys
import threading
import time
from runpy import run_path


HERE = Path(__file__).resolve().parent
PORT = 7199
FLAGS = {
    'l12': {},
    'l171-stock': {},
    'l171-adaptive-off': {'KOBRA_ADAPTIVE_RAM': '0'},
    'l171-printmode-off': {'KOBRA_PRINTMODE': '0'},
    'l171-fx-cut': {'KOBRA_TRANSITION': 'cut'},
    'l171-snapshots-off': {'KOBRA_INSTANT_NAV': '0'},
}


def arm(output, tools, app, name, warm_seconds, seconds):
    output.mkdir()
    sys.path.insert(0, str(tools))
    emulated = run_path(str(HERE / 'panel-l8-dry.py'))
    runner = emulated['import_runner'](tools)
    runner.ROOT = output
    os.mkfifo(output / 'input.fifo')
    pid_path = output / 'app.pid'
    target = output / 'home.pstats'
    env = dict(os.environ, KOBRA_DRY_APP_ASSETS=str(app), KOBRA_DRY_ICONS=str(app / 'assets/lucide-sub.ttf'),
               KOBRA_CJK_FONT='/home/z/design-host/NotoSansHans-Medium.otf',
               KOBRA_LVGL_STOCK='1', KOBRA_LOG_PATH=str(output / 'app.log'),
               KOBRA_CAPTURE_DIR=str(output), KOBRA_CACHE=str(output / 'cache'),
               KOBRA_INTEG_FIXTURE_GCODES=str(tools.parent / 'gcodes'),
               KOBRA_MOONRAKER=f'http://127.0.0.1:{PORT}', KOBRA_TIMED_PANEL='1',
               KOBRA_APP_PID_PATH=str(pid_path), KOBRA_HOST_PROFILE=str(target))
    for name_env in ('KOBRA_BOOT_PID', 'KOBRA_BOOT_HANDOFF', 'KOBRA_FADE', 'KOBRA_PRINTMODE',
                     'KOBRA_ADAPTIVE_RAM', 'KOBRA_INSTANT_NAV', 'KOBRA_TRANSITION', 'KOBRA_INSTANT_NAV_EFFECT'):
        env.pop(name_env, None)
    env.update(FLAGS[name])
    with (output / 'app.out').open('w') as log:
        proc = subprocess.Popen([sys.executable, '-B', str(HERE / 'panel-l8-dry-app.py'), str(tools), 'design', 'profile'],
                                cwd=app, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        def ready():
            if proc.poll() is not None:
                raise RuntimeError(f'{name} exited before idle profile readiness')
            return pid_path.is_file() and (output / 'app.ready').is_file() and (output / 'front').is_file()

        runner.wait_ready(ready, timeout=16)
        with chdir(output):
            reader = runner.Scanout()
            try:
                for tab in ('filament', 'files', 'controls', 'settings', 'home'):
                    reader.tap(runner.POINTS[tab], timeout=2)
                    reader.settle(selected=tab)
            finally:
                reader.close()
        time.sleep(warm_seconds)
        before = runner.thread_ticks(proc.pid)
        proc.send_signal(signal.SIGUSR1)
        time.sleep(seconds)
        after = runner.thread_ticks(proc.pid)
        proc.send_signal(signal.SIGUSR2)
        if proc.wait(8) != 0:
            raise RuntimeError(f'{name} application failed during profiling')
    finally:
        runner.stop(proc)
    (output / 'threads.json').write_text(json.dumps(dict(before=before, after=after), indent=2))
    with (output / 'top.txt').open('w') as out:
        for key in ('cumulative', 'time', 'calls'):
            pstats.Stats(str(target), stream=out).strip_dirs().sort_stats(key).print_stats(45)


def main(out, archive, base, shipping, warm_seconds, seconds):
    if os.uname().machine != 'x86_64':
        raise RuntimeError('The profile integrates a host-only LVGL display')
    out.mkdir()
    fixture = out / 'fixture'
    fixture.mkdir()
    subprocess.run(['tar', '-xf', archive, '-C', fixture, './tools', './gcodes'], check=True)
    tools = fixture / 'tools'
    for name, source in (('base', base), ('shipping', shipping)):
        app = fixture / name
        shutil.copytree(source, app, ignore=shutil.ignore_patterns('cache', '__pycache__'))
        fonts = app / 'fonts'
        if not fonts.exists():
            fonts.symlink_to('/home/z/design-host/run/fonts')
        snapshot = app / 'fx_snapshot.so'
        snapshot.unlink(missing_ok=True)
        snapshot.symlink_to(HERE.parent / 'perf/instant-nav/build/host/fx_snapshot.so')
        (app / 'hero_tint_worker').unlink(missing_ok=True)  # Native ARM worker CPU is outside UI process CPU.
        main = app / 'main.py'
        code = main.read_text().replace("'/tmp/kobra-ui.log'", "os.environ['KOBRA_LOG_PATH']")
        main.write_text(code)
    fake = out / 'proxy'
    fake.mkdir()
    (fake / 'capture.json').write_text(json.dumps({'plain': True}))
    os.environ['KOBRA_CAPTURE_DIR'] = str(fake)
    sys.path.insert(0, str(tools))
    from panel_design_fixture import server

    with server(fake, PORT) as proxy:
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        children = []
        try:
            for name in FLAGS:
                app = fixture / ('base' if name == 'l12' else 'shipping')
                children.append(subprocess.Popen([sys.executable, '-B', __file__, 'arm', str(out / name), str(tools),
                                                   str(app), name, str(warm_seconds), str(seconds)]))
            exit_codes = [proc.wait() for proc in children]
            if any(exit_codes):
                raise RuntimeError(f'Host profile arms exited with {exit_codes}')
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                    child.wait(8)
            proxy.shutdown()
            thread.join()
    for name in FLAGS:
        timings = json.loads((out / name / 'home.json').read_text())
        print(f"{name:23} wall={timings['wall']:.2f} s main={100*timings['thread']/timings['wall']:.3f}% "
              f"process={100*timings['process']/timings['wall']:.3f}%", flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'arm':
        _, _, output, tools, app, name, warm, seconds = sys.argv
        arm(Path(output), Path(tools), Path(app), name, int(warm), int(seconds))
    else:
        _, output, archive, base, shipping, warm, seconds = sys.argv
        main(*(Path(item).resolve() for item in (output, archive, base, shipping)), int(warm), int(seconds))
