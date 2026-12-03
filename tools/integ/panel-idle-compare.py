"""One held comparison using the same application bytes and an explicit layer switch."""

from collections import deque
import json
from math import ceil
from statistics import median
import sys
import time
from types import SimpleNamespace

import panel_design as capture
import panel_l8 as panel
import panel_performance as perf


SETTLE_SECONDS = 30
PLATEAU_SECONDS = 30
PLATEAU_FREE_SWING_KIB = 2048
SAMPLE_SECONDS = 60
GROW_LIMIT_SECONDS = 180
FADE_TRIALS = 10
CHECK_LATENCIES = True
MEASURE_PRODUCTION = True
PRODUCTION_WARM_SECONDS = 24
TAB_IDLE_SECONDS = 60
CUT_WARM_SECONDS = 20
LIVE_TABS = (panel.ROOT / 'live-tabs').is_file()
DIRTY_TABS = (panel.ROOT / 'dirty-tabs').is_file()
CADENCE_TABS = (panel.ROOT / 'cadence-tabs').is_file()
MORNING_ART = (panel.ROOT / 'morning-art').is_file()
R5_LATENCY = (panel.ROOT / 'r5-latency').is_file()
STATIC_TEMPERATURES = {'extruder': {'temperature': 24}, 'heater_bed': {'temperature': 21}}
SWITCHES = {
    'adaptive': ('KOBRA_ADAPTIVE_RAM', '0'),
    'printmode': ('KOBRA_PRINTMODE', '0'),
    'cut': ('KOBRA_TRANSITION', 'cut'),
    'snapshots': ('KOBRA_INSTANT_NAV', '0'),
}


