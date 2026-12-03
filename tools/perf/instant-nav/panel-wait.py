"""Bounded readiness checks, run only after acquiring the panel lock."""
import json
import os
from pathlib import Path
import sys
import time
from urllib.request import urlopen


def alive(pid):
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    return True


def pids_at(directory):
    pids = []
    for process in Path('/proc').iterdir():
        if not process.name.isdecimal():
            continue
        try:
            if os.readlink(process / 'cwd') == directory and (process / 'cmdline').read_bytes().startswith(b'python\0main.py'):
                pids.append(process.name)
        except OSError:
            continue
    return pids


def probe(kind, args):
    if kind == 'proxy':
        pid, endpoint = args
        if not alive(pid):
            raise RuntimeError('Proxy exited before readiness')
        with urlopen(endpoint, timeout=.18) as response:
            try:
                return response.status == 200 and json.loads(response.read(128)) == {
                    'ready': 'instant-nav', 'pid': int(pid)}
            except ValueError:
                return False
    if kind == 'app':
        pid, run, trace = args
        if not alive(pid):
            raise RuntimeError('App exited before its first Home scanout')
        runtime = Path(run)
        return ((runtime / 'app.pid').read_text() == pid and (runtime / 'ready').exists()
                and Path(trace).stat().st_size > 0)
    if kind == 'dead':
        return not alive(args[0])
    if kind == 'stopped':
        return not pids_at(args[0])
    if kind == 'deployed':
        directory, pidfile = args
        return pids_at(directory) == [Path(pidfile).read_text().strip()]
    raise ValueError(kind)


def wait(kind, args, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        next_poll = time.monotonic() + .20
        try:
            if probe(kind, args):
                return
        except OSError:
            pass
        time.sleep(max(0, min(deadline, next_poll) - time.monotonic()))
    raise SystemExit(f'Timed out waiting for {kind} readiness')


if __name__ == '__main__':
    kind, *args = sys.argv[1:]
    wait(kind, args, 3 if kind == 'dead' else 20)
