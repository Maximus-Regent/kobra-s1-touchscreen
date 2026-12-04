"""Run the extracted supervisor with simulated DRM, Moonraker and WLAN."""
import ast
from copy import deepcopy
import errno
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from threading import Lock
from types import SimpleNamespace


def load_app_methods(path, class_name, *names, globals_=None):
    tree = ast.parse(path.read_text(), filename=str(path))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    body = [f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name in names]
    assert len(body) == len(names)
    namespace = dict(globals_ or {})
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), 'exec'), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in names}, globals=namespace)


def rejected(fn):
    raise AssertionError('unexpected printer action: %r' % (fn,))


def run_home_hooks(marker, frame, expect_marker=True):
    from stock_ui import mark_home_ready

    log = SimpleNamespace(exception=rejected)
    home_events = []
    display = SimpleNamespace(present=lambda **kw: frame, atomic=True,
                              drm_fd=7 if frame is not None else None, service=lambda: False)
    # One iteration executes the exact readiness gate, then leaves the event loop.
    methods = load_app_methods(Path('main.py'), 'App', 'startup_frame', 'run', globals_={
        'BROWSE_VIEWS': {'home': 'home'}, 'startup_event': home_events.append,
        'mark_home_ready': mark_home_ready, '_stop_requested': False, 'log': log, 'os': os, 'time': time,
        'signal': SimpleNamespace(set_wakeup_fd=lambda *args, **kwargs: -1),
    })
    noop = lambda: None
    fixture = SimpleNamespace(view='home', failed_view=None, first_frame_rendered=False,
                              supervisor_ready=marker, home_scanned_out=False, home_reported=False,
                              display_pipeline=display, boot_reveal=None, update_priority=noop,
                              ui_priority=SimpleNamespace(service=noop, first_frame=noop, close=noop),
                              moon=SimpleNamespace(start_background=noop),
                              disp=SimpleNamespace(remove_event_cb_with_user_data=lambda *a: None),
                              pointer=SimpleNamespace(error=None, close=noop, reports=SimpleNamespace(queue=[]),
                                                      fd=8),
                              idle_input_ready=False, snapshots=None, _wake_pending=False,
                              backlight=lambda _: None)
    fixture.request_update = noop
    fixture.rail_slide_active = lambda: False
    fixture.rail_target = None
    fixture.startup_frame = lambda event: methods.startup_frame(fixture, event)
    display.flip_deadline = None
    display.close = noop

    def wait(*_):
        methods.globals['_stop_requested'] = True
        return ()

    fixture.ui_wake = SimpleNamespace(write_fd=1, wait=wait, fd=5)
    methods.globals['lv'] = SimpleNamespace(timer_handler=lambda: (fixture.startup_frame(None), 100)[1])
    fixture.memory_budget = None
    methods.run(fixture)
    assert home_events.count('home rendered') == 1
    if frame is not None and expect_marker:
        assert Path(marker).is_file()
    else:
        assert not Path(marker).exists()


