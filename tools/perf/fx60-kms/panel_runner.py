"""Guard and restore a standalone and app comparison in one panel slot."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess as sp
import sys
import time
from urllib.request import urlopen
from urllib.error import URLError

from kms_motion import memory_kib

ROOT = Path(__file__).resolve().parent
DEPLOY = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
TRACK = 'fx60-kms'
TMP = Path('/tmp') / TRACK
LOCK = Path('/tmp/panel.lock')
ERROR = re.compile(r'(drm|rockchip|vop|rga|iommu|oom|out of memory|hung task|BUG:|WARNING:|Oops|Internal error)', re.I)
FAILURE = re.compile(r'(fail|error|timeout|warn|BUG:|Oops|fault|killed|out of memory|hung task|underflow|empty)', re.I)


def print_state():
    with urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats=state', timeout=3) as response:
        return json.load(response)['result']['status']['print_stats']['state']


def on_panel(directory):
    directory = directory.resolve()
    matches = []
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            argv = (entry / 'cmdline').read_bytes().split(b'\0')
            if len(argv) > 1 and argv[1] == b'main.py' and (entry / 'cwd').resolve() == directory:
                matches.append(entry.name)
        except OSError:
            continue
    return matches


def stock_ui():
    for entry in Path('/proc').iterdir():
        if entry.name.isdecimal():
            try:
                if (entry / 'comm').read_text().strip() == 'K3SysUi':
                    return (entry / 'stat').read_text().rsplit(') ', 1)[1][0]
            except OSError:
                continue
    return None


def require_idle():
    if stock_ui() != 'T':
        raise RuntimeError('Expected K3SysUi to exist and stay paused')
    state = print_state()
    if state not in ('standby', 'complete'):
        raise RuntimeError(f'Printer is {state}')
    memory = memory_kib()
    if memory < 60 * 1024:
        raise RuntimeError(f'MemAvailable below 60 MiB: {memory} KiB')
    return memory


def kernel_messages():
    return sp.check_output(['dmesg'], text=True, errors='replace').splitlines()


def record_cma(evidence):
    meminfo = Path('/proc/meminfo').read_text().splitlines()
    bitmap = Path('/proc/rk_dma_heap/alloc_bitmap')
    ps = sp.check_output(['ps'], text=True, errors='replace')
    services = [line for line in ps.splitlines() if any(name in line for name in ('K3SysUi', 'mjpg_streamer', 'main.py'))]
    contents = [line for line in meminfo if 'cma' in line.lower()] + services
    contents.append(bitmap.read_text() if bitmap.is_file() else 'Rockchip heap bitmap unavailable')
    (evidence / 'cma-before-stop.log').write_text('\n'.join(contents) + '\n')


def health(kernel_before, evidence):
    memory = require_idle()
    novel = [line for line in kernel_messages() if line not in kernel_before and ERROR.search(line)]
    with (evidence / 'health.log').open('a') as output:
        print(f'{time.monotonic_ns()} MemAvailable={memory} KiB', *novel, sep='\n', file=output)
    failures = [line for line in novel if FAILURE.search(line)]
    if failures:
        raise RuntimeError('New kernel display or memory error: ' + ' / '.join(failures))


def wait_for(predicate, *, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(.10)
    raise RuntimeError('Timed out waiting for the expected app or proxy state')


@contextmanager
def child(argv, *, cwd=ROOT, env=None, output=None):
    process = sp.Popen(argv, cwd=cwd, env=env, stdin=sp.DEVNULL, stdout=output, stderr=sp.STDOUT)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(4)
            except sp.TimeoutExpired:
                process.kill()
                process.wait(2)
                raise RuntimeError(f'{argv} did not exit on SIGTERM')


def demo(args, evidence, kernel_before, label):
    health(kernel_before, evidence)
    with (evidence / (label + '.log')).open('w') as output:
        with child(['nice', '-n', '10', 'python', 'demo.py', *args], output=output) as process:
            returncode = process.wait(10)
        if returncode:
            raise RuntimeError(f'{label} failed ({returncode})')
    health(kernel_before, evidence)


def touch(y, output, hold=.085):
    path = str(ROOT / 'ktouch.py')
    sp.run(['python', path, '50', str(y), str(hold)], stdout=output, stderr=sp.STDOUT,
           timeout=3, check=True)


def app_pass(mode, index, evidence, kernel_before):
    health(kernel_before, evidence)
    app_dir = ROOT / ('base' if mode == 'base' else 'app')
    env = dict(os.environ, KOBRA_MOONRAKER='http://127.0.0.1:7199',
               TZ='EST5EDT,M3.2.0,M11.1.0', KOBRA_DEBUG='1', KOBRA_DIM_AFTER='600',
               PYTHONDONTWRITEBYTECODE='1')
    env.pop('KOBRA_KMS_MOTION', None)
    if mode != 'base':
        env['KOBRA_KMS_MOTION'] = mode
    (TMP / 'app.pid').unlink(missing_ok=True)
    (TMP / 'app.log').unlink(missing_ok=True)
    with (evidence / f'app-{mode}-{index}.log').open('w') as output:
        with child(['nice', '-n', '10', 'python', 'main.py'], cwd=app_dir, env=env, output=output) as process:
            def app_ready():
                if process.poll() is not None:
                    raise RuntimeError(f'App {mode} exited {process.returncode} during startup')
                app_log = TMP / 'app.log'
                return app_log.is_file() and "view=('browse', 'home')" in app_log.read_text()

            wait_for(app_ready, timeout=16)
            for y in (125, 45, 125, 45, 125, 45):
                if process.poll() is not None:
                    raise RuntimeError(f'App {mode} exited {process.returncode}')
                print(f'Inject isolated rail y={y} at {time.monotonic_ns()}', file=output, flush=True)
                touch(y, output)
                time.sleep(.65)
                health(kernel_before, evidence)
            if index == 1:
                print(f'Inject rapid rail sequence at {time.monotonic_ns()}', file=output, flush=True)
                touch(125, output)
                time.sleep(.14)
                touch(45, output)
                time.sleep(.60)
                # The requested Home repaint is current after the rapid return.
                health(kernel_before, evidence)
    if not (TMP / 'app.log').is_file():
        raise RuntimeError(f'App {mode} did not write its log')
    (evidence / f'app-{mode}-{index}.python.log').write_bytes((TMP / 'app.log').read_bytes())
    errors = [line for line in (TMP / 'app.log').read_text().splitlines() if ' ERROR ' in line]
    if errors:
        raise RuntimeError(f'App {mode} error: ' + ' / '.join(errors))
    rows = [(json.loads(line)) for line in (evidence / f'app-{mode}-{index}.log').read_text().splitlines()
            if line.startswith('{"collect":')]
    nav = [row['tab'] for row in rows if row['collect'] == 'nav']
    print(f'{mode} pass {index}: rail actions {nav}', flush=True)


def run(label, app_only=False):
    evidence = ROOT / label
    if (LOCK / 'owner').read_text().split()[:1] != [TRACK]:
        raise RuntimeError('Panel runner started without the fx60-kms lock')
    stopped = False
    try:
        evidence.mkdir(exist_ok=True)
        kernel_before = set(kernel_messages())
        if any(re.search(r'\bOops\b|Internal error', line, re.I) for line in kernel_before):
            raise RuntimeError('Kernel oops recorded before the panel test')
        health(kernel_before, evidence)
        deployed = wait_for(lambda: on_panel(DEPLOY), timeout=22)
        if len(deployed) != 1:
            raise RuntimeError(f'Expected one deployed app before stopping, found {deployed}')
        record_cma(evidence)
        for name in ('base', 'app'):
            fonts = ROOT / name / 'fonts'
            if not fonts.is_symlink():
                fonts.symlink_to(DEPLOY / 'fonts')
        stopped = True
        sp.run(['sh', 'app.sh', 'stop'], cwd=DEPLOY, timeout=10, check=True)
        wait_for(lambda: not on_panel(DEPLOY), timeout=8)
        print('Panel locked and deployed app stopped', flush=True)
        if not app_only:
            demo(['smoke', '--capture-dir', str(evidence)], evidence, kernel_before, 'smoke')
            for i, modes in enumerate((('slide', 'pan', 'fade'), ('pan', 'slide', 'fade'),
                                       ('slide', 'pan', 'fade'))):
                for mode in modes:
                    demo([mode] + (['--reverse'] if i % 2 else []), evidence, kernel_before, f'demo-{mode}-{i}')
        proxy_log = evidence / 'proxy.log'
        with proxy_log.open('w') as output:
            with child(['python', 'fakemoon.py'], output=output) as proxy:
                def proxy_ready():
                    if proxy.poll() is not None:
                        raise RuntimeError(f'Fake Moonraker exited {proxy.returncode}')
                    if 'fx60 proxy bound' not in proxy_log.read_text():
                        return False
                    try:
                        with urlopen('http://127.0.0.1:7199/printer/objects/query?print_stats=state',
                                     timeout=2) as response:
                            return response.status == 200
                    except (URLError, TimeoutError):
                        return False

                wait_for(proxy_ready, timeout=12)
                for index, modes in enumerate((('base', 'pan', 'fade'), ('fade', 'pan', 'base'))):
                    for mode in modes:
                        app_pass(mode, index, evidence, kernel_before)
        return 0
    finally:
        if stopped:
            if stock_ui() != 'T':
                raise RuntimeError('K3SysUi missing or unpaused; panel lock retained for the lead')
            sp.run(['sh', 'app.sh', 'start'], cwd=DEPLOY, timeout=40, check=True)
            deployed = wait_for(lambda: on_panel(DEPLOY), timeout=45)
            if len(deployed) != 1:
                raise RuntimeError(f'Expected one restored deployed app, found {deployed}')
            print(f'Stock display usage restored, deployed app pid={deployed[0]}', flush=True)
        owner = LOCK / 'owner'
        if owner.read_text().split()[0] != TRACK:
            raise RuntimeError('Panel lock owner changed')
        owner.unlink()
        LOCK.rmdir()
        print('Panel released', flush=True)


def stop(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGHUP, stop)
    sys.exit(run(sys.argv[1], app_only='--app-only' in sys.argv[2:]))
