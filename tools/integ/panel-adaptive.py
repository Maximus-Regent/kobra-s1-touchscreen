"""Guard the authorized RICH growth, print shedding and isolated recovery hold."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time

import panel_design as capture
import panel_l8 as panel
import panel_performance as perf


SOAK_SECONDS = 300
R3_DWELL_SECONDS = 180
R3_BROWSE_SECONDS = 120
KIB = 1024
OOM = re.compile(r'out of memory|oom-kill|Killed process|oom_reaper', re.I)


def dmesg():
    return subprocess.check_output(['dmesg'], text=True, timeout=3)


def service_identities(stock):
    services = {'K3SysUi': [stock], 'Moonraker': [], 'gklib': []}
    for pid, argv, _, _ in panel.panel.processes():
        names = {Path(os.fsdecode(arg)).name for arg in argv[:3]}
        if names & {'moonraker', 'moonraker.py'}:
            services['Moonraker'].append(pid)
        if 'gklib' in names:
            services['gklib'].append(pid)
    if any(len(matches) != 1 for matches in services.values()):
        raise RuntimeError(f'Cannot identify exactly one protected process per service: {services}')
    return {name: (pids[0], panel.panel.process(pids[0])[19]) for name, pids in services.items()}


class Safety:
    def __init__(self, stock, initial, services):
        self.stock = stock
        self.before = set(initial.splitlines())
        self.services = services
        self.finished = threading.Event()
        self.low_since = None
        self.next_kernel = 0
        self.samples = []

    def sample_pressure(self, free, now):
        if free < 36 * KIB:
            raise RuntimeError(f'MemAvailable {free} KiB is below the instantaneous floor')
        if free >= 40 * KIB:
            self.low_since = None
        elif self.low_since is None:
            self.low_since = now
        elif now - self.low_since > 2:
            raise RuntimeError(f'MemAvailable {free} KiB stayed below 40 MiB for more than two seconds')

    def check_kernel(self, snapshot):
        new = (row for row in snapshot.splitlines() if row not in self.before)
        if any(OOM.search(row) or 'Oops' in row or 'Internal error' in row for row in new):
            raise RuntimeError('New kernel OOM or fault during the adaptive hold')

    def sample(self):
        panel.panel.stock_paused(self.stock)
        for name, (pid, stamp) in self.services.items():
            try:
                same = panel.panel.process(pid)[19] == stamp
            except (OSError, ProcessLookupError):
                same = False
            if not same:
                raise RuntimeError(f'Protected process {name} stopped or was replaced')
        now, available = time.monotonic(), panel.available()
        self.samples.append((now, available))
        self.sample_pressure(available, now)
        if now >= self.next_kernel:
            self.check_kernel(dmesg())
            self.next_kernel = now + .75

    def monitor(self):
        while not self.finished.is_set():
            try:
                self.sample()
            except Exception as failure:
                self.failure = failure
                os.kill(os.getpid(), signal.SIGUSR2)
                return
            self.finished.wait(.20)

    def interrupt(self, *_):
        raise self.failure

    @contextmanager
    def run(self):
        previous = signal.signal(signal.SIGUSR2, self.interrupt)
        thread = threading.Thread(target=self.monitor, name='adaptive-panel-safety', daemon=True)
        thread.start()
        try:
            yield self
        finally:
            self.finished.set()
            thread.join(4)
            signal.signal(signal.SIGUSR2, previous)
            with (panel.ROOT / 'adaptive-pressure.jsonl').open('w') as output:
                for stamp, free in self.samples:
                    print(json.dumps(dict(t=stamp, mem_available_kib=free)), file=output)


def oom_scores(pid, services):
    result = {}
    for name, proc in {'ui': pid, **{key: item[0] for key, item in services.items()}}.items():
        directory = Path('/proc') / str(proc)
        result[name] = dict(pid=proc, score=int((directory / 'oom_score').read_text()),
                            adj=int((directory / 'oom_score_adj').read_text()))
    return result


def candidate_pid(supervisor, *, allow_orphan=False):
    pid = panel.panel.pid_file(panel.APP_PID)
    if pid is None:
        return None
    proc = Path('/proc') / str(pid)
    try:
        fields = panel.panel.process(pid)
        argv = (proc / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
        valid_parent = allow_orphan or int(fields[1]) == supervisor
        owned = ((proc / 'cwd').readlink() == capture.SOURCE
                 and argv[1:] == [b'main.py']
                 and b'KOBRA_MOONRAKER=http://127.0.0.1:7199' in (proc / 'environ').read_bytes().split(b'\0')
                 and valid_parent)
        return (pid, fields[19]) if owned else None
    except (OSError, ProcessLookupError):
        return None


def visible(supervisor, previous=None):
    found = candidate_pid(supervisor)
    records = capture.RUN / 'supervised-visible.jsonl'
    if found is None or previous == found or not records.is_file():
        return None
    for line in reversed(records.read_text().splitlines()):
        if not line.endswith('}'):
            continue
        row = json.loads(line)
        if row['pid'] == found[0]:
            if row['view'] != ['browse', 'home'] or row['boot_phase'] is not None:
                raise RuntimeError(f'Supervisor warm launch did not take the Home path: {row}')
            return found, row


def health(pid):
    rss = Path(f'/proc/{pid}/status').read_text().splitlines()
    return dict(rss_kib=int(next(row.split()[1] for row in rss if row.startswith('VmRSS:'))),
                mem_available_kib=panel.available(), cma=perf.memory())


def browse(reader, pid, seconds=None):
    seconds = SOAK_SECONDS if seconds is None else seconds
    started = time.monotonic()
    cycle = 0
    while time.monotonic() < started + seconds:
        reader.tap(panel.POINTS['files'], timeout=2)
        reader.settle(selected='files')
        if cycle:
            forward = (cycle - 1) // 23 % 2 == 0
            reader.tap((752 if forward else 680, 96), timeout=2)
        for index in range(6):
            # Each open shows a distinct preview, then returns through the retained Files view.
            if reader.tap((224 + 226 * (index % 3), 190 + 170 * (index // 3)), timeout=2) is not None:
                time.sleep(.20)
                reader.tap(panel.POINTS['files'], timeout=2)
        reader.tap(panel.POINTS['home'], timeout=2)
        reader.settle(selected='home')
        time.sleep(2.1)
        state = perf.lean_state()
        panel.metric('rich_soak', cycle=cycle, elapsed=time.monotonic() - started,
                     state=state, **health(pid))
        cycle += 1
        if cycle % 3 == 0:
            reader.tap(panel.POINTS['filament'], timeout=2)
            reader.settle(selected='filament')
            time.sleep(2.1)
            reader.tap(panel.POINTS['home'], timeout=2)
            reader.settle(selected='home')


def shed_lean(pid, settings):
    before = health(pid)
    rich = perf.lean_state()
    print_status = dict(print_stats=dict(state='printing', filename=settings['files'][0], print_duration=240,
                                        info={'current_layer': 14, 'total_layer': 119}),
                        heater_bed={'temperature': 60, 'target': 60}, extruder={'temperature': 218, 'target': 218},
                        virtual_sdcard={'progress': .33})
    now = time.monotonic()
    panel.config(capture.CONFIG, dict(settings, status=print_status, lean_telemetry_start=now))
    first = None
    best = 0
    while time.monotonic() < now + 5:
        state = perf.lean_state()
        measured = health(pid)
        best = max(best, measured['mem_available_kib'])
        elapsed = (time.monotonic() - now) * 1000
        panel.metric('grown_lean_sample', ms=elapsed, state=state, **measured)
        if state['lean'] and state['view'] == ['print', 'print'] and not state['shed_pending']:
            first = (elapsed, state, measured)
            break
    if first is None:
        raise panel.MeasurementError('LEAN never finished shedding')
    elapsed, lean, after = first
    panel.metric('grown_to_lean', elapsed_ms=elapsed, rich=rich, lean=lean, before=before, after=after)
    return (before['mem_available_kib'] <= 52 * KIB and elapsed <= 2200
            and after['rss_kib'] <= 42 * KIB and best > before['mem_available_kib']
            and not lean['files_prefetch'] and not lean['tint_running'] and lean['entries'] <= 1)


def rich_lean_probe(reader, original, safety, settings):
    pid, start_ticks = original
    begin = time.monotonic()
    until = begin + R3_DWELL_SECONDS
    while time.monotonic() < until:
        panel.metric('rich_dwell', elapsed=time.monotonic() - begin, **health(pid))
        time.sleep(min(1, max(0, until - time.monotonic())))
    panel.metric('rich_dwell_done', seconds=time.monotonic() - begin, state=perf.lean_state(), **health(pid))
    browse(reader, pid, seconds=R3_BROWSE_SECONDS)
    end = time.monotonic()
    samples = [(t, free) for t, free in safety.samples if begin <= t <= end]
    lowest = min(available for _, available in samples)
    panel.metric('rich_soak_bounds', seconds=end - begin, samples=len(samples), min_available_kib=lowest)
    helper = str(panel.TOOLS / 'panel-smaps-probe.sh')
    before_state = perf.lean_state()
    before = health(pid)
    rich_report = subprocess.run(['sh', helper, str(pid), 'rich', start_ticks],
                                 text=True, capture_output=True, timeout=4)
    (capture.RUN / 'smaps-rich.txt').write_text(rich_report.stdout + rich_report.stderr)
    rich_report.check_returncode()
    print_status = dict(print_stats=dict(state='printing', filename=settings['files'][0], print_duration=240,
                                         info={'current_layer': 14, 'total_layer': 119}),
                        heater_bed={'temperature': 60, 'target': 60}, extruder={'temperature': 218, 'target': 218},
                        virtual_sdcard={'progress': .33})
    trigger = time.monotonic()
    panel.config(capture.CONFIG, dict(settings, status=print_status, lean_telemetry_start=trigger))
    probes = {}
    finished = {}
    modes = {5: ('lean-fast', 'lean-plus-0.5s'), 30: ('lean-settled', 'lean-plus-3s')}
    observed = []
    try:
        for step in range(41):
            target = trigger + step / 10
            time.sleep(max(0, target - time.monotonic()))
            if step in modes:
                mode, label = modes[step]
                path = capture.RUN / f'smaps-{mode}.txt'
                launched = time.monotonic()
                with path.open('w') as out:
                    proc = subprocess.Popen(['sh', helper, str(pid), mode, start_ticks],
                                            stdout=out, stderr=subprocess.STDOUT)
                probes[label] = (proc, path, launched, target)
            elapsed = time.monotonic() - trigger
            current = health(pid)
            observed.append((elapsed, current))
            panel.metric('memory_lean_sample', ms=elapsed * 1000, **current)
            for label, (proc, _, _, _) in probes.items():
                if label not in finished and proc.poll() is not None:
                    finished[label] = time.monotonic()
        for label, (proc, _, _, _) in probes.items():
            if label not in finished:
                proc.wait(timeout=2)
                finished[label] = time.monotonic()
    finally:
        for proc, _, _, _ in probes.values():
            panel.stop(proc)
    reports = {}
    for label, (proc, path, launched, target) in probes.items():
        output = path.read_text()
        reports[label] = output
        panel.metric('smaps_probe', sample=label, launch_ms=(launched - trigger) * 1000,
                     scheduled_ms=(target - trigger) * 1000, completed_by_ms=(finished[label] - trigger) * 1000,
                     status=proc.returncode, reported=output.startswith(f'state={label} '))
    (capture.RUN / 'smaps-lean.txt').write_text(''.join(reports.values()))
    settled = perf.lean_state()
    primary = min(observed, key=lambda item: abs(item[0] - .5))
    at_three = min(observed, key=lambda item: abs(item[0] - 3))
    panel.metric('rich_lean_probe', before=before, rich=before_state, lean=settled, primary=primary,
                 at_three=at_three, min_rich_available_kib=lowest)
    failures = []
    if len(reports) != 2 or any(probes[label][0].returncode or not output.startswith(f'state={label} ')
                               for label, output in reports.items()):
        failures.append('required smaps snapshots')
    if lowest < 45 * KIB:
        failures.append('RICH MemAvailable minimum of 45 MiB')
    if not settled['lean'] or settled['shed_pending'] or at_three[1]['rss_kib'] > 42 * KIB:
        failures.append('LEAN RSS by 3 seconds')
    if failures:
        raise panel.MeasurementError('Adaptive verification: ' + ', '.join(failures))


def supervised(env, stock, safety):
    from panel_design_fixture import RICH_FILES

    settings = {'files': RICH_FILES, 'rich_fixture': True}
    memory_r3 = (panel.ROOT / 'adaptive-r3').is_file()
    panel.config(capture.CONFIG, settings)
    python_paths = [str(capture.SOURCE), str(panel.TOOLS)]
    if env.get('KOBRA_DRY_APP_ASSETS'):
        python_paths.append(env['PYTHONPATH'])
    env = dict(panel.loader_environment(), **{key: value for key, value in env.items()
                                              if key not in panel.LOADER_KEYS})
    env.update(PYTHONPATH=os.pathsep.join(python_paths),
               KOBRA_BENCH_RUN=str(capture.RUN), KOBRA_ADAPTIVE_PANEL='1', KOBRA_TIMED_PANEL='1',
               KOBRA_ADAPTIVE_RAM='1')
    env.pop('KOBRA_INSTANT_NAV_EFFECT', None)
    env.pop('KOBRA_TRANSITION', None)
    if memory_r3:
        env['KOBRA_DIM_AFTER'] = '240'  # Keep the full stationary RICH dwell eligible.
    panel.APP_PID.unlink(missing_ok=True)
    control = subprocess.Popen(['sh', 'kobra-ui.sh'], cwd=capture.SOURCE, env=env)
    failures = []
    try:
        original, first = panel.wait_ready(lambda: visible(control.pid), timeout=20)
        pid = original[0]
        panel.panel.check_openers(stock, pid)
        panel.metric('adaptive_oom_before', processes=oom_scores(pid, safety.services))
        reader = panel.Scanout()
        try:
            reader.settle(selected='home')

            def rich_ready():
                state = perf.lean_state()
                return state if not state['lean'] and state['speculative'] else None

            panel.wait_ready(rich_ready, timeout=20)
            if memory_r3:
                rich_lean_probe(reader, original, safety, settings)
                return
            begin = time.monotonic()
            browse(reader, pid)
            end = time.monotonic()
            samples = [(t, free) for t, free in safety.samples if begin <= t <= end]
            low_since, longest = None, 0
            for stamp, free in samples:
                if free >= 44 * KIB:
                    low_since = None
                elif low_since is None:
                    low_since = stamp
                else:
                    longest = max(longest, stamp - low_since)
            lowest = min(free for _, free in samples)
            panel.metric('rich_soak_bounds', seconds=end - begin, samples=len(samples),
                         min_available_kib=lowest, seconds_below_44=longest)
            if lowest < 40 * KIB or longest > .70:
                failures.append('RICH soak headroom')
            if not shed_lean(pid, settings):
                failures.append('grown-to-LEAN memory or time target')
        finally:
            reader.close()

        panel.config(capture.CONFIG, settings)
        ready_reader = panel.Scanout()
        try:
            def stopped():
                state = perf.lean_state()
                view = state['view']
                return view if view and view[0] != 'print' else None

            view = panel.wait_ready(stopped, timeout=12)
            if view == ['done', 'done']:
                ready_reader.tap((690, 428), timeout=2)
            elif view != ['browse', 'home']:
                ready_reader.tap(panel.POINTS['home'], timeout=2)
            ready_reader.settle(selected='home')
        finally:
            ready_reader.close()
        scores = oom_scores(pid, safety.services)
        panel.metric('adaptive_oom_before_sigkill', processes=scores)
        ui = scores['ui']
        if ui['adj'] != 250 or any(ui['score'] <= val['score'] for name, val in scores.items() if name != 'ui'):
            failures.append('UI OOM scores')
        if candidate_pid(control.pid) != original or control.poll() is not None:
            raise RuntimeError('Refusing the crash probe because candidate identity changed')
        killed_at = time.monotonic()
        os.kill(pid, signal.SIGKILL)
        replacement, frame = panel.wait_ready(lambda: visible(control.pid, original), timeout=10)
        if replacement[0] == pid or 'app exited rc=137' not in (capture.RUN / 'supervisor.log').read_text():
            raise RuntimeError('Expected the isolated supervisor to recover from the recorded SIGKILL')
        panel.panel.check_openers(stock, replacement[0])
        with_ready = panel.Scanout()
        try:
            with_ready.settle(selected='home')
        finally:
            with_ready.close()
        panel.metric('adaptive_recovery', before=original, after=replacement,
                     kill_to_present_ms=(frame['frame'] - killed_at) * 1000,
                     visible=frame, processes=oom_scores(replacement[0], safety.services))
        if not 2 <= frame['frame'] - killed_at <= 6:
            failures.append('supervisor restart time')
        if failures:
            raise panel.MeasurementError('Adaptive verification incomplete: ' + ', '.join(failures))
    finally:
        # Stop the isolated supervisor before terminating its recorded child so it cannot respawn.
        child = candidate_pid(control.pid)
        panel.stop(control)
        if child is not None and candidate_pid(control.pid, allow_orphan=True) == child:
            os.kill(child[0], signal.SIGTERM)
            end = time.monotonic() + 6
            while candidate_pid(control.pid, allow_orphan=True) == child and time.monotonic() < end:
                time.sleep(.10)
            if candidate_pid(control.pid, allow_orphan=True) == child:
                raise RuntimeError('Isolated candidate survived cleanup')
        with (capture.RUN / 'kms-restore.log').open('w') as out:
            subprocess.run(panel.restore_command('l8-kms'), env=env, stdout=out, stderr=out,
                           timeout=6, check=True)


def check_idle():
    from stock_idle_preflight import IDLE_STATES, preflight

    print(preflight(states=IDLE_STATES, minimum_kib=70 * KIB), flush=True)


def deployed_pixels(reader):
    if reader == 'crtc':
        display = panel.ActiveDrm()
        try:
            return display._map(display.current())[:]
        finally:
            panel.close_drm(display)
    if reader == 'fbdev':
        with open('/dev/fb0', 'rb', buffering=0) as display:
            return display.read(capture.SIZE)
    raise ValueError(f'Unknown deployed display source: {reader}')


def frame_signature(pixels, rectangles):
    if len(pixels) != capture.SIZE:
        raise RuntimeError('Deployed scanout is not a complete 800x480 frame')
    spans = [span for rect in rectangles for span in panel.spans(*rect)]
    return panel.signature(pixels, spans)


def deployed_signature(reference):
    return frame_signature(deployed_pixels(reference['reader']), reference['rectangles'])


def run(owner, stock):
    panel.preflight(owner, stock)
    check_idle()
    reference = json.loads((panel.ROOT / 'deployed-home.json').read_text())
    home = deployed_signature(reference)
    if home != reference['signature']:
        raise RuntimeError('The deployed Home pixels do not match the verified reference')
    restore_ui = capture.restore
    services = service_identities(stock)
    initial = dmesg()
    (panel.ROOT / 'dmesg-before.txt').write_text(initial)
    safety = Safety(stock, initial, services)
    def checked_restore(owner, stock):
        restore_ui(owner, stock)
        # A process and a grab only establish ownership, so also check the Home pixels.
        marker = panel.ROOT / 'restored'
        marker.unlink()
        def home_visible():
            try:
                return deployed_signature(reference) == home
            except (OSError, RuntimeError, ValueError):
                return False

        panel.wait_ready(home_visible, timeout=12)
        pid = panel.panel.normal(stock)
        marker.touch()
        panel.metric('deployed_home_restored', pid=pid, signature=home)

    combined = (panel.ROOT / 'combined-tab-memory').is_file()
    if combined and capture.SOURCE.joinpath('hero_tint_worker').stat().st_mode & 0o777 != 0o755:
        raise RuntimeError('The r4 tint worker requires mode 0755 in the sealed archive')

    def measure(env, stock):
        failures = []
        if combined:
            from panel_idle_compare import tab_suite

            try:
                tab_suite(env, stock)
            except panel.MeasurementError as error:
                failures.append(str(error))
        try:
            supervised(env, stock, safety)
        except panel.MeasurementError as error:
            failures.append(str(error))
        if failures:
            raise panel.MeasurementError(' | '.join(failures))

    capture.boot_frames = lambda _env: None
    capture.restore = checked_restore
    capture.candidate = measure
    try:
        with safety.run():
            capture.run_session(owner, stock, budget=805 if combined else 620)
    finally:
        final = dmesg()
        (panel.ROOT / 'dmesg-after.txt').write_text(final)
        safety.check_kernel(final)


if __name__ == '__main__':
    run(sys.argv[1], int(sys.argv[2]))
