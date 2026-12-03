"""Retire the paused stock UI after the replacement and Wi-Fi are established."""
import os
from pathlib import Path
import re
import signal
import sys


PROC = Path('/proc')
BACKLIGHT = Path('/sys/class/backlight/backlight')


class KeepStockForBoot(Exception):
    pass


def initialize_backlight():
    brightness = BACKLIGHT / 'brightness'
    actual = BACKLIGHT / 'actual_brightness'
    power = BACKLIGHT / 'bl_power'
    before = int(brightness.read_text()), int(actual.read_text()), int(power.read_text())
    print('backlight before init: brightness=%d actual_brightness=%d bl_power=%d' % before, flush=True)
    # This app has a dim timer and wake brightness, but no saved brightness setting.
    if int((BACKLIGHT / 'max_brightness').read_text()) != 255:
        raise ValueError('unexpected panel backlight range')
    if before[0] != 255:
        brightness.write_text('255\n')
    if before[2] != 0:
        power.write_text('0\n')
    return tuple(int(path.read_text()) for path in (brightness, actual, power)) == (255, 255, 0)


def proc_stat(pid):
    fields = (PROC / str(pid) / 'stat').read_text().rsplit(') ', 1)[1].split()
    return fields[0], int(fields[1]), fields[19]  # state, PPID, start time


def atomic_write(path, contents):
    temp = path.with_suffix(path.suffix + '.new')
    try:
        temp.write_text(contents)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def mark_home_ready(path):
    pid = os.getpid()
    atomic_write(Path(path), '%d %s\n' % (pid, proc_stat(pid)[2]))


def process_list():
    return (entry for entry in PROC.iterdir() if entry.name.isdecimal())


def args(process):
    return (process / 'cmdline').read_bytes().split(b'\0')


def link_to(path, target):
    try:
        return os.readlink(path) == str(target)
    except OSError:
        return False


def home_ready(pid, marker, parent):
    state, owner, start = proc_stat(pid)
    if state in ('T', 't', 'Z', 'X') or owner != parent:
        return False
    if marker.read_text().split() != [str(pid), start]:
        return False
    here = Path(__file__).resolve().parent
    app_pids = []
    for process in process_list():
        if not link_to(process / 'cwd', here):
            continue
        try:
            command = args(process)
            if (re.fullmatch(rb'python[0-9.]*', command[0].rsplit(b'/', 1)[-1])
                    and any(arg in (b'main.py', os.fsencode(here / 'main.py')) for arg in command[1:])):
                app_pids.append(int(process.name))
        except OSError:
            continue
    if app_pids != [pid]:
        return False
    fds = tuple((PROC / str(pid) / 'fd').iterdir())
    return (any(link_to(fd, '/dev/dri/card0') for fd in fds)
            and any(link_to(fd, '/dev/input/event0') for fd in fds))


def wifi_workers_independent():
    workers = set()
    for process in process_list():
        try:
            name = (process / 'comm').read_text().strip()
            if name not in ('wpa_supplicant', 'udhcpc'):
                continue
            state, parent, _ = proc_stat(process.name)
            if parent != 1 or state in ('T', 't', 'Z', 'X'):
                continue
            if {b'wlan0', b'-iwlan0'} & set(args(process)):
                workers.add(name)
        except (OSError, IndexError, ValueError):
            continue
    return workers == {'wpa_supplicant', 'udhcpc'}


def retire(pid, marker, parent, boot_marker, stock):
    from reboot_guard import RETIREMENT_STATES, get, preflight

    processes = []
    for stock_pid in stock:
        state, _, start = proc_stat(stock_pid)
        if state != 'T' or (PROC / str(stock_pid) / 'comm').read_text().strip() != 'K3SysUi':
            return False
        processes.append((stock_pid, start))
    if not processes or not wifi_workers_independent():
        return False
    info = get('/server/info')
    if info['klippy_connected'] is not True or info['klippy_state'] != 'ready':
        return False
    if not home_ready(pid, marker, parent):
        return False
    try:
        preflight(states=RETIREMENT_STATES, retirement=True)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        raise KeepStockForBoot(error) from error
    if not home_ready(pid, marker, parent):
        return False

    # Record the same-boot handoff before removing stock so a supervisor crash
    # between signalling it and launching the next app cannot strand startup.
    boot_id = (PROC / 'sys/kernel/random/boot_id').read_text().strip()
    if not boot_id:
        return False
    atomic_write(boot_marker, boot_id + '\n')
    try:
        available = next(line.split()[1] for line in (PROC / 'meminfo').read_text().splitlines()
                         if line.startswith('MemAvailable:'))
        print('MemAvailable before stock UI retirement: %s KiB' % available, flush=True)
    except (OSError, StopIteration):
        pass
    for stock_pid, start in processes:
        state, _, current = proc_stat(stock_pid)
        if state != 'T' or current != start or os.getppid() != parent:
            return False
        if (PROC / str(stock_pid) / 'comm').read_text().strip() != 'K3SysUi':
            return False
        os.kill(stock_pid, signal.SIGKILL)
        print('retired paused K3SysUi pid %d' % stock_pid, flush=True)
    return True


def main(argv):
    try:
        if argv == ['panel-light']:
            return int(not initialize_backlight())
        parent, app = map(int, argv[:2])
        ok = retire(app, Path(argv[2]), parent, Path(argv[3]), map(int, argv[4:]))
    except KeepStockForBoot as error:
        print('retirement deferred for this boot: %s' % error, flush=True)
        return 2
    except (OSError, IndexError, ValueError, TypeError, KeyError, AttributeError):
        ok = False  # An unconfirmed or disappearing process stays untouched.
    return int(not ok)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