def moon_get(path, state=None, *, hub=None, machine=None, mmu=None, queue=None, target=0, nozzle=24, bed=24):
    state = state or os.environ.get('TEST_PRINT', 'standby')
    stopped = {'dryer_status': 'stop', 'dryer_target_temp': 0}
    if machine is None:
        machine = {'num_units': 1, 'unit_0': stopped, 'unit_1': stopped}
        if os.environ.get('TEST_DRYING') == '1':
            machine['unit_0'] = {'dryer_status': 'drying', 'dryer_target_temp': 45}
    idle_mmu = dict(action=os.environ.get('TEST_MMU_ACTION', 'Idle'), operation='', is_paused=False,
                    print_state='unknown', espooler_active='',
                    filament_direction=0, gate_status=[1], num_gates=1)
    if path == '/server/info':
        return dict(klippy_connected=True, klippy_state='ready')
    if path == '/server/job_queue/status':
        return {'queued_jobs': queue or [], 'queue_state': 'paused'}
    if path == '/printer/objects/list':
        return {'objects': ['heaters', 'mmu_machine'] + (['filament_hub'] if hub is not None else [])}
    assert path.startswith('/printer/objects/query?'), path
    result = {
        'heaters': {'available_heaters': ['extruder', 'heater_bed', 'heater_generic chamber']},
        'print_stats': {'state': state},
        'idle_timeout': {'state': 'standby'},
        'webhooks': {'state': 'ready'},
        'mmu': dict(idle_mmu, **(mmu or {})),
        'mmu_machine': machine,
        'extruder': {'target': 0, 'temperature': nozzle},
        'heater_bed': {'target': 0, 'temperature': bed},
        'heater_generic chamber': {'target': target},
    }
    if hub is not None:
        assert '&filament_hub' in path or path.endswith('heaters=available_heaters')
        result['filament_hub'] = {'filament_hubs': hub, 'ext_spool_status': 'ready', 'cutter_state': 0}
    if 'print_stats' in path and 'extruder=target' in path:
        assert 'heater_generic%20chamber=target' in path and 'heaters=available_heaters' in path
        assert 'extruder=target,temperature' in path and 'heater_bed=target,temperature' in path
    return {'status': result}


def fake_python(argv):
    import reboot_guard
    import stock_ui

    operation, *args = argv
    events = Path(os.environ['TEST_EVENTS'])
    reboot_guard.get = moon_get
    if operation == 'main.py':
        if os.environ['TEST_APP'] == 'crash':
            with events.open('a') as record:
                record.write('crash\n')
            return 1
        frame = None if os.environ['TEST_APP'] == 'fbdev' else 1000
        run_home_hooks(os.environ['KOBRA_UI_READY'], frame, expect_marker=os.environ['TEST_APP'] != 'legacy')
        with events.open('a') as record:
            record.write('home KMS\n' if frame else 'home fbdev\n')
        while True:
            time.sleep(1)
    if operation == 'kms_restore.py':
        return 0
    if operation == 'stock_ui.py':
        if args == ['panel-light']:
            stock_ui.BACKLIGHT = events.parent / os.environ['TEST_PANEL']
            return stock_ui.main(args)
        parent, app = map(int, args[:2])
        fake_stock = int(os.environ['TEST_STOCK'])
        assert all(int(pid) == fake_stock for pid in args[4:])
        original_link = stock_ui.link_to
        stock_ui.link_to = lambda p, v: str(v).startswith('/dev/') or original_link(p, v)
        stock_ui.wifi_workers_independent = lambda: True
        return stock_ui.main(args)
    if operation == 'reboot_guard.py':
        def observe_reboot(command, **kwargs):
            assert command == ['reboot'] and Path('.skip-once').is_file()
            with events.open('a') as record:
                record.write('reboot\n')

        reboot_guard.os.sync = lambda: None
        reboot_guard.subprocess.run = observe_reboot
        return reboot_guard.main(args)
    raise AssertionError(argv)