def health_wait(stock, pid, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        panel.health(stock, pid)
        time.sleep(min(.5, max(0, end - time.monotonic())))


def settled_rich():
    row = perf.lean_state()
    return row if not row['lean'] and row['speculative'] else None


def growth_marker(state):
    return state['capture_count'], state['entries'], state['preview_bytes'], state['files_ready']



def changed_destination(reader, tab, serial, *, expected=None):
    x, y = panel.POINTS[tab]
    indicator = panel.offset(x - 36, y)
    zone = panel.spans(x - 35, y - 30, 70, 60, 4)
    _, _, old_content, old_feedback, _ = reader.sample(zone)
    down = time.monotonic()
    changed = content_change = None
    last_sample, max_gap = down, 0
    panel.rp.touch(reader.event, x, y, True, serial)
    try:
        hold = .045 if LIVE_TABS else .055
        while time.monotonic() < down + hold:
            now, _, content, feedback, _ = reader.sample(zone)
            max_gap, last_sample = max(max_gap, now - last_sample), now
            if changed is None and (content != old_content or feedback != old_feedback):
                changed = now
            time.sleep(.002)
    finally:
        released = time.monotonic()
        panel.rp.touch(reader.event, x, y, False, 0)
    first = previous = None
    while time.monotonic() < released + 2:
        now, fb, content, feedback, pixels = reader.sample(zone)
        max_gap, last_sample = max(max_gap, now - last_sample), now
        if changed is None and (content != old_content or feedback != old_feedback):
            changed = now
        if content_change is None and content != old_content:
            content_change = now
        selected = max(pixels[indicator:indicator + 3]) > 38
        if not selected or (expected is not None and content != expected):
            first = previous = None
        elif content != previous:
            previous, first = content, now
        elif first is not None and now - first >= .18:
            return dict(destination_ms=(first - released) * 1000, fb=fb,
                        down_to_first_ms=(changed - down) * 1000 if changed else None,
                        down_to_settled_ms=(first - down) * 1000,
                        max_sample_gap_ms=max_gap * 1000,
                        down_ns=round(down * 1e9), up_ns=round(released * 1e9), settled_ns=round(first * 1e9),
                        release_to_first_content_ms=(content_change - released) * 1000 if content_change else None)
        time.sleep(.002)
    return None


def growth_taps(reader, stock, pid):
    start = panel.wait_ready(settled_rich, timeout=25)
    last = growth_marker(start)
    recent = time.monotonic()
    for index, tab in enumerate(('filament', 'files', 'controls', 'settings', 'files', 'filament')):
        before = perf.lean_state()
        marker = growth_marker(before)
        if marker != last or before['tint_running']:
            recent = time.monotonic()
        active = before['growth_pending']
        if active is None:
            active = before['entries'] < 5 or time.monotonic() - recent < 4
        result = changed_destination(reader, tab, 1500 + index)
        panel.metric('growth_rail', arm='B', tab=tab, index=index, result=result,
                     growth_observed=active, state=before, **panel.health(stock, pid))
        reader.tap(panel.POINTS['home'], timeout=2)
        reader.settle(selected='home')
        health_wait(stock, pid, 2.1)
        last = marker


def plateau(stock, pid, begin):
    values = deque()
    stable = None
    done_since = None
    while time.monotonic() < begin + GROW_LIMIT_SECONDS:
        now = time.monotonic()
        state = perf.lean_state()
        health = panel.health(stock, pid)
        signature = growth_marker(state), perf.memory().get('CmaReleased')
        panel.metric('growth_wait', arm='B', elapsed=now - begin, state=state, **health)
        moving = state['tint_running'] or state['hero_motion'] or state['lean'] or signature != stable
        if moving:
            values.clear()
            stable = signature
        if moving or state['growth_pending'] is not False:
            done_since = None
        elif done_since is None:
            done_since = now
        elif now - done_since >= 2:
            panel.metric('growth_done', arm='B', elapsed=now - begin, source='growth scheduler', state=state)
            return True
        values.append((now, health['rss_kib'], health['mem_available_kib']))
        if values[-1][0] - values[0][0] >= PLATEAU_SECONDS:
            rss = [row[1] for row in values]
            available = [row[2] for row in values]
            if max(rss) - min(rss) <= 512 and max(available) - min(available) <= PLATEAU_FREE_SWING_KIB:
                panel.metric('growth_done', arm='B', elapsed=now - begin, plateau=now - values[0][0],
                             rss_spread_kib=max(rss) - min(rss), available_spread_kib=max(available) - min(available),
                             state=state)
                return True
            values.popleft()
        time.sleep(.75)
    panel.metric('growth_timeout', arm='B', elapsed=time.monotonic() - begin)
    return False


def rail(env, stock, arm):
    result = []
    with perf.timed_app(capture.app_command(), env, stock, arm + '-rail') as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            if arm == 'A':
                health_wait(stock, proc.pid, SETTLE_SECONDS)
            else:
                begin = time.monotonic()
                growth_taps(reader, stock, proc.pid)
                if not plateau(stock, proc.pid, begin):
                    result.append('B growth plateau')
                # A tap on the selected Home clears the product's idle dim deadline.
                reader.tap(panel.POINTS['home'], timeout=.35)
                reader.settle(selected='home')
                health_wait(stock, proc.pid, 2.1)
            perf.sample_idle(stock, proc.pid, arm + '-steady-home', SAMPLE_SECONDS)
            _, missing = perf.rail_times(reader, stock, proc.pid, count=6, arm=arm)
            if missing:
                panel.metric('measurement_failure', phase='AB rail sample count', arm=arm, missing=missing)
                result.append(arm + ' rail count')
        finally:
            reader.close()
    return result


def fades(env, stock, arm):
    import joint_session as fx

    trace_path = capture.RUN / (arm + '-fade-trace.jsonl')
    fx.log = lambda kind, **fields: panel.metric(kind, arm=arm, **fields)
    fx_env = dict(env, KOBRA_INSTANT_NAV='1', KOBRA_TRANSITION='fade', KOBRA_INSTANT_NAV_EFFECT='fade',
                  FX60_PIN_RAIL_SUBSCRIPTION='0',
                  FX60_FIXTURE_GCODES=env['KOBRA_INTEG_FIXTURE_GCODES'])
    fx_env.pop('KOBRA_FADE', None)
    command = ['nice', '-n', '0', sys.executable, '-B', str(panel.TOOLS / 'joint-app.py'),
               str(trace_path), 'fade', 'primed']
    with perf.timed_app(command, fx_env, stock, arm + '-fade') as (proc, _):
        panel.wait_ready(trace_path.is_file)
        guard = SimpleNamespace(check=lambda: panel.health(stock, proc.pid))
        trace = fx.Trace(trace_path, proc, guard)
        try:
            trace.event('ready', timeout=20)
            with panel.open_touch() as touch:
                return fx.sample_fades(trace, fx.Touch(touch), count=FADE_TRIALS,
                                       allow_cache_miss=True, max_attempts=30, timeout=120)
        finally:
            trace.stream.close()


def default_transitions(env, stock, arm):
    with perf.timed_app(capture.app_command(), env, stock, arm + '-production') as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            health_wait(stock, proc.pid, 22)
            for index, tab in enumerate(('files', 'home', 'filament', 'home', 'settings', 'home')):
                result = changed_destination(reader, tab, 1600 + index)
                panel.metric('production_rail', arm=arm, tab=tab, index=index, result=result,
                             **panel.health(stock, proc.pid))
                health_wait(stock, proc.pid, 2.1)
        finally:
            reader.close()


def stale_endpoint(reader, expected, stock, pid):
    zone = panel.spans(380, 20, 48, 25, 1)

    def fixture(degrees):
        panel.config(capture.CONFIG, {'plain': True, 'status': {'extruder': {'temperature': degrees}}})

    def go(tab):
        if reader.tap(panel.POINTS[tab], expected[tab], timeout=2) is None:
            raise panel.MeasurementError(f'Cannot calibrate {tab} for the stale endpoint probe')
        reader.settle(selected=tab)

    def stable_temperature(tab):
        go(tab)
        health_wait(stock, pid, 2.4)
        return reader.sample(zone)[3]

    fixture(86)
    new = stable_temperature('controls')
    go('home')
    fixture(23)
    old = stable_temperature('controls')
    go('home')
    health_wait(stock, pid, 2.4)
    home_old = reader.sample(zone)[3]
    if new == old:
        raise panel.MeasurementError('Temperature calibration had identical Controls pixels')
    fixture(86)
    panel.wait_ready(lambda: reader.sample(zone)[3] != home_old, timeout=5)
    result = changed_destination(reader, 'controls', 2200, expected=expected['controls'])
    return dict(source='home', tab='controls', index='freshness', result=result,
                old_crc=old, expected_crc=new, settled_crc=reader.sample(zone)[3])


def production(env, stock, *, audit=False, native_control=False, diagnostic=False):
    arm = 'trace' if diagnostic else 'python-control' if native_control else 'default'
    trace_name = 'production-transitions.jsonl' if arm == 'default' else arm + '-transitions.jsonl'
    fixture = {'plain': True}
    if LIVE_TABS:
        fixture['rail_live_start'] = time.monotonic()
    panel.config(capture.CONFIG, fixture)
    env = dict(env, KOBRA_TIMED_PANEL='1', KOBRA_RAIL_TRACE_NAME=trace_name)
    if MORNING_ART:
        if not R5_LATENCY or diagnostic:
            env['KOBRA_RAIL_SCHED_TRACE'] = '1'
        else:
            env.pop('KOBRA_RAIL_SCHED_TRACE', None)
        env['KOBRA_NATIVE_RAIL'] = '0' if native_control else '1'
    for key in (*[name for name, _ in SWITCHES.values()], 'KOBRA_INSTANT_NAV_EFFECT',
                'KOBRA_FADE', 'KOBRA_TRANSITION_ENGINE'):
        env.pop(key, None)
    if audit:
        env['KOBRA_RAIL_AUDIT'] = '1'
    if DIRTY_TABS:
        env.pop('KOBRA_DIRTY_PREP_MS', None)
    if CADENCE_TABS:
        env['KOBRA_CADENCE_RAIL_AUDIT'] = '1'
    if LIVE_TABS:
        env['KOBRA_LIVE_RAIL_AUDIT'] = '1'
    tabs = ('filament', 'files', 'controls', 'settings')
    # Use stable title and far-right body pixels, away from the hero and live clock.
    panel.CONTENT = panel.spans(116, 16, 186, 27, 2) + panel.spans(766, 130, 10, 320, 8)
    missing, measured = [], []
    freshness = None
    with perf.timed_app(capture.app_command(), env, stock, 'production' if arm == 'default' else arm) as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            health_wait(stock, proc.pid, PRODUCTION_WARM_SECONDS)
            expected = {'home': reader.settle(selected='home')}
            for tab in tabs:
                reader.tap(panel.POINTS[tab], timeout=2)
                expected[tab] = reader.settle(selected=tab)
                reader.tap(panel.POINTS['home'], expected['home'], timeout=2)
                reader.settle(selected='home')
                health_wait(stock, proc.pid, 2.1)
            for index in range(2 if diagnostic else 6):
                home_sample = tabs[index % len(tabs)]
                for tab_no, tab in enumerate(tabs):
                    for dest in (tab, 'home'):
                        if dest == 'home' and tab != home_sample:
                            if reader.tap(panel.POINTS['home'], expected['home'], timeout=2) is None:
                                raise panel.MeasurementError('Home did not return during production measurement')
                        else:
                            serial = 1900 + index * 10 + tab_no * 2 + (dest == 'home')
                            result = changed_destination(reader, dest, serial, expected=expected[dest])
                            sample = dict(arm=arm, tab=dest, source='home' if dest != 'home' else tab,
                                          index=index, result=result, **panel.health(stock, proc.pid))
                            panel.metric('production_rail', **sample)
                            measured.append(sample)
                            if result is None or result['down_to_first_ms'] is None:
                                missing.append((dest, index))
                        health_wait(stock, proc.pid, 2.1)
            if audit and arm == "default":
                if DIRTY_TABS:
                    panel.config(capture.CONFIG, {'plain': True, 'status': STATIC_TEMPERATURES})
                    panel.metric('idle_fixture', run='production-home', temperatures=STATIC_TEMPERATURES)
                health_wait(stock, proc.pid, 5)
                perf.sample_idle(stock, proc.pid, 'production-home', TAB_IDLE_SECONDS)
                if DIRTY_TABS and not CADENCE_TABS:
                    optional_live_idle(stock, proc.pid, fixture)
            if LIVE_TABS and arm == "default":
                try:
                    freshness = stale_endpoint(reader, expected, stock, proc.pid)
                except (panel.MeasurementError, TimeoutError) as error:
                    panel.metric('production_freshness', passed=False, error=str(error))
        finally:
            reader.close()
    if audit:
        audit_paths(measured, freshness=freshness, trace_name=trace_name)
    if missing:
        raise panel.MeasurementError(f'Missing production scanout sample: {missing}')


def optional_live_idle(stock, pid, fixture):
    # Leave time for the freshness probe, the full fade budget and restoration.
    lease_time = int(panel.LOCK.read_text().split()[-1])
    if 510 - (time.time() - lease_time) < TAB_IDLE_SECONDS + 185:
        panel.metric('idle_comparison_skipped', reason='time reserved for required arms and restore')
        return
    panel.config(capture.CONFIG, fixture)
    panel.metric('idle_fixture', run='production-home-live', temperature_hz=1.5)
    health_wait(stock, pid, 5)
    perf.sample_idle(stock, pid, 'production-home-live', TAB_IDLE_SECONDS)


def audit_paths(measured, *, freshness=None, trace_name='production-transitions.jsonl'):
    path = capture.RUN / trace_name
    if not path.is_file():
        raise panel.MeasurementError('Production audit did not return its transition trace')
    traces = [json.loads(line) for line in path.read_text().splitlines()]
    oracle_pass = None
    for sample in measured + ([freshness] if freshness is not None else []):
        result = sample['result']
        if result is None:
            continue
        matches = [row for row in traces if row['source'] == sample['source'] and row['tab'] == sample['tab']
                   and result['down_ns'] <= row['begin_ns'] <= result['settled_ns'] + 2_000_000]
        if len(matches) != 1:
            panel.metric('production_path', tab=sample['tab'], index=sample['index'], arm=sample.get('arm', 'default'),
                         path='unknown', reason='no unique committed transition trace')
            continue
        row, = matches
        animated = any(not frame['final'] for frame in row['frames'])
        endpoint = next((frame['ns'] for frame in row['frames'] if frame['final']), None)
        if sample is freshness:
            endpoint_crc = row.get('endpoint_temperature_crc')
            oracle_pass = (sample['settled_crc'] == sample['expected_crc']
                           and (not CHECK_LATENCIES or endpoint_crc == sample['expected_crc']))
            panel.metric('production_freshness', passed=oracle_pass, endpoint_crc=endpoint_crc,
                         probe=sample, committed=row)
            continue
        settled = result['down_to_settled_ms']
        if endpoint is not None:
            settled = max(settled, (endpoint - result['down_ns']) / 1e6)
        panel.metric('production_path', tab=sample['tab'], index=sample['index'], arm=sample.get('arm', 'default'),
                     path=row['effect'] if animated else 'cut',
                     reason=row['reason'] if LIVE_TABS or not animated else None,
                     prep_ms=row.get('prep_ms'), prep=row.get('prep'), temperature=row.get('temperature'),
                     down_to_settled_ms=settled, down_to_first_ms=result['down_to_first_ms'],
                     release_to_settled_ms=settled - (result['up_ns']-result['down_ns']) / 1e6,
                     show_cpu_ms=row.get('show_cpu_ns', 0) / 1e6,
                     show_wall_ms=row.get('show_wall_ns', 0) / 1e6,
                     frames=row['frames'], planned=row.get('slots'), cadence=row.get('cadence'))
    if freshness is not None and not oracle_pass:
        raise panel.MeasurementError('The first completed Controls page did not match the fresh temperature pixels')


def tab_suite(env, stock):
    options = dict(env, KOBRA_TIMED_PANEL='1')
    if R5_LATENCY:
        options.pop('KOBRA_RAIL_SCHED_TRACE', None)
    failures = []
    try:
        production(options, stock, audit=True)
    except panel.MeasurementError as error:
        failures.append(f'production: {error}')
    cut = dict(options, KOBRA_TRANSITION='cut')
    try:
        if not LIVE_TABS:
            cut_arm(cut, stock, failures)
    except panel.MeasurementError as error:
        failures.append(f'cut: {error}')
    try:
        if FADE_TRIALS:
            if LIVE_TABS:
                # Standby keeps the fixture's snapshot keepers valid for the watchdog test.
                fade_status = STATIC_TEMPERATURES if DIRTY_TABS else {}
                panel.config(capture.CONFIG, {'plain': True, 'status': fade_status})
                panel.metric('fade_fixture', telemetry='steady standby')
            fades(options, stock, 'fade')
    except (panel.MeasurementError, TimeoutError) as error:
        failures.append(f'fade: {error}')
    if MORNING_ART:
        try:
            capture_plan(env, stock)
        except (panel.MeasurementError, TimeoutError) as error:
            failures.append(f'art: {error}')
        if R5_LATENCY:
            try:
                production(options, stock, audit=True, diagnostic=True)
            except (panel.MeasurementError, TimeoutError) as error:
                panel.metric('scheduler_diagnostic_incomplete', error=str(error))
        elif (panel.ROOT / 'native-control').is_file():
            lease_time = int(panel.LOCK.read_text().split()[-1])
            if time.time() - lease_time < 250:
                try:
                    production(options, stock, audit=True, native_control=True)
                except (panel.MeasurementError, TimeoutError) as error:
                    panel.metric('native_control_incomplete', reason=str(error))
            else:
                panel.metric('native_control_skipped', reason='restore time reserved')
    rows = [row for line in (panel.ROOT / 'metrics.jsonl').read_text().splitlines()
            if (row := json.loads(line)).get('arm') not in ('python-control', 'trace')]
    for tab in panel.POINTS:
        samples = [row['down_to_settled_ms'] for row in rows if row['kind'] == 'production_path'
                   and row['tab'] == tab and isinstance(row['index'], int) and 'down_to_settled_ms' in row]
        if len(samples) != 6 or (CHECK_LATENCIES and median(samples) > 150):
            failures.append(f'{tab} production settled median or sample count')
    route_rows = [row for row in rows if row['kind'] == 'production_path' and isinstance(row['index'], int)]
    paths = [row['path'] for row in route_rows]
    if len(paths) != 30 or 'unknown' in paths:
        failures.append('complete production path attribution')
    if CHECK_LATENCIES and sum(path in ('slide', 'fade') for path in paths) < 27:
        failures.append('production animation rate below 90 percent')
    if CADENCE_TABS and CHECK_LATENCIES:
        intervals = [frame.get('gap_vblanks') for row in route_rows if row['path'] == 'slide'
                     for frame in row['frames'][1:]]
        if not intervals or None in intervals or intervals.count(1) / len(intervals) < .95:
            failures.append('single-vblank slide gap rate or sequence attribution')
        if any(frame.get('queue_to_confirm_ms') is None for row in route_rows if row['path'] == 'slide'
               for frame in row['frames']):
            failures.append('queue-to-confirm attribution')
    if LIVE_TABS:
        first = sorted(row['down_to_first_ms'] for row in route_rows if row.get('down_to_first_ms') is not None)
        temperatures = {row.get('temperature') for row in route_rows} - {None}
        if len(temperatures) < 3:
            failures.append('live temperature variations')
        if len(first) != 30 or (CHECK_LATENCIES and first[ceil(.95 * len(first)) - 1] > 40):
            failures.append('first pixel p95 or sample count')
        if not any(row['kind'] == 'production_freshness' and row['passed'] for row in rows):
            failures.append('fresh endpoint pixels')
        if DIRTY_TABS and any(not row.get('prep') for row in route_rows):
            failures.append('complete prep phase attribution')
    else:
        cut_samples = [row['result']['destination_ms'] for row in rows if row['kind'] == 'rail'
                       and row['arm'] == 'cut' and row['result'] is not None]
        if len(cut_samples) != 24 or (CHECK_LATENCIES and median(cut_samples) > 42.7):
            failures.append('cut median or sample count')
    idle = [row['cpu_pct'] for row in rows if row['kind'] == 'idle' and row['run'] == 'production-home']
    if len(idle) != 1 or (CHECK_LATENCIES and idle[0] > 1.5):
        failures.append('idle CPU')
    fades_done = [row for row in rows if row['kind'] == 'trial' and row['arm'] == 'fade']
    if FADE_TRIALS and (len(fades_done) != FADE_TRIALS or any(row['verdict'] != 'completed' for row in fades_done)):
        failures.append('fade trial count or watchdog cut')
    if any(row['kind'] == 'fade-pre-submit-cut' and row.get('arm') == 'fade' for row in rows):
        failures.append('fade pre-submit watchdog cut')
    if MORNING_ART:
        contaminated = [str(path.relative_to(capture.RUN)) for path in capture.RUN.rglob('app.*')
                        if path.name in ('app.log', 'app.out')
                        and b'Traceback (most recent call last)' in path.read_bytes()]
        if contaminated:
            failures.append(f'app tracebacks in {contaminated}')
    if failures:
        raise panel.MeasurementError('Tab hold: ' + ', '.join(failures))


def capture_plan(env, stock):
    panel.config(capture.CONFIG, {'plain': True, 'status': STATIC_TEMPERATURES})
    art_env = dict(env, KOBRA_INSTANT_NAV_EFFECT='cut')
    art_env.pop('KOBRA_TIMED_PANEL', None)
    with perf.timed_app(capture.app_command(), art_env, stock, 'art') as (proc, _):
        capture.run_plan(stock, proc.pid)
    capture.assert_clean_capture()


def cut_arm(cut, stock, failures):
    with perf.timed_app(capture.app_command(), cut, stock, 'release-cut') as (proc, _):
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')
            health_wait(stock, proc.pid, CUT_WARM_SECONDS)
            _, missing = perf.rail_times(reader, stock, proc.pid, count=6, arm='cut', content=panel.CONTENT)
            if missing:
                failures.append(f'missing cut rail samples: {missing}')
        finally:
            reader.close()


def compare(env, stock):
    choice = (panel.ROOT / 'idle-compare-switch').read_text().strip()
    key, value = SWITCHES[choice]
    panel.config(capture.CONFIG, {'plain': True})
    common = dict(env, KOBRA_TIMED_PANEL='1')
    for switch, _ in SWITCHES.values():
        common.pop(switch, None)
    common.pop('KOBRA_INSTANT_NAV_EFFECT', None)
    failures = []
    variants = {arm: dict(common, KOBRA_CACHE=str(capture.RUN / ('cache-' + arm))) for arm in ('A', 'B')}
    variants['A'][key] = value
    for arm, variant in variants.items():
        panel.metric('adaptive_ab_arm', arm=arm, switch=choice if arm == 'A' else 'default',
                     cma=perf.memory(), **panel.health(stock))
        try:
            failures.extend(rail(dict(variant, KOBRA_TRANSITION='cut'), stock, arm))
        except panel.MeasurementError as error:
            failures.append(f'{arm} rail: {error}')
    if FADE_TRIALS:
        for arm, variant in variants.items():
            try:
                fades(variant, stock, arm)
            except (panel.MeasurementError, TimeoutError) as error:
                failures.append(f'{arm} fade: {error}')
    rows = [json.loads(line) for line in (panel.ROOT / 'metrics.jsonl').read_text().splitlines()]
    for arm in ('A', 'B'):
        trials = [row for row in rows if row['kind'] == 'trial' and row.get('arm') == arm]
        eligible = [row for row in trials if row['verdict'] == 'completed']
        if len(eligible) < FADE_TRIALS or len(eligible) != len(trials):
            failures.append(f'{arm} fade count or visible watchdog cut')
        if CHECK_LATENCIES:
            idle = [row['cpu_pct'] for row in rows if row['kind'] == 'idle' and row['run'] == arm + '-steady-home']
            taps = [row['result']['destination_ms'] for row in rows
                    if row['kind'] == 'rail' and row.get('arm') == arm and row['result'] is not None]
            if not idle or idle[0] > 1.5:
                failures.append(f'{arm} steady-state CPU')
            if len(taps) != 24 or median(taps) > 42.7:
                failures.append(f'{arm} median rail latency')
    if MEASURE_PRODUCTION:
        lease_started = int(panel.LOCK.read_text().split()[-1])
        if time.time() - lease_started <= 400:
            for arm, variant in variants.items():
                default_transitions(variant, stock, arm)
        else:
            panel.metric('production_rail_skipped', reason='restore time reserved')
    if failures:
        raise panel.MeasurementError('Combined result: ' + ', '.join(failures))


if __name__ == '__main__':
    capture.boot_frames = lambda _env: None
    production_only = (panel.ROOT / 'production-rail').is_file()
    release_tabs = (panel.ROOT / 'release-tabs').is_file()
    capture.candidate = tab_suite if release_tabs else production if production_only else compare
    if production_only or release_tabs:
        from stock_idle_preflight import IDLE_STATES, preflight

        print(preflight(states=IDLE_STATES, minimum_kib=70 * 1024), flush=True)
    capture.run_session(sys.argv[1], int(sys.argv[2]), budget=300 if production_only else 510)
