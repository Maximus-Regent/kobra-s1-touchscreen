"""Run a sealed design capture archive with host LVGL and emulated scanout."""

import os
from pathlib import Path
from runpy import run_path
import subprocess
import struct
import sys
import time
from types import SimpleNamespace


archive, out = map(lambda name: Path(name).resolve(), sys.argv[1:])
script_dir = Path(__file__).resolve().parent
out.mkdir(parents=True)
stage = out / 'staged'
stage.mkdir()
subprocess.run(['tar', '-xf', str(archive), '-C', str(stage)], check=True)
tools = stage / 'tools'
source = stage / 'l8-kms'
sys.path.insert(0, str(tools))
emulated = SimpleNamespace(**run_path(str(script_dir / 'panel-l8-dry.py')))

panel = emulated.import_runner(tools)
panel.ROOT = stage
panel.RUNTIME = out / 'runtime'
panel.APP_PID = panel.RUNTIME / 'app.pid'
panel.LOCK = out / 'panel.lock'
owner = f'integ {int(time.time())}'
panel.LOCK.write_text(owner + '\n')

if 'EVIOCSCLOCKID' in (source / 'queued_pointer.py').read_text():
    def monotonic_event(kind, code, value):
        seconds, micros = divmod(time.monotonic_ns() // 1000, 1_000_000)
        return struct.pack('llHHi', seconds, micros, kind, code, value)

    panel.rp.ev = monotonic_event

import panel_design as capture

capture.PROXY_PORT = 0
panel.panel.stock_paused = panel.panel.check_openers = panel.panel.stopped = lambda *_: None
panel.panel.normal = lambda _: 42
panel.panel.deployed_processes = lambda: ([], [])
panel.stop_deployed = lambda _: None
panel.kernel_failed = lambda: False
panel.restore = lambda _: print('Emulated panel restored', flush=True)
panel.restore_command = lambda _: ['/bin/true']


def preflight(reservation, stock):
    if panel.LOCK.read_text().strip() != reservation:
        raise RuntimeError('Emulated panel reservation lost')
    panel.health(stock)


def fbid():
    try:
        return int((capture.RUN / 'front').read_text()), 'emulated app', 'active=1'
    except FileNotFoundError:
        return None, None, None


def launch():
    os.chdir(capture.RUN)
    (capture.RUN / 'front').unlink(missing_ok=True)
    fifo = capture.RUN / 'input.fifo'
    if not fifo.exists():
        os.mkfifo(fifo)
    return [sys.executable, '-B', str(script_dir / 'panel-l8-dry-app.py'), str(tools), 'design']


panel.preflight = preflight
panel.rp.fbid = fbid
capture.boot_frames = lambda _env: None  # Bootscreen's native handoff replay covers ownership and receipt.
capture.app_command = launch
os.chdir(capture.ROOT)
source.joinpath('fonts').unlink()
source.joinpath('fonts').symlink_to('/home/z/design-host/run/fonts')
source.joinpath('fx_snapshot.so').unlink()
source.joinpath('fx_snapshot.so').symlink_to(script_dir.parent / 'perf/instant-nav/build/host/fx_snapshot.so')
if (stage / 'combined-tab-memory').is_file() or (stage / 'live-tabs').is_file():
    assert source.joinpath('hero_tint_worker').stat().st_mode & 0o777 == 0o755
else:
    source.joinpath('hero_tint_worker').unlink(missing_ok=True)
# Exercise the real launcher imports in a new interpreter with no LVGL in sys.path.
entrypoint = source / 'main.py'
body = entrypoint.read_text()
binding = "sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')"
assert body.count(binding) == 1
entrypoint.write_text(body.replace(binding, "sys.path.insert(0, '/home/z/design-host/pylv')"))
bootstrap = ("import importlib.util, sys;"
             "assert importlib.util.find_spec('lvgl') is None;"
             "sys.path[:0] = sys.argv[1:];"
             "import panel_design_app;"
             "assert 'lvgl' in sys.modules")
subprocess.run([sys.executable, '-I', '-B', '-c', bootstrap, str(source), str(tools)], cwd=source,
               env=dict(os.environ, KOBRA_CAPTURE_DIR=str(out), KOBRA_LOG_PATH=str(out / 'bootstrap.log'),
                        KOBRA_LVGL_STOCK='1', KOBRA_INTEG_FIXTURE_GCODES=str(stage / 'gcodes')),
               check=True)
print('Clean interpreter launcher import passed', flush=True)
os.environ.update(KOBRA_DRY_APP_ASSETS=str(source), KOBRA_DRY_ICONS=str(source / 'assets/lucide-sub.ttf'),
                  KOBRA_CJK_FONT='/home/z/design-host/NotoSansHans-Medium.otf')

if (tools / 'panel_adaptive.py').is_file():
    import panel_adaptive as adaptive

    # The physical identity guard requires an actual loopback listener on 7199.
    capture.PROXY_PORT = 7199
    adaptive.dmesg = lambda: 'host mock kernel log\n'
    adaptive.check_idle = lambda: None
    adaptive.deployed_signature = lambda reference: reference['signature']
    adaptive.service_identities = lambda _: {}
    adaptive.SOAK_SECONDS = 6
    adaptive.R3_DWELL_SECONDS = 5
    adaptive.R3_BROWSE_SECONDS = 6
    os.environ['KOBRA_HERO_TINT_WORKER'] = '0'
    if (stage / 'combined-tab-memory').is_file():
        import panel_idle_compare as compare

        compare.PRODUCTION_WARM_SECONDS = 5
        compare.TAB_IDLE_SECONDS = 3
        compare.CUT_WARM_SECONDS = 5
        compare.FADE_TRIALS = 0
        compare.CHECK_LATENCIES = False
    guard = adaptive.Safety(42, '[0.1] Old OOM line', {})
    guard.check_kernel('[0.1] Old OOM line')
    guard.sample_pressure(39 * 1024, 1)
    guard.sample_pressure(45 * 1024, 2)
    guard.sample_pressure(39 * 1024, 3)
    for fail in (lambda: guard.sample_pressure(39 * 1024, 5.1),
                 lambda: guard.sample_pressure(35 * 1024, 6),
                 lambda: guard.check_kernel('[0.2] Out of memory: Killed process 4')):
        try:
            fail()
        except RuntimeError:
            pass
        else:
            raise AssertionError('Adaptive pressure or OOM guard failed to abort')
    supervisor = source / 'kobra-ui.sh'
    body = supervisor.read_text()
    begin = body.index('stock_paused() {\n')
    end = body.index('\npause_stock() {\n', begin)
    supervisor.write_text(body[:begin] + 'stock_paused() { return 0; }\n' + body[end:])
    source_main = source / 'main.py'
    entry = '        from panel_design_app import build\n'
    body = source_main.read_text()
    assert body.count(entry) == 1
    source_main.write_text(body.replace(entry,
        "        from runpy import run_path\n"
        "        argv = sys.argv\n"
        f"        sys.argv = [argv[0], {str(tools)!r}, 'design', 'install']\n"
        f"        run_path({str(script_dir / 'panel-l8-dry-app.py')!r})\n"
        "        sys.argv = argv\n" + entry))
    bins = out / 'bin'
    bins.mkdir()
    fixtures = {
        'ps': "printf '42 1 0 T /fake/K3SysUi\\n43 1 0 S /fake/wpa_supplicant wlan0\\n'",
        'ifconfig': "printf 'wlan0 inet addr:127.0.0.1\\n'",
        'wpa_cli': "printf 'wpa_state=COMPLETED\\n'",
        'python': 'test "$1" != kms_restore.py || exit 0\nexec ' + sys.executable + ' "$@"',
        'reboot': 'exit 99',
    }
    for name, body in fixtures.items():
        stub = bins / name
        stub.write_text('#!/bin/sh\n' + body + '\n')
        stub.chmod(0o755)
    os.environ.update(PATH=str(bins) + ':' + os.environ['PATH'],
                      PYTHONPATH='/home/z/design-host/pylv', PYTHONDONTWRITEBYTECODE='1')
    original_supervised = adaptive.supervised
    measured = adaptive.health

    def host_supervised(env, stock, safety):
        env['PYTHONPATH'] = os.environ['PYTHONPATH']
        os.chdir(capture.RUN)
        fifo = capture.RUN / 'input.fifo'
        if not fifo.exists():
            os.mkfifo(fifo)
        return original_supervised(env, stock, safety)

    def host_budget(pid):
        # Host glibc and emulated frame pages use a different RSS accounting.
        fields = measured(pid)
        config = __import__('json').loads(capture.CONFIG.read_text())
        printing = config.get('status', {}).get('print_stats', {}).get('state') == 'printing'
        return dict(fields, rss_kib=(39 if printing else 54) * 1024,
                    mem_available_kib=(69 if printing else 50) * 1024)

    adaptive.supervised = host_supervised
    adaptive.health = host_budget
    adaptive.run(owner, 42)
    assert (stage / 'restored').is_file(), 'Restoration verification missing'
    if (stage / 'adaptive-r3').is_file():
        print('Emulated RICH dwell, browse and timed LEAN smaps completed', flush=True)
    else:
        print('Emulated RICH, LEAN and owned warm-restart lifecycle completed', flush=True)
    raise SystemExit(0)

if (tools / 'panel_idle_compare.py').is_file():
    import panel_idle_compare as compare

    compare.SETTLE_SECONDS = 12
    compare.PLATEAU_SECONDS = 3
    compare.PLATEAU_FREE_SWING_KIB = float('inf')
    compare.SAMPLE_SECONDS = 3
    compare.GROW_LIMIT_SECONDS = 45
    compare.FADE_TRIALS = 0
    compare.CHECK_LATENCIES = False
    compare.MEASURE_PRODUCTION = False
    if (stage / 'release-tabs').is_file():
        compare.PRODUCTION_WARM_SECONDS = 5
        compare.TAB_IDLE_SECONDS = 3
        compare.CUT_WARM_SECONDS = 5
        if (stage / 'live-tabs').is_file():
            os.environ['KOBRA_HERO_TINT_WORKER'] = '0'
        capture.candidate = compare.tab_suite
    elif (stage / 'production-rail').is_file():
        compare.PRODUCTION_WARM_SECONDS = 5
        capture.candidate = compare.production
    else:
        capture.candidate = compare.compare
elif (tools / 'panel_performance.py').is_file():
    import panel_performance as perf

    original_idle = perf.sample_idle

    def short_idle(stock, pid, run, seconds=60):
        return original_idle(stock, pid, run, min(3, seconds))

    perf.sample_idle = short_idle
    perf.LEAN_SECONDS = 3
    perf.CHECK_LEAN_GATES = False  # The host renderer has different process accounting.
    perf.fades = lambda *_: print('Native fade watchdog and page cadence are covered by the FX60 host suite', flush=True)
    if not (source / 'printmode.py').is_file():
        perf.lean_print = lambda *_: print('LEAN probe awaits the owner export', flush=True)
    perf.run_perf(owner, 42)
    assert (stage / 'restored').is_file(), 'Restoration verification missing'
    print('Emulated performance arms and raw evidence export completed', flush=True)
    raise SystemExit(0)

capture.run_session(owner, 42)
assert (stage / 'restored').is_file(), 'Restoration verification missing'
print(f'Emulated app scanout captures in {capture.CAPTURES}', flush=True)