def guard_tests(app):
    sys.path.insert(0, str(app))
    import reboot_guard as guard
    from unittest.mock import patch
    from urllib.error import URLError

    def native_hub(*, dryer='stop', target=0, remain=0, slot='ready'):
        return {'status': 'ready', 'slots': [{'status': slot}],
                'dryer_status': {'status': dryer, 'target_temp': target, 'remain_time': remain}}

    original = guard.get
    def passes(**kw):
        guard.get = lambda path: moon_get(path, **kw)
        return guard.preflight()

    assert passes()
    assert passes(machine={'num_units': 0})
    assert passes(hub=[native_hub()])
    assert passes(nozzle=49.9, bed=44.9)
    for fixture in (
        {'state': 'printing'}, {'state': 'paused'}, {'state': 'complete'},
        {'queue': [{'job_id': '1'}]}, {'target': 43}, {'target': float('nan')},
        {'nozzle': 50}, {'bed': 45}, {'nozzle': None}, {'bed': float('nan')},
        {'machine': {'num_units': 1, 'unit_0': {'dryer_status': 'drying', 'dryer_target_temp': 45}}},
        {'machine': {'num_units': 1, 'unit_0': {'dryer_status': 'stop', 'dryer_target_temp': 45}}},
        {'machine': {'num_units': 1, 'unit_0': dict(dryer_status='stop', dryer_target_temp=0,
                                                   dryer_remaining=5)}},
        {'machine': {'num_units': 2, 'unit_0': {'dryer_status': 'stop', 'dryer_target_temp': 0}}},
        {'hub': [native_hub(dryer='drying', target=45)]},
        {'hub': [native_hub(remain=5)]},
        {'hub': [native_hub(slot='preload')]},
        {'mmu': {'action': 'Loading'}}, {'mmu': {'operation': 'unload'}}, {'mmu': {'is_paused': True}},
        {'mmu': {'print_state': 'printing'}}, {'mmu': {'espooler_active': 'extruder'}},
        {'mmu': {'filament_direction': -1}}, {'mmu': {'gate_status': [-1]}}, {'mmu': {'action': None}},
    ):
        try:
            passes(**fixture)
        except ValueError:
            pass
        else:
            raise AssertionError('unsafe state accepted: %r' % fixture)
    guard.get = original
    print('GET inputs: cool standby passes; active jobs, heater targets, 50/45 C actual limits, drying and ACE actions block')

    from contextlib import redirect_stderr
    from io import BytesIO, StringIO

    def recorded_get(request, timeout):
        assert request.get_method() == 'GET' and timeout == 3
        assert request.full_url == 'http://127.0.0.1:7125/server/info'
        return BytesIO(b'{"result":{"klippy_state":"ready"}}')

    with patch.object(guard, 'urlopen', recorded_get):
        assert guard.get('/server/info') == {'klippy_state': 'ready'}
    dry = app / '.skip-once'
    with (patch.object(guard, 'preflight', side_effect=[None, ValueError('print started')]),
          patch.object(guard.os, 'sync', lambda: None),
          patch.object(guard.subprocess, 'run', rejected)):
        try:
            guard.guarded_reboot(stock=True, parent=os.getppid(), automatic=True)
        except ValueError as error:
            assert str(error) == 'print started'
        else:
            raise AssertionError('second preflight did not abort')
        assert not dry.exists()
    print('Final guard rechecks after marker sync and removes its marker if a print starts')

    held = load_app_methods(app / 'main.py', 'App', 'settings_actions', 'system_reboot', 'to_stock', globals_={
        'button': lambda *a, **kw: buttons.append((a[5], kw)), 'ACT_H': 68, 'G': 8,
        'os': os, 'sys': sys, 'HERE': str(app), 'time': time,
    })
    buttons = []
    screen = SimpleNamespace(reboot_pending=False, moon=SimpleNamespace(busy={}, notice=None),
                             ui_wake=SimpleNamespace(notify=lambda: None), reboot=rejected)
    screen.st = lambda: screen.state
    screen.printing = lambda: screen.state.get('active', False)
    screen.to_stock = lambda: held.to_stock(screen)
    screen.system_reboot = lambda mode: held.system_reboot(screen, mode)
    held.settings_actions(screen, None, 216, True)
    assert buttons[0][0] == 'Stock screen (Wi-Fi setup)' and 'on_hold' not in buttons[0][1]
    buttons.clear()
    held.settings_actions(screen, None, 216, False)
    label, wifi = buttons[0]
    assert label == 'Stock screen (Wi-Fi setup)' and 'restarts printer' in wifi['sub']
    assert 'cb' not in wifi and 'on_hold' in wifi
    with patch('subprocess.run', rejected):
        for state, busy, reason in (({}, {}, 'status'), ({'online': True, 'stale': True}, {}, 'status'),
                                    ({'online': True, 'active': True}, {}, 'print'),
                                    ({'online': True}, {'filament': 'Unloading'}, 'operation')):
            screen.state, screen.moon.busy = state, busy
            wifi['on_hold']()
            assert reason in screen.moon.notice[0] and screen.moon.notice[1]
            assert not dry.exists()
    screen.state, screen.moon.busy = {'online': True}, {}

    def guard_command(argv, *, capture_output, text):
        assert argv[2:4] == ['reboot', 'stock'] and capture_output and text
        err = StringIO()
        with redirect_stderr(err), patch.object(guard.os, 'getppid', lambda: os.getpid()):
            rc = guard.main(argv[2:])
        return SimpleNamespace(returncode=rc, stderr=err.getvalue())

    def inline_thread(*, target, daemon):
        assert daemon
        return SimpleNamespace(start=target)

    def offline_get(_):
        raise URLError('Moonraker is offline')

    for get, reason in ((lambda path: moon_get(path, state='paused'), 'paused'),
                        (lambda path: moon_get(path, target=60), 'target'),
                        (lambda path: moon_get(path, nozzle=175), 'Cooling down — try again in a few minutes.'),
                        (lambda path: moon_get(path, bed=45), 'Cooling down — try again in a few minutes.'),
                        (lambda path: moon_get(path, hub=[native_hub(dryer='drying', target=45)]), 'dryer'),
                        (lambda path: moon_get(path, mmu={'action': 'Selecting'}), 'ACE filament operation'),
                        (offline_get, 'offline')):
        with (patch.object(guard, 'get', get), patch.object(subprocess, 'run', guard_command),
              patch('threading.Thread', inline_thread), patch.object(guard.os, 'sync', rejected)):
            wifi['on_hold']()
            assert screen.moon.notice[1] and reason in screen.moon.notice[0]
            assert not dry.exists() and not screen.reboot_pending
    print('Settings Wi-Fi hold: reports print/unknown/heater/dryer/MMU refusals without marker or reboot')

    confirmed = []

    def accept_command(argv, **kwargs):
        if argv == ['reboot']:
            assert dry.is_file() and kwargs == {'check': True}
            confirmed.append('stock reboot')
            return
        return guard_command(argv, **kwargs)

    with (patch.object(guard, 'get', moon_get), patch.object(subprocess, 'run', accept_command),
          patch('threading.Thread', inline_thread), patch.object(guard.os, 'sync', lambda: None)):
        wifi['on_hold']()
    assert confirmed == ['stock reboot'] and dry.is_file()
    start = (app / 'app.sh').read_text().split('\nstart() {\n', 1)[1].split('\nstop() {\n', 1)[0]
    marker_path, rest = start.split('\n    cd "$APP_ROOT"', 1)
    assert 'kobra-ui.sh' in rest
    run_start = ('APP_ROOT=$1\nkill_app() { :; }\nlog() { printf "%s\\n" "$*"; }\nstart() {\n'
                 + marker_path + '\n    echo normal-start\n}\nstart')
    result = subprocess.run(['/bin/sh', '-c', run_start, 'test-app-start', str(app)],
                            capture_output=True, text=True, timeout=5, check=True)
    assert 'normal-start' in result.stdout and dry.is_file()
    dry.write_text('fixture-previous-boot\n')
    result = subprocess.run(['/bin/sh', '-c', run_start, 'test-app-start', str(app)],
                            capture_output=True, text=True, timeout=5, check=True)
    assert 'skipped once' in result.stdout and not dry.exists()
    print('Settings Wi-Fi hold: safe reboot writes one marker, and the stock boot consumes it')

    for state in ('complete', 'cancelled', 'error'):
        confirmed.clear()
        with (patch.object(guard, 'get', lambda path: moon_get(path, state=state)),
              patch.object(subprocess, 'run', accept_command), patch.object(guard.os, 'sync', lambda: None)):
            guard.guarded_reboot(stock=True, parent=os.getppid(), automatic=True)
        assert confirmed == ['stock reboot']
        dry.unlink()
    print('Guarded automatic fallback accepts complete, cancelled and error with confirmed idle hardware')
    flag = app / '.no-auto-reboot'
    uptime = SimpleNamespace(read_text=lambda: '900.00 1.00')
    boot = SimpleNamespace(read_text=lambda: 'one\n')
    with (patch.object(guard, 'UPTIME', uptime), patch.object(guard, 'BOOT_ID', boot),
          patch.object(guard.time, 'time', return_value=10000) as wallclock):
        guard.arm_hold(flag)
        assert guard.hold_active(flag)
        wallclock.return_value = 30000  # Same-boot expiry does not depend on NTP.
        uptime.read_text = lambda: '3599.00 1.00'
        assert guard.hold_active(flag)
        uptime.read_text = lambda: '3600.00 1.00'
        assert not guard.hold_active(flag)
        boot.read_text = lambda: 'two\n'
        wallclock.return_value = 12699
        assert guard.hold_active(flag)
        wallclock.return_value = 12700
        assert not guard.hold_active(flag)
        wallclock.return_value = 9900
        uptime.read_text = lambda: '12.00 1.00'
        assert guard.hold_active(flag)
        uptime.read_text = lambda: '2700.00 1.00'
        assert not guard.hold_active(flag)
    flag.unlink()
    print('Panel flag expires at 45 minutes across app restarts and reboot, including a slow boot clock')
    guard.arm_hold(flag)
    with (patch.object(guard, 'preflight') as planned,
          patch.object(subprocess, 'run') as reboot, patch.object(guard.os, 'sync', lambda: None)):
        guard.guarded_reboot(stock=False, parent=os.getppid(), panel=True)
        assert planned.call_count == 2
        assert all(c.kwargs == {'states': ('standby',), 'minimum_kib': 60 * 1024} for c in planned.call_args_list)
        reboot.assert_called_once_with(['reboot'], check=True)
    for timing in ('before', 'during'):
        if timing == 'before':
            dry.touch()
        with (patch.object(guard, 'get', moon_get),
              patch.object(guard.os, 'sync', dry.touch), patch.object(subprocess, 'run') as reboot):
            try:
                guard.guarded_reboot(stock=False, parent=os.getppid(), panel=True)
            except ValueError as error:
                assert 'stock is scheduled' in str(error)
            else:
                raise AssertionError('planned reboot unexpectedly accepted a stock marker')
            reboot.assert_not_called()
        assert dry.is_file()
        dry.unlink()
    flag.unlink()
    print('Authorized reboot rechecks the idle and cool prerequisites, and refuses early or late .skip-once')

    methods = load_app_methods(app / 'main.py', 'App', 'offline_actions', 'scr_offline', 'schedule_stock_screen',
                              globals_={
        'button': lambda *a, **kw: buttons.append((a[5], kw)), 'STATUS_W': 344, 'ACT_H': 68, 'G': 8, 'time': time,
    })
    moon = load_app_methods(app / 'moon.py', 'Moon', 'retry_connection',
                            globals_={'time': time, 'RETRY_FEEDBACK_SECONDS': 15})
    class OfflineMoon:
        retry_connection = moon.retry_connection
        retry_status = None
        _retry_lock = Lock()
        _retry_subscription = SimpleNamespace(set=lambda: effects.append('retry wake'))
        notify = staticmethod(lambda: None)
        send = staticmethod(rejected)

    buttons, effects = [], []
    safe = SimpleNamespace(moon=OfflineMoon(), to_stock=rejected, reboot=rejected, hard_exit=rejected,
                           ui_wake=SimpleNamespace(notify=lambda: None))
    safe.schedule_stock_screen = lambda: methods.schedule_stock_screen(safe)
    methods.offline_actions(safe, None, False, False, safe.moon.retry_connection)
    assert not buttons and not effects
    methods.offline_actions(safe, None, True, False, safe.moon.retry_connection)
    assert [label for label, _ in buttons] == ['Retry connection', 'Stock screen at next power-on']
    with (patch.object(subprocess, 'run', rejected), patch.object(guard, 'get', rejected)):
        assert set(buttons[0][1]) == {'cb'} and 'cb' not in buttons[1][1]
        buttons[0][1]['cb']()
        buttons[1][1]['on_hold']()
    assert effects == ['retry wake']
    assert dry.read_text().strip() == guard.BOOT_ID.read_text().strip()
    assert 'When safe' in safe.moon.notice[0]
    dry.unlink()
    source = ast.parse((app / 'main.py').read_text())
    cls = next(n for n in source.body if isinstance(n, ast.ClassDef) and n.name == 'App')
    offline = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'scr_offline')
    calls = {node.func.attr for node in ast.walk(offline)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    assert calls <= {'topbar', 'use_wait_status', 'offline_long', 'booting', 'get', 'append', 'update', 'join',
                     'new', 'setx', 'retry_connection'}
    topbar = next(n for n in ast.walk(offline) if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute) and n.func.attr == 'topbar')
    assert any(k.arg == 'offline' and isinstance(k.value, ast.Constant) and k.value.value is True
               for k in topbar.keywords)
    print('Offline: retry wakes the worker; hold only schedules stock for a different boot; no printer command')


