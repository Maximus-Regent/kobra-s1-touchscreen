"""Sample the guarded print app and gklib without injecting input."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import signal
import threading
import time
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_ready import wait_for
from panel_state import process
from panel_proxy import HEALTH_QUERY, QUERY

HZ = os.sysconf('SC_CLK_TCK')
LOGS = (Path('/var/log/gklib.log'), Path('/tmp/klippy.log'),
        Path('/userdata/app/gk/printer_data/logs/klippy.log'))
TIMING_ERROR = re.compile(rb'timer too close|mcu[^\n]*shutdown|shutdown[^\n]*mcu', re.IGNORECASE)


def counters(pid):
    fields = process(pid)
    return int(fields[11]) + int(fields[12]), int(fields[16]), int(fields[19])


def sampler(app, klipper, seconds, stream):
    before = time.monotonic(), counters(app), counters(klipper)
    for _ in range(seconds):
        time.sleep(1)
        after = time.monotonic(), counters(app), counters(klipper)
        row = {'start': before[0], 'end': after[0]}
        for i, name in ((1, 'ui'), (2, 'gklib')):
            if before[i][2] != after[i][2] or (i == 2 and before[i][1] != after[i][1]):
                raise RuntimeError(f'{name} process replaced or reprioritized')
            row[name + '_cpu'] = 100 * (after[i][0] - before[i][0]) / HZ / (after[0] - before[0])
            row[name + '_nice'] = after[i][1]
        print(json.dumps(row), file=stream, flush=True)
        before = after


def schedstat(pid, run, stop):
    try:
        enabled = Path('/proc/sys/kernel/sched_schedstats').read_text().strip()
    except OSError:
        enabled = 'unknown'
    (run / 'schedstat-mode.txt').write_text(enabled + '\n')
    proc = Path(f'/proc/{pid}/schedstat')
    with (run / 'schedstat.jsonl').open('w') as stream:
        before = None
        while not stop.is_set():
            try:
                _, delay, slices = map(int, proc.read_text().split())
            except (OSError, ValueError) as error:
                print(json.dumps({'error': str(error)}), file=stream)
                break
            now = time.monotonic()
            if before is not None:
                row = {'start': before[0], 'end': now, 'delay_ms': (delay - before[1]) / 1e6,
                       'slices': slices - before[2]}
                print(json.dumps(row), file=stream)
            before = now, delay, slices
            stop.wait(.02)


def rtt(run, stop):
    opener = build_opener(ProxyHandler({}))
    request = Request('http://127.0.0.1:7199' + QUERY, headers={'X-Print-Live-Probe': '1'})
    with (run / 'rtt.jsonl').open('w') as stream:
        while not stop.is_set():
            start = time.monotonic()
            try:
                with opener.open(request, timeout=3) as reply:
                    data = json.load(reply)
                row = {'start': start, 'rtt_ms': (time.monotonic() - start) * 1000,
                       'upstream_rtt_ms': data['upstream_rtt_ms']}
            except (OSError, ValueError, KeyError) as error:
                row = {'start': start, 'error': str(error)}
            print(json.dumps(row), file=stream, flush=True)
            stop.wait(max(0, 1 - (time.monotonic() - start)))


def priorities(pid):
    return {entry.name: int(process(entry.name)[16])
            for entry in Path(f'/proc/{pid}/task').iterdir() if entry.name.isdecimal()}


def context_switches(pid):
    keys = ('voluntary_ctxt_switches', 'nonvoluntary_ctxt_switches')
    fields = dict(line.split(':', 1) for line in Path(f'/proc/{pid}/status').read_text().splitlines() if ':' in line)
    return {key: int(fields[key]) for key in keys}


def klipper_health():
    opener = build_opener(ProxyHandler({}))
    request = Request('http://127.0.0.1:7199' + HEALTH_QUERY, headers={'X-Print-Live-Probe': '1'})
    try:
        with opener.open(request, timeout=3) as reply:
            return json.load(reply)['result']['status']
    except (OSError, ValueError, KeyError) as error:
        return {'error': str(error)}


def log_offsets():
    offsets = {}
    for path in LOGS:
        try:
            info = path.stat()
            offsets[path] = info.st_ino, info.st_size
        except OSError:
            pass
    return offsets


def log_errors(offsets):
    result = {}
    for path in LOGS:
        try:
            with path.open('rb') as stream:
                info = os.fstat(stream.fileno())
                inode, offset = offsets.get(path, (info.st_ino, 0))
                rotated = inode != info.st_ino or offset > info.st_size
                start = 0 if rotated else offset
                stream.seek(max(start, info.st_size - 262144))
                lines = [line.decode(errors='replace').strip() for line in stream if TIMING_ERROR.search(line)]
                result[str(path)] = {'errors': lines, 'rotated': rotated,
                                     'truncated_capture': info.st_size - start > 262144}
        except OSError as error:
            result[str(path)] = {'unavailable': str(error)}
    return result


def terminate(signum, frame):
    raise SystemExit(128 + signum)


def measure(app, klipper, run):
    nices = priorities(app)
    workers = json.loads((run / 'workers.json').read_text())
    if not workers or any(nices.get(tid) != 19 for tid in workers):
        raise RuntimeError(f'Moonraker worker priority differs from +19: {workers}, native nices: {nices}')
    (run / 'priorities.json').write_text(json.dumps({'tasks': nices, 'moon_workers': workers}))
    signal.signal(signal.SIGTERM, terminate)
    offsets = log_offsets()
    health_before = klipper_health()
    context_before = context_switches(klipper)
    stop = threading.Event()
    observers = [threading.Thread(target=schedstat, args=(klipper, run, stop)),
                 threading.Thread(target=rtt, args=(run, stop))]
    with (run / 'wake-probe.json').open('w') as output:
        probe_path = os.environ.get('PRINT_LIVE_HOST_PROBE') or str(Path(__file__).with_name('wake-probe'))
        probe_nice = '0' if os.environ.get('PRINT_LIVE_HOST_CHECK') == '1' else '-5'
        probe = subprocess.Popen([probe_path, probe_nice, '5000'], stdout=output)
        for thread in observers:
            thread.start()
        try:
            with (run / 'cpu.jsonl').open('w') as stream:
                sampler(app, klipper, int(os.environ.get('PANEL_SAMPLE_SECONDS', '90')), stream)
            os.kill(app, signal.SIGUSR1)
            wait_for((run / 'dump.ready').is_file, 'flush counters', app)
        finally:
            stop.set()
            if probe.poll() is None:
                probe.terminate()
            probe_status = probe.wait()
            if probe_status:
                output.write(json.dumps({'probe_exit_code': probe_status}) + '\n')
            for thread in observers:
                thread.join()
            context_after = context_switches(klipper)
            evidence = {'before': health_before, 'after': klipper_health(), 'timing_logs': log_errors(offsets),
                        'switches': {key: context_after[key] - before for key, before in context_before.items()}}
            (run / 'klipper-health.json').write_text(json.dumps(evidence, indent=2) + '\n')


if __name__ == '__main__':
    app, klipper, run = sys.argv[1:]
    measure(int(app), int(klipper), Path(run))
