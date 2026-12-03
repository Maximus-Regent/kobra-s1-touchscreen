"""Wait for the isolated proxy or first confirmed app scanout."""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import sys
import time


def alive(pid):
    os.kill(pid, 0)


def get(port, path, timeout):
    connection = HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        connection.request('GET', path)
        reply = connection.getresponse()
        if reply.status != 200:
            raise OSError(f'{path} returned HTTP {reply.status}')
        return reply.read()
    finally:
        connection.close()


def ready_proxy(pid, port, deadline):
    while time.monotonic() < deadline:
        alive(pid)
        try:
            get(port, '/moonclient-stats', .2)
            break
        except (OSError, ValueError):
            time.sleep(.05)
    else:
        raise RuntimeError('Fake Moonraker listener never returned HTTP 200 within 20 s')
    body = get(port, '/printer/objects/query?print_stats=state', 8)
    state = json.loads(body)['result']['status']['print_stats']['state']
    if state not in ('standby', 'complete', 'cancelled', 'error'):
        raise RuntimeError(f'Printer state is {state}; leaving the deployed app in place')
    print(f'Fake Moonraker ready, read-only status {state}', flush=True)


def ready_app(pid, runtime, deadline):
    while time.monotonic() < deadline:
        alive(pid)
        try:
            if (runtime / 'app.pid').read_text() == str(pid) and (runtime / 'ready').read_text() == str(pid):
                return
        except FileNotFoundError:
            pass
        time.sleep(.2)
    raise RuntimeError('App PID and confirmed Home scanout did not arrive within 20 s')


if __name__ == '__main__':
    mode, pid, target = sys.argv[1:]
    deadline = time.monotonic() + 20
    if mode == 'proxy':
        ready_proxy(int(pid), int(target), deadline)
    else:
        ready_app(int(pid), Path(target), deadline)
