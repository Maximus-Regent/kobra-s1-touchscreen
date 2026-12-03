"""Dispatch the immutable panel archive through a fake lock and native host LVGL."""
import argparse
from http.server import ThreadingHTTPServer
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


class ActiveDrm:
    def __init__(self):
        self.fd = os.open('.', os.O_RDONLY)
        self.maps = {}

    def current(self):
        return int(Path('front').read_text())

    def _map(self, fb):
        if fb not in self.maps:
            with Path(f'frame-{fb}').open('rb') as source:
                self.maps[fb] = mmap.mmap(source.fileno(), 800 * 480 * 4, access=mmap.ACCESS_READ)
        return self.maps[fb]


def touch_fd():
    return open('input.fifo', 'wb', buffering=0)


def import_runner(tools):
    sys.path.insert(0, str(tools))
    import panel_l8 as runner
    runner.ActiveDrm = ActiveDrm
    runner.open_touch = touch_fd
    return runner


def exercise(tools):
    runner = import_runner(tools)
    import exercise as plan
    import rp

    class Touch:
        def __enter__(self):
            self.fd = touch_fd()
            self.last = (0, 0)
            self.track = 0
            self.down = False
            return self

        def __exit__(self, *_):
            if self.down:
                self.frame(None, False)
            self.fd.close()

        def frame(self, point, down):
            if point is not None:
                self.last = point
            self.track += 1
            self.down = down
            rp.touch(self.fd, *self.last, down, self.track)

    plan.Touch = Touch
    plan.require_bench_app = lambda: int((tools.parents[1] / 'runtime/app.pid').read_text())
    sys.argv[:] = ['exercise.py']
    plan.main()


