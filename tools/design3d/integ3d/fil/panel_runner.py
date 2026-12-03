"""Own the reserved panel, paired scanout measurements and restoration."""
from collections import defaultdict
import ctypes as ct
from hashlib import sha256
import fcntl
import json
import mmap
import os
from pathlib import Path
import signal
import struct
from subprocess import DEVNULL, Popen, TimeoutExpired, run
import sys
from time import monotonic, monotonic_ns, sleep, time
from urllib.request import urlopen

from panel_fixture import read, write
import rp


HERE = Path(__file__).resolve().parent
DEPLOYED = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
PRESS = {'home': (50, 42), 'filament': (50, 122), 'files': (50, 202)}
SLOT_PRESS = {'base': {'fil1': (190, 153), 'fil2': (364, 153)},
              'candidate': {'fil1': (190, 218), 'fil2': (610, 174)}}
POLLS = .05  # delay between readiness checks, not a startup delay
SAMPLES = 12
ORDER = (('base', True), ('candidate', True), ('candidate', False), ('base', False),
         ('base', False), ('candidate', False), ('candidate', True), ('base', True))


def pid_from(path):
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def proc_ids():
    return (entry for entry in Path('/proc').iterdir() if entry.name.isdecimal())


def normal_pid(deployed, dry):
    matches = normal_processes(deployed, dry)
    return matches[0][0] if len(matches) == 1 and matches[0][1] == deployed else None