def write_bin(bin_dir, name, script):
    path = bin_dir / name
    path.write_text(script)
    path.chmod(0o755)


def wait_for(predicate, sec=12):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        try:
            if predicate():
                return
        except OSError as error:
            if error.errno != errno.ENODATA:
                raise
        time.sleep(.02)
    raise AssertionError('fixture timed out')


def run_supervisor(app, root, bin_dir, stock, mode, print_state='standby', wifi=True, panel='backlight',
                   drying=False, mmu_action='Idle', deploy_trial=False):
    events = root / 'events'
    events.write_text('')
    out = root / 'kobra-ui.out'
    out.write_text('')
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(app), TEST_APP=mode,
               TEST_STOCK=str(stock.pid if stock else 0), TEST_PRINT=print_state,
               TEST_EVENTS=str(events), TEST_WIFI='on' if wifi else 'off', KOBRA_UI_RUNTIME=str(root),
               TEST_PANEL=panel, TEST_DRYING='1' if drying else '0', TEST_MMU_ACTION=mmu_action,
               PATH=str(bin_dir) + ':' + os.environ['PATH'])
    if deploy_trial:
        env['PATH'] = '/tmp/panel.lock/trial-fixture:' + env['PATH']
    process = subprocess.Popen(['/bin/sh', 'kobra-ui.sh'], cwd=app, env=env, start_new_session=True)
    return process, events, out