def dispatch(archive, output, third):
    if os.uname().machine != 'x86_64':
        raise RuntimeError('The emulated panel session runs only on the host')
    output.mkdir(parents=True)
    root = output / 'staged'
    root.mkdir()
    lock = output / 'panel.lock'
    queue = output / 'panel.next'
    queue.write_text('integ 1\nnext-track 2\n')
    lock.mkdir()
    (lock / 'owner').write_text('other 0\n')

    def previous_release():
        (lock / 'owner').unlink()
        lock.rmdir()

    threading.Timer(.25, previous_release).start()
    expires = time.monotonic() + 3
    while time.monotonic() < expires:
        if queue.read_text().splitlines()[0].split()[0] == 'integ':
            try:
                lock.mkdir()
            except FileExistsError:
                pass
            else:
                break
        time.sleep(.10)
    else:
        raise RuntimeError('Fake panel lock did not become available')
    # Only the fake lock owner stages to the fake printer root.
    owner = f'integ {int(time.time())}'
    (lock / 'owner').write_text(owner + '\n')
    queue.write_text('next-track 2\n')
    subprocess.run(['tar', '-xf', archive, '-C', root], check=True)
    print('Fake reservation, immutable staged archive and FIFO handoff verified', flush=True)
    runner = import_runner(root / 'tools')
    runner.ROOT, runner.LOCK = root, lock / 'owner'
    runner.RUNTIME = output / 'runtime'
    runner.APP_PID = runner.RUNTIME / 'app.pid'
    runner.IDLE_SECONDS = int(os.environ.get('PANEL_DRY_IDLE_SECONDS', '3'))
    if available := os.environ.get('PANEL_DRY_AVAILABLE_KIB'):
        runner.available = lambda: int(available)
        runner.arm_plan = lambda _base, _candidate, nice, source, _followup: [('C1', source, nice, True)]
    runner.panel.stock_paused = runner.panel.check_openers = runner.panel.check_grab = runner.panel.stopped = lambda *_: None
    runner.camera_running = lambda: 1
    runner.kernel_failed = lambda: False
    runner.stop_deployed = lambda _: None
    runner.restore = lambda _: print('Emulated deployed app restored', flush=True)
    runner.restore_command = lambda _: ['/bin/true']

    def preflight(reservation, stock):
        if runner.LOCK.read_text().strip() != reservation:
            raise RuntimeError('Fake reservation was lost')
        runner.health(stock)

    runner.preflight = preflight

    def serve_proxy():
        original = runner.fixture.Handler
        start = time.monotonic()

        class Slow(original):
            def do_GET(self):
                if time.monotonic() - start < 2.1:
                    return self.reply(503, {'error': 'Deliberately delayed readiness'})
                return super().do_GET()

        server = ThreadingHTTPServer(('127.0.0.1', 0), Slow)
        runner.BASE = f'http://127.0.0.1:{server.server_port}'
        return server

    runner.serve_proxy = serve_proxy

    source = Path(__file__).resolve().parent
    vendor = source / 'evidence/arm-scaler'
    python_lib = vendor / 'rinkhals-python/usr/lib'
    qemu = ['qemu-arm', '-L', '/home/z/memory-busybox-sysroot', '-E',
            f'LD_LIBRARY_PATH={python_lib}:{vendor}:/home/z/lvglbuild-work/sysroot/lib:/home/z/lvglbuild-work/sysroot/usr/lib',
            str(vendor / 'rinkhals-python/usr/bin/python3.11')]
    probe = str(root / 'tools/symbols.py')
    runner.symbol_commands = lambda: [
        ('isolated', [*qemu, '-I', '-B', probe, '--vendor', str(vendor)]),
        ('app-context worker', [*qemu, '-B', probe, '--vendor', str(vendor), '--app-env',
                                '/home/z/lvglbuild-work/stock/lvgl-arm-linux-uclibc.so', 'libdrm.so.2',
                                str(root / 'l8-kms/fx_snapshot.so'), str(root / 'tools/libinstant_fx.so'),
                                str(root / 'tools/ui_transition.so')])]

    if os.environ.get('PANEL_DRY_SCALER_STUB') == '1':
        stub = output / 'scaler-stub'
        stub.mkdir()
        subprocess.run(['gcc', '-shared', '-fPIC', '-x', 'c', '-o', str(stub / 'libavutil.so.57'), '-'],
                       input='int fixture_marker(void) { return 1; }\n', text=True, check=True)
        os.environ['PANEL_DRY_SCALER_STUB_DIR'] = str(stub)

    def fbid():
        try:
            current = int(Path('front').read_text())
        except FileNotFoundError:
            return None, None, None
        return current, 'emulated app', 'active=1'

    runner.rp.fbid = fbid
    os.environ['KOBRA_DRY_APP_ASSETS'] = '/home/z/design-host/run'
    os.environ['KOBRA_DRY_ICONS'] = str(Path(__file__).resolve().parent.parent /
                                       'design/assets/src-fonts/MaterialIcons-Regular.ttf')
    # Use the exact host snapshot companion with the stock host binding.
    host_lib = Path(__file__).resolve().parent.parent / 'perf/instant-nav/build/host/fx_snapshot.so'
    assets = output / 'assets'
    assets.mkdir()
    (assets / 'fonts').symlink_to(Path(os.environ['KOBRA_DRY_APP_ASSETS']) / 'fonts')
    (assets / 'fx_snapshot.so').symlink_to(host_lib)
    os.environ['KOBRA_DRY_APP_ASSETS'] = str(assets)

    def app_command(correctness):
        os.mkfifo('input.fifo')
        dry_app = Path(__file__).resolve().with_name('panel-l8-dry-app.py')
        return [sys.executable, '-B', str(dry_app), str(root / 'tools'), *(['probe'] if correctness else [])]

    runner.app_command = app_command
    runner.exercise_command = lambda: [sys.executable, '-B', str(Path(__file__).resolve()),
                                       '--exercise', str(root / 'tools')]
    startup_only = os.environ.get('PANEL_DRY_STARTUP_ONLY') == '1'
    correctness_only = os.environ.get('PANEL_DRY_CORRECTNESS_ONLY') == '1'
    if correctness_only:
        runner.arm_plan = lambda *_: []
    if startup_only:
        def measure(_stock, _pid, name, source, _idle):
            rows = [json.loads(line) for line in (root / 'metrics.jsonl').read_text().splitlines()]
            row = next(row for row in reversed(rows) if row.get('run') == name)
            observed = float(Path('first-present').read_text())
            launch = row['t'] - row['launch_to_scanout_ms'] / 1000
            print(f'{name} {source} launched to first KMS present in {(observed - launch) * 1000:.1f} ms', flush=True)

        runner.measure = measure
        runner.correctness = lambda *_: None
    followup = os.environ.get('PANEL_L8_FOLLOWUP') == '1'
    args = argparse.Namespace(owner=owner, stock=1, base_nice=10, ui_nice=10, third_nice=0, third_source=third,
                              followup=followup, idle_attribution=os.environ.get('PANEL_L8_IDLE_ATTRIBUTION') == '1')
    try:
        runner.run_session(args)
        if startup_only:
            return
        verified = root / 'bench-results/correctness/verified.jsonl'
        rows = [json.loads(line) for line in (root / 'metrics.jsonl').read_text().splitlines()]
        assert len(verified.read_text().splitlines()) == 65
        if correctness_only:
            print('PASS all 65 emulated correctness assertions and restore', flush=True)
            return
        expected = runner.arm_plan(10, 10, 0, third, followup, args.idle_attribution)
        for name, _, _, _ in expected:
            for kind in ('tab', 'files'):
                group = [row for row in rows if row.get('run') == name and row['kind'] == kind]
                assert len(group) == 12 and all(row['result'] and row['result']['destination_ms'] is not None
                                               for row in group), (name, kind, group)
                if kind == 'tab':
                    assert all(row['result']['first_ms'] is not None for row in group), (name, kind, group)
        assert len([row for row in rows if row['kind'] == 'idle']) == sum(arm[3] for arm in expected)
        for line in (root / 'symbols.log').read_text().splitlines():
            assert not any(error in line for error in ('TimeoutExpired', 'OSError', 'AttributeError', 'Traceback')), line
        assert queue.read_text() == 'next-track 2\n'
        if os.environ.get('PANEL_DRY_SCALER_STUB') == '1':
            assert 'area fallback' in (root / 'bench-results/C1/app.log').read_text()
        print('PASS 65 assertions, 12 observations per interaction in every timing block, idle windows and restore', flush=True)
    finally:
        if (root / 'restored').is_file() and (lock / 'owner').read_text().strip() == owner:
            (lock / 'owner').unlink()
            lock.rmdir()


if __name__ == '__main__':
    if sys.argv[1] == '--exercise':
        exercise(Path(sys.argv[2]))
    else:
        dispatch(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