def normal_processes(deployed, dry):
    matches = []
    for process in proc_ids():
        try:
            command = (process / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
            if len(command) == 2 and command[1] == b'main.py' and os.path.basename(command[0]) in (b'python', b'python3'):
                cwd = (process / 'cwd').readlink()
                if not dry or cwd == deployed:
                    matches.append((int(process.name), cwd))
        except OSError:
            pass
    return matches


class RealScanout:
    """Map only the CRTC's current GEM buffer, with no /dev/fb0 fallback."""

    def __init__(self):
        self.dev = rp.Drm()
        try:
            self.touch_file = open('/dev/input/event0', 'wb', buffering=0)
        except OSError:
            os.close(self.dev.fd)
            raise

    def close(self):
        self.touch_file.close()
        for page in self.dev.maps.values():
            page.close()
        os.close(self.dev.fd)

    def touch(self, point, down, tracking):
        rp.touch(self.touch_file, *point, down, tracking)

    def page(self, fb):
        if fb not in self.dev.maps:
            meta = rp.FbCmd(fb_id=fb)
            fcntl.ioctl(self.dev.fd, 0xC01C64AD, meta)
            if (meta.width, meta.height, meta.pitch, meta.bpp) != (800, 480, 3200, 32) or not meta.handle:
                raise RuntimeError(f'Unexpected KMS page {fb}: {meta.width}x{meta.height}, pitch {meta.pitch}, bpp {meta.bpp}')
            dumb = rp.DumbMap(handle=meta.handle)
            try:
                fcntl.ioctl(self.dev.fd, 0xC01064B3, dumb)
                page = mmap.mmap(self.dev.fd, 3200 * 480, offset=dumb.offset, prot=mmap.PROT_READ)
            except (OSError, ValueError):
                # Instant-nav scans imported CMA pages, which need PRIME export instead of MAP_DUMB.
                export = self.dev.lib.drmPrimeHandleToFD
                export.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
                fd = ct.c_int()
                if export(self.dev.fd, meta.handle, os.O_CLOEXEC, ct.byref(fd)):
                    raise OSError(ct.get_errno(), f'Cannot export scanned framebuffer {fb}')
                try:
                    page = mmap.mmap(fd.value, 3200 * 480, prot=mmap.PROT_READ)
                finally:
                    os.close(fd.value)
                    fcntl.ioctl(self.dev.fd, 0x40086409, struct.pack('=II', meta.handle, 0))
            self.dev.maps[fb] = page
        return self.dev.maps[fb]

    @staticmethod
    def offset(x, y):
        return ((479 - y) * 800 + 799 - x) * 4

    def sample(self, points):
        fb = self.dev.current()
        page = self.page(fb)
        values = {}
        for point in points:
            pos = self.offset(*point)
            values[point] = page[pos:pos + 3].hex()
        return (fb, values) if self.dev.current() == fb else None

    def digest(self, fb):
        page = self.page(fb)
        digest = sha256()
        for y in range(72, 352):
            row = bytearray(368 * 3)
            start = self.offset(471, y)
            segment = page[start:start + 368 * 4]
            for channel in range(3):
                row[channel::3] = segment[(367 * 4 + channel)::-4]
            digest.update(row)
        if self.dev.current() != fb:
            raise RuntimeError('First Filament scanout changed while reading its ACE crop')
        return digest.hexdigest()


class DryScanout:
    def __init__(self, session, refs):
        self.session, self.refs = session, refs

    def close(self):
        pass

    def touch(self, point, down, tracking):
        write(self.session / 'touch.json', dict(x=point[0], y=point[1], down=down, serial=monotonic_ns()))

    def sample(self, points):
        frame = read(self.session / 'scanout.json')
        if frame is None:
            return None
        values = self.refs['dry_pixels'][frame['scene']]
        return frame['id'], {(x, y): values[f'{x},{y}'] for x, y in points}

    def digest(self, fb):
        frame = read(self.session / 'scanout.json', {})
        if frame.get('id') != fb:
            raise RuntimeError('dry scanout changed')
        return self.refs['proof']['blue' if frame['scene'] == 'blue' else 'old']


class Runner:
    def __init__(self, session, owner):
        self.session, self.owner = session, owner
        self.dry = Path(p) if (p := os.environ.get('PANEL_DRY_ROOT')) else None
        self.deployed = self.dry / 'deployed' if self.dry else DEPLOYED
        self.tmp = self.dry / 'track' if self.dry else Path('/tmp/design3d')
        self.lock = self.dry / 'panel.lock' if self.dry else Path('/tmp/panel.lock')
        self.pid_path = self.tmp / 'app.pid'
        self.port = int(os.environ['PANEL_DRY_PORT']) if self.dry else 7199
        self.ready_timeout = float(os.environ.get('PANEL_DRY_READY_TIMEOUT', '20')) if self.dry else 20
        self.deadline = monotonic() + (440 - max(0, time() - int(owner.split()[1])))
        self.restore = False
        self.proxy = self.app = self.scanout = None
        self.last_health = 0
        self.samples = defaultdict(list)
        self.rss = []
        self.min_memory = float('inf')
        self.track_seq = 1000
        self.stock = self.find_stock() if not self.dry else None

    def find_stock(self):
        for process in proc_ids():
            try:
                if (process / 'comm').read_text().strip() == 'K3SysUi':
                    return process
            except OSError:
                pass
        return None

    def stock_alive(self):
        if self.dry:
            return (self.dry / 'K3SysUi').exists()
        try:
            return self.stock is not None and (self.stock / 'comm').read_text().strip() == 'K3SysUi'
        except OSError:
            return False

    def memory(self):
        path = self.dry / 'meminfo' if self.dry else Path('/proc/meminfo')
        return next(int(line.split()[1]) for line in path.read_text().splitlines() if line.startswith('MemAvailable:'))

    def health(self):
        now = monotonic()
        if now >= self.deadline:
            raise RuntimeError('Panel time budget reached before cleanup reserve')
        if now - self.last_health >= .2:
            self.last_health = now
            available = self.memory()
            self.min_memory = min(self.min_memory, available)
            if not self.stock_alive() or available <= 61440:
                raise RuntimeError(f'Panel safety stop: K3SysUi={self.stock_alive()}, MemAvailable={available} KiB')

    def wait(self, label, ready, *, seconds=None, cleanup=False):
        start = monotonic()
        end = start + (self.ready_timeout if seconds is None else seconds)
        while monotonic() < end:
            if not cleanup:
                self.health()
                if self.proxy is not None and self.proxy.poll() is not None:
                    raise RuntimeError(f'Fake Moonraker exited during {label}: {self.proxy.returncode}')
                if self.app is not None and self.app.poll() is not None:
                    raise RuntimeError(f'Test app exited during {label}: {self.app.returncode}')
            if (result := ready()) is not None and result is not False:
                print(f'ready {label} in {monotonic() - start:.3f}s', flush=True)
                return result
            sleep(POLLS)
        raise TimeoutError(f'{label} not ready after {monotonic() - start:.2f}s')

    def owns_lock(self):
        return (self.lock / 'owner').read_text().strip() == self.owner

    def fb_id(self):
        if self.dry:
            return read(self.session / 'scanout.json', {}).get('id')
        return rp.fbid()[0]

    def proxy_ready(self):
        try:
            with urlopen(f'http://127.0.0.1:{self.port}/bench-ready', timeout=.15) as response:
                return response.status == 200 and json.load(response)['result']['pid'] == self.proxy.pid
        except (OSError, ValueError, KeyError):
            return False

    def spawn(self, name, command, *, cwd=HERE, env=None):
        with (self.session / (name + '.log')).open('wb') as log:
            process = Popen(command, cwd=cwd, env=env, stdin=DEVNULL, stdout=log, stderr=log)
        print(f'started {name} pid={process.pid}', flush=True)
        return process

    @staticmethod
    def stop(process):
        if process is None or process.poll() is not None:
            return
        process.terminate()
        end = monotonic() + 3
        while process.poll() is None and monotonic() < end:
            sleep(POLLS)
        if process.poll() is None:
            process.kill()
        process.wait(timeout=1)

    def stop_app(self):
        try:
            if self.scanout is not None:
                self.scanout.close()
        finally:
            self.scanout = None
            self.stop(self.app)
            self.app = None
            self.pid_path.unlink(missing_ok=True)

    @staticmethod
    def matches(values, probes):
        return all(values[(x, y)] == expected for x, y, expected in probes)

    def tap(self, point, groups, *, first_colour=False):
        coords = {(x, y) for probes in groups.values() for x, y, _ in probes}
        if first_colour:
            coords.update((x, y) for x, y, _ in self.refs['proof']['probes'])
        self.health()
        self.track_seq += 1
        self.scanout.touch(point, True, self.track_seq)
        # Poll the gesture's prescribed contact duration instead of using a startup sleep.
        try:
            end = monotonic() + (.016 if self.dry else .055)
            while (left := end - monotonic()) > 0:
                sleep(min(.004, left))
        finally:
            released = monotonic_ns()
            self.scanout.touch(point, False, self.track_seq)
        deadline = monotonic() + 2
        first = {}
        while monotonic() < deadline:
            self.health()
            if (sample := self.scanout.sample(coords)) is not None:
                fb, values = sample
                elapsed = (monotonic_ns() - released) / 1e6
                matched = [name for name, probes in groups.items() if self.matches(values, probes)]
                for name in matched:
                    first.setdefault(name, elapsed)
                if first_colour and 'rail' in matched:
                    proof = self.refs['proof']
                    assert self.matches(values, proof['probes']), 'first Filament page shows old gate colour'
                    assert self.scanout.digest(fb) == proof['blue'], 'first Filament ACE crop is not pixel-exact'
                    print(f'hidden colour proof: first Filament scanout fb={fb} is pixel-exact', flush=True)
                    return elapsed, first
                if not first_colour and len(matched) == len(groups):
                    return elapsed, first
            sleep(.002 if self.dry else .005)
        raise TimeoutError(f'Scanout probes missed after tap {point}: {list(first)} of {list(groups)}')

    def go(self, screen):
        name = 'fil1' if screen == 'filament' else screen
        self.tap(PRESS[screen], {'rail': self.refs['gates'][name]})

    def record(self, label, ms):
        name = f'{self.arm}/{self.mode}/{label}'
        self.samples[name].append(ms)
        with (self.session / 'samples.jsonl').open('a') as log:
            print(json.dumps(dict(block=self.block_id, metric=name, ms=ms)), file=log)

    def await_snapshot(self, origin, colour='f2f2ee'):
        token = monotonic_ns()
        write(self.session / 'snapshot-request.json', dict(token=token, origin=origin, colour=colour))
        if not self.dry:
            self.app.send_signal(signal.SIGUSR1)
        self.wait(f'fresh Filament snapshot from {origin} ({colour})',
                  lambda: read(self.session / 'snapshot-ack.json', {}).get('token') == token)

    def run_block(self, i, arm, snapshots):
        self.block_id, self.arm = i, arm
        self.mode = 'snapshots' if snapshots else 'retained'
        self.refs = read(HERE / (arm + '-probes.json'))
        write(self.session / 'colour.json', 'f2f2ee')
        for file in ('app-state.json', 'app-counters.json', 'touch.json', 'snapshot-request.json', 'snapshot-ack.json'):
            (self.session / file).unlink(missing_ok=True)
        self.pid_path.unlink(missing_ok=True)
        before = self.fb_id()
        app_dir = HERE / arm
        env = dict(os.environ, KOBRA_MOONRAKER=f'http://127.0.0.1:{self.port}', KOBRA_TAB='home',
                   KOBRA_INSTANT_NAV=str(int(snapshots)), KOBRA_INSTANT_NAV_EFFECT='cut', KOBRA_DIM_AFTER='900',
                   KOBRA_LVGL_STOCK='1', KOBRA_PERF='0', KOBRA_CACHE=str(app_dir / 'cache'),
                   ACE_BENCH_SESSION=str(self.session), KOBRA_FBCON_STATE=str(self.tmp / 'fbcon'))
        for key in ('KOBRA_BOOT_STAGE', 'KOBRA_DEMO', 'KOBRA_SPLASH_SHOWN'):
            env.pop(key, None)
        if self.dry:
            command = [sys.executable, str(HERE / 'panel_fixture.py'), 'dry-app', str(self.session),
                       str(self.pid_path), arm, str(self.port)]
        else:
            command = ['nice', '-n', '10', 'python', '-B', str(HERE / 'panel_app.py')]
        print(f'block {i} {arm} {self.mode} prior_fb={before}', flush=True)
        self.app = self.spawn(f'app-{i}', command, cwd=app_dir, env=env)
        try:
            self.wait(f'{arm} app pid file', lambda: pid_from(self.pid_path) == self.app.pid)
            def new_first_scanout():
                fb = self.fb_id()
                return fb if fb and fb != before else None
            self.wait(f'{arm} first scanout fb id change', new_first_scanout)
            self.scanout = DryScanout(self.session, self.refs) if self.dry else RealScanout()
            home = self.refs['gates']['home']
            addresses = {(x, y) for x, y, _ in home}

            def home_visible():
                sample = self.scanout.sample(addresses)
                return sample is not None and self.matches(sample[1], home)

            self.wait(f'{arm} first Home pixels', home_visible)
            self.wait('retained Files and Filament roots ready', lambda: read(self.session / 'app-state.json', {}).get('prebuilt'))
            for _ in range(SAMPLES):
                for origin in ('home', 'files'):
                    if snapshots:
                        self.await_snapshot(origin)
                    groups = {'rail': self.refs['gates']['fil1'], **self.refs['routes'][origin]}
                    total, _ = self.tap(PRESS['filament'], groups)
                    self.record(origin + '→filament', total)
                    if origin == 'home':
                        self.go('files')
                for target in ('fil2', 'fil1'):
                    groups = self.refs['slots'][target]
                    _, times = self.tap(SLOT_PRESS[arm][target], groups)
                    for label, elapsed in times.items():
                        self.record('slot-' + label, elapsed)
                self.go('home')
            self.rss.append((i, arm, self.mode, self.app_rss()))
            print(f'block {i} complete rss_kib={self.rss[-1][-1]} mem_available_kib={self.memory()}', flush=True)
            if i == 7:  # final snapshot-enabled candidate block
                write(self.session / 'colour.json', '0086d6')
                self.await_snapshot('home', '0086d6')
                self.tap(PRESS['filament'], {'rail': self.refs['gates']['blue']}, first_colour=True)
        finally:
            self.stop_app()
            if counters := read(self.session / 'app-counters.json'):
                print(f'block {i} renderer counters {counters}', flush=True)

    def app_rss(self):
        text = Path(f'/proc/{self.app.pid}/status').read_text()
        return next(int(line.split()[1]) for line in text.splitlines() if line.startswith('VmRSS:'))

    def save_summary(self):
        def stat(values):
            ordered = sorted(values)
            n = len(ordered)
            return dict(n=n, median_ms=(ordered[(n - 1) // 2] + ordered[n // 2]) / 2,
                        p95_ms=ordered[(95 * n + 99) // 100 - 1])
        if any(len(values) < 24 for values in self.samples.values()) or len(self.samples) != 14:
            raise RuntimeError(f'Incomplete paired metrics: {[(k, len(v)) for k, v in self.samples.items()]}')
        write(self.session / 'summary.json', dict(data={k: stat(v) for k, v in self.samples.items()}, rss=self.rss,
              mem_before_kib=self.before, mem_after_kib=self.memory(), min_kib=self.min_memory))

    def test(self):
        if not self.owns_lock():
            raise RuntimeError('Missing exact panel lock owner')
        self.before = self.memory()
        self.health()
        if normal_pid(self.deployed, self.dry) is None:
            raise RuntimeError('Preflight needs exactly one deployed python main.py')
        print(f'MemAvailable before={self.before} KiB', flush=True)
        self.restore = True  # app.sh stop can fail after changing the panel
        stopped = run(['sh', 'app.sh', 'stop'], cwd=self.deployed, stdin=DEVNULL, timeout=8)
        if stopped.returncode and normal_pid(self.deployed, self.dry) is not None:
            raise RuntimeError(f'Deployed app stop failed: {stopped.returncode}')
        self.wait('deployed app stopped', lambda: not normal_processes(self.deployed, self.dry))
        proxy = [sys.executable, str(HERE / 'panel_fixture.py'), 'proxy', str(self.session),
                 str(self.port), '.55' if self.dry else '0']
        self.proxy = self.spawn('proxy', proxy)
        self.wait('fake Moonraker HTTP 200 from own pid', self.proxy_ready)
        if self.dry:
            check = [sys.executable, str(HERE / 'panel_fixture.py'), 'check-client', str(self.session)]
            env = dict(os.environ, PYTHONPATH=str(HERE / 'base'), KOBRA_MOONRAKER=f'http://127.0.0.1:{self.port}')
            run(check, env=env, check=True, timeout=12)
        for i, (arm, snapshots) in enumerate(ORDER, 1):
            self.run_block(i, arm, snapshots)
        if (self.session / 'unexpected-writes.log').exists():
            raise RuntimeError('Unexpected write attempted against the fixture')

    def cleanup(self):
        self.stop_app()
        self.stop(self.proxy)
        if self.restore:
            if not self.stock_alive():
                raise RuntimeError('K3SysUi missing. Stop and request lead intervention before restoration.')
            if not self.dry and (self.tmp / 'fbcon').exists():
                # A normal KMS close restores this route. Recover if the test app was terminated mid-close.
                with (self.session / 'restore.log').open('wb') as log:
                    try:
                        recovery = run([sys.executable, '-B', '-c', 'from kms_restore import restore_console; restore_console()'],
                                       cwd=HERE / 'base', env=dict(os.environ, KOBRA_FBCON_STATE=str(self.tmp / 'fbcon')),
                                       stdin=DEVNULL, stdout=log, stderr=log, timeout=4)
                        if recovery.returncode:
                            print(f'KMS console recovery exited {recovery.returncode}; see restore.log', flush=True)
                    except (OSError, TimeoutExpired) as error:
                        print(f'KMS console recovery failed: {error}', flush=True)
            if not normal_processes(self.deployed, self.dry):
                run(['sh', 'app.sh', 'start'], cwd=self.deployed, stdin=DEVNULL, timeout=8)
            normal = self.wait('exactly one restored python main.py with deployed cwd',
                               lambda: normal_pid(self.deployed, self.dry), seconds=20, cleanup=True)
            print(f'verified restored PID={normal} cwd={self.deployed} MemAvailable={self.memory()} KiB', flush=True)
            if (self.tmp / 'app.log').is_file():
                (self.session / 'app.log').write_bytes((self.tmp / 'app.log').read_bytes())
                (self.tmp / 'app.log').unlink()
            (self.tmp / 'app.log.1').unlink(missing_ok=True)
        if self.owns_lock():
            (self.tmp / 'ace-filament-last-release').write_text(str(int(time())) + '\n')
            (self.lock / 'owner').unlink()
            self.lock.rmdir()
            print('released own panel lock', flush=True)


def main():
    session, owner = Path(sys.argv[1]).resolve(), sys.argv[2]
    runner = Runner(session, owner)

    def interrupted(*_):
        raise InterruptedError('Panel runner interrupted')

    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, interrupted)
    start = monotonic()
    try:
        runner.test()
    finally:
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(sig, signal.SIG_IGN)
        runner.cleanup()
        print(f'runner total {monotonic() - start:.3f}s', flush=True)
    runner.save_summary()


if __name__ == '__main__':
    main()
