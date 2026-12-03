"""Readiness checks shared by the staged host dispatch and the printer."""
import os
from pathlib import Path
import sys
import time
from urllib.request import ProxyHandler, build_opener


def wait_for(test, description, pid=None):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        started = time.monotonic()
        if pid is not None:
            fields = Path(f'/proc/{pid}/stat').read_text().rsplit(') ', 1)[1].split()
            if fields[0] in ('Z', 'X'):
                raise RuntimeError(f'{description} process exited')
        if test():
            return
        time.sleep(max(0, .2 - (time.monotonic() - started)))
    raise TimeoutError(f'{description} did not become ready in 20 s')


def proxy_ready():
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open('http://127.0.0.1:7199/server/info', timeout=.19) as response:
            return response.status == 200
    except OSError:
        return False


if __name__ == '__main__':
    kind, raw_pid, *paths = sys.argv[1:]
    pid = int(raw_pid)
    if kind == 'proxy':
        wait_for(proxy_ready, 'fake Moonraker', pid)
    elif kind == 'app':
        stamp, pid_file = map(Path, paths)
        wait_for(lambda: stamp.is_file() and pid_file.is_file() and pid_file.read_text().strip() == raw_pid,
                 'first Print flush', pid)
    else:
        raise SystemExit('expected proxy or app')
