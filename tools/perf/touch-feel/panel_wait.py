"""Bound readiness waits on the panel to 20 seconds, without shell usleep."""
from pathlib import Path
import sys
import time
from urllib.request import urlopen


def live(pid):
    if not pid.isdecimal():
        return False
    try:
        state = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0]
        return state != 'Z'
    except (OSError, IndexError):
        return False


def matches(mode, args):
    if mode == 'http':
        url, pid = args
        if not live(pid):
            raise RuntimeError('Proxy exited while starting')
        try:
            with urlopen(url, timeout=.2) as response:
                return response.status == 200
        except OSError:
            return False
    if mode == 'exit':
        return not live(args[0])
    path = Path(args[0])
    try:
        pid = path.read_text().strip()
    except FileNotFoundError:
        pid = ''
    if mode == 'pid':
        return live(pid)
    wanted, ready = args[1:]
    if not live(wanted):
        raise RuntimeError('Touch fixture exited while starting')
    return pid == wanted and Path(ready).is_file()


mode, timeout, *args = sys.argv[1:]
deadline = time.monotonic() + float(timeout)
while not matches(mode, args):
    if time.monotonic() >= deadline:
        sys.exit(f'Timed out waiting for {mode}: {args}')
    time.sleep(.05 if mode == 'http' else .2)