def stop_supervisor(process):
    # Every group was started by this harness. No fixture uses production PIDs.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    process.wait(timeout=5)


def assert_supervisor(app, recovery_archive, root):
    bin_dir = root / 'bin'
    bin_dir.mkdir()
    runner = Path(__file__).resolve()
    write_bin(bin_dir, 'python', '#!/bin/sh\nexec "%s" "%s" --shim "$@"\n' % (sys.executable, runner))
    write_bin(bin_dir, 'ps', """#!/bin/sh
if [ "$TEST_STOCK" != 0 ] && [ -d "/proc/$TEST_STOCK" ]; then
  printf '%s root 100 T K3SysUi\n' "$TEST_STOCK"
fi
if [ "$TEST_WIFI" = on ]; then
  printf '42 root 100 S /sbin/wpa_supplicant -i wlan0\n43 root 100 S udhcpc -i wlan0\n'
fi
""")
    write_bin(bin_dir, 'wpa_cli', '#!/bin/sh\n[ "$TEST_WIFI" = on ] && echo wpa_state=COMPLETED\n')
    write_bin(bin_dir, 'ifconfig', '#!/bin/sh\n[ "$TEST_WIFI" = on ] && echo "inet addr:192.0.2.2"\n')
    write_bin(bin_dir, 'sleep', '#!/bin/sh\nexec /bin/sleep .06\n')
    write_bin(bin_dir, 'nice', '#!/bin/sh\nshift 2\n[ "$1" = ./boot-player ] && exit 0\nexec "$@"\n')
    write_bin(bin_dir, 'reboot', '#!/bin/sh\necho "unmocked reboot" >&2\nexit 70\n')
    stock = subprocess.Popen([sys.executable, '-c', 'import ctypes,time; ctypes.CDLL(None).prctl(15, b"K3SysUi", 0, 0, 0); time.sleep(60)'])
    sup = None
    try:
        light = root / 'backlight'
        light.mkdir()
        for name, value in {'brightness': '70', 'max_brightness': '255',
                            'actual_brightness': '255', 'bl_power': '4'}.items():
            (light / name).write_text(value)
        wait_for(lambda: Path('/proc/%d/comm' % stock.pid).read_text().strip() == 'K3SysUi')
        sup, events, out = run_supervisor(app, root, bin_dir, stock, 'healthy', panel='missing')
        assert sup.wait(timeout=7) == 0
        assert 'leaving the live stock screen in charge' in out.read_text()
        assert stock.poll() is None
        assert (Path('/proc') / str(stock.pid) / 'stat').read_text().rsplit(') ', 1)[1][0] != 'T'
        assert not events.read_text()
        print('cold backlight missing: kept the live stock screen running')

        sup, events, out = run_supervisor(app, root, bin_dir, stock, 'fbdev')
        wait_for(lambda: 'home fbdev' in events.read_text())
        assert 'before init: brightness=70 actual_brightness=255 bl_power=4' in out.read_text()
        assert (light / 'brightness').read_text() == '255\n' and (light / 'bl_power').read_text() == '0\n'
        time.sleep(.3)
        assert stock.poll() is None and 'retired' not in out.read_text()
        assert not (root / 'kobra-ui.wifi-boot').exists()
        stop_supervisor(sup)
        print('unhealthy app: fbdev produced no marker, stock stayed stopped')

        sup, events, out = run_supervisor(app, root, bin_dir, stock, 'healthy', deploy_trial=True)
        wait_for(lambda: 'home KMS' in events.read_text())
        time.sleep(.2)
        assert stock.poll() is None and 'retired paused' not in out.read_text()
        assert not (root / 'kobra-ui.wifi-boot').exists()
        stop_supervisor(sup)
        print('Warm deploy trial: stock stayed available for the deploy tool to roll back')

        retained = root / 'kobra-ui.keep-stock-boot'
        for state, drying, mmu_action in (('printing', False, 'Idle'), ('standby', True, 'Idle'),
                                         ('standby', False, 'Loading')):
            sup, events, out = run_supervisor(app, root, bin_dir, stock, 'healthy', print_state=state,
                                              drying=drying, mmu_action=mmu_action)
            wait_for(retained.is_file)
            assert stock.poll() is None and 'retirement deferred for this boot' in out.read_text()
            stop_supervisor(sup)
            sup, events, out = run_supervisor(app, root, bin_dir, stock, 'healthy')
            wait_for(lambda: 'home KMS' in events.read_text())
            time.sleep(.2)
            assert stock.poll() is None and 'retired paused' not in out.read_text()
            stop_supervisor(sup)
            retained.unlink()  # A new boot gets a fresh /tmp. The next scenario models that boundary.
        print('Printing, ACE drying and MMU loading each retained stock for the boot, even after an idle app restart')

        sup, events, out = run_supervisor(app, root, bin_dir, stock, 'healthy')
        wait_for(lambda: 'retired paused K3SysUi' in out.read_text())
        assert stock.wait(timeout=3) == -signal.SIGKILL
        assert 'home KMS' in events.read_text()
        assert (root / 'kobra-ui.wifi-boot').is_file()
        assert 'before init: brightness=255 actual_brightness=255 bl_power=0' in out.read_text()
        stop_supervisor(sup)
        print('healthy takeover: idempotent backlight check, KMS ready, paused stock retired')

        sup, events, out = run_supervisor(app, root, bin_dir, None, 'healthy', wifi=False)
        wait_for(lambda: 'home KMS' in events.read_text())
        assert 'same-boot Wi-Fi handoff' in out.read_text()
        stop_supervisor(sup)
        print('warm restart: no stock PID and no Wi-Fi; the same-boot marker allowed KMS Home')

        sup, events, out = run_supervisor(app, root, bin_dir, None, 'healthy', print_state='printing',
                                          panel='missing')
        wait_for(lambda: 'home KMS' in events.read_text())
        assert 'existing panel settings' in out.read_text()
        assert 'reboot' not in events.read_text() and not (app / '.skip-once').exists()
        stop_supervisor(sup)
        print('warm backlight missing during a print: relaunched the UI without rebooting')

        recovery = root / '90-kobra-ui'
        recovery.mkdir()
        (recovery / 'original-fixture').touch()
        promote = Path(__file__).resolve().with_name('promote-recovery.sh')
        replacement = subprocess.run(['/bin/sh', str(promote), str(recovery), str(recovery_archive)],
                                     env={**os.environ, 'KOBRA_PYTHON': sys.executable},
                                     text=True, capture_output=True, check=True, timeout=45)
        prior = Path(replacement.stdout.strip().removeprefix('Previous app preserved in '))
        assert (prior / 'original-fixture').is_file()
        sup, events, out = run_supervisor(recovery, root, bin_dir, None, 'legacy', wifi=False)
        wait_for(lambda: 'home KMS' in events.read_text())
        assert 'same-boot Wi-Fi handoff' in out.read_text()
        assert (recovery / '.keep-stock-ui').is_file() and (recovery / '.no-auto-reboot').is_file()
        stop_supervisor(sup)
        print('same-boot rollback: verified and promoted release recovery, preserved prior app, reached Home stockless')

        sup, events, out = run_supervisor(app, root, bin_dir, None, 'crash', print_state='printing')
        wait_for(lambda: (root / 'kobra-ui.recovery').is_file() and events.read_text().count('crash') >= 4)
        assert 'Reboot blocked: print state is printing' in out.read_text()
        assert 'retry in 8s' in out.read_text()
        assert 'reboot' not in events.read_text() and (app / '.skip-once').is_file()
        stop_supervisor(sup)
        print('printing: crash loop scheduled stock for a later boot and kept retrying')
        (app / '.skip-once').unlink()
        (root / 'kobra-ui.recovery').unlink()

        from reboot_guard import arm_hold
        arm_hold(app / '.no-auto-reboot')
        sup, events, out = run_supervisor(app, root, bin_dir, None, 'crash')
        wait_for(lambda: (root / 'kobra-ui.recovery').is_file() and events.read_text().count('crash') >= 4)
        assert 'automatic reboot disabled during panel hold' in out.read_text()
        assert 'reboot' not in events.read_text() and (app / '.skip-once').is_file()
        stop_supervisor(sup)
        print('hold flag: idle crash loop logged and scheduled recovery without rebooting')
        (app / '.skip-once').unlink()
        (app / '.no-auto-reboot').unlink()

        sup, events, out = run_supervisor(app, root, bin_dir, None, 'crash', print_state='complete')
        assert sup.wait(timeout=12) == 0
        assert events.read_text().splitlines() == ['crash', 'crash', 'crash', 'reboot']
        assert (app / '.skip-once').is_file()
        print('complete: third crash requested one guarded stock-screen reboot')
    except BaseException:
        print(out.read_text() if sup is not None else '')
        raise
    finally:
        if sup is not None:
            stop_supervisor(sup)
        if stock.poll() is None:
            stock.kill()
            stock.wait()


if __name__ == '__main__':
    if sys.argv[1] == '--shim':
        sys.exit(fake_python(sys.argv[2:]))
    app = Path(sys.argv[1]).resolve()
    recovery = Path(sys.argv[2]).resolve()
    guard_tests(app)
    with tempfile.TemporaryDirectory(dir=app.parent) as root:
        assert_supervisor(app, recovery, Path(root))
