#!/usr/bin/env python3
"""Read live startup milestones and verify a physical Filament tap on scanout."""
import ctypes as ct
import fcntl
import json
import mmap
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time


APP = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
BOOT_ID = Path('/proc/sys/kernel/random/boot_id')
APP_PID = Path('/tmp/kobra-ui-app.pid')
DRM_STATE = Path('/sys/kernel/debug/dri/0/state')
OUT = Path('/tmp/kobra-ui.out')
APP_LOG = Path('/tmp/kobra-ui.log')
STARTUP = re.compile(rb'\[startup uptime=([\d.]+)\] ([^\r\n]+)')
HOME = (0x363B43, 0x0A0B0D)
FILAMENT = HOME[::-1]
POLL = .02


class Crtc(ct.Structure):
    _fields_ = [(name, ct.c_uint32) for name in ('crtc_id', 'buffer_id', 'x', 'y', 'width', 'height')] + [
        ('mode_valid', ct.c_int), ('mode', ct.c_uint8 * 68), ('gamma_size', ct.c_int)]


class GetFb(ct.Structure):
    _fields_ = [(name, ct.c_uint32) for name in ('fb', 'width', 'height', 'pitch', 'bpp', 'depth', 'handle')]


class MapDumb(ct.Structure):
    _fields_ = [('handle', ct.c_uint32), ('pad', ct.c_uint32), ('offset', ct.c_uint64)]


class Scanout:
    """Map only the active page, and never keep a DRM master fd."""

    def __enter__(self):
        self.fd = None
        self.maps = {}
        state = DRM_STATE.read_text()
        active = re.search(r'^crtc\[(\d+)\]:[^\n]*\n\s+enable=1\n\s+active=1\b', state, re.M)
        if not active:
            raise RuntimeError('The panel has no active DRM CRTC')
        self.crtc = int(active[1])
        self.console = re.search(r'^\s*allocated by = \[fbcon\]\s*$', state, re.M) is not None
        if self.console:
            fb = Path('/sys/class/graphics/fb0')
            expected = {'virtual_size': '800,480', 'bits_per_pixel': '32', 'stride': '3200', 'pan': '0,0'}
            if any((fb / key).read_text().strip() != value for key, value in expected.items()):
                raise RuntimeError('Unsupported console framebuffer geometry')
            with open('/dev/fb0', 'rb', buffering=0) as dev:
                self.maps[None] = mmap.mmap(dev.fileno(), 800 * 480 * 4, access=mmap.ACCESS_READ), 3200
            return self

        self.drm = ct.CDLL('libdrm.so.2', use_errno=True)
        self.drm.drmModeGetCrtc.argtypes = (ct.c_int, ct.c_uint32)
        self.drm.drmModeGetCrtc.restype = ct.POINTER(Crtc)
        self.drm.drmModeFreeCrtc.argtypes = (ct.POINTER(Crtc),)
        self.drm.drmIsMaster.argtypes = (ct.c_int,)
        self.drm.drmPrimeHandleToFD.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
        self.fd = os.open('/dev/dri/card0', os.O_RDONLY | os.O_CLOEXEC)
        if self.drm.drmIsMaster(self.fd) != 0:
            os.close(self.fd)
            raise RuntimeError('Scanout reader would hold DRM master')
        return self

    def __exit__(self, *_exc):
        for mapping, _stride in self.maps.values():
            mapping.close()
        if self.fd is not None:
            os.close(self.fd)

    def page(self):
        if self.console:
            return self.maps[None]
        current = self.drm.drmModeGetCrtc(self.fd, self.crtc)
        if not current:
            raise OSError(ct.get_errno(), 'Cannot read active CRTC')
        try:
            fb = current.contents.buffer_id
        finally:
            self.drm.drmModeFreeCrtc(current)
        if fb in self.maps:
            return self.maps[fb]
        request = GetFb(fb=fb)
        fcntl.ioctl(self.fd, 0xC01C64AD, request)  # DRM_IOCTL_MODE_GETFB
        if not request.handle:
            raise RuntimeError(f'DRM did not provide a readable handle for framebuffer {fb}')
        try:
            if (request.width, request.height, request.bpp) != (800, 480, 32):
                raise RuntimeError('Unsupported KMS framebuffer geometry')
            size = request.pitch * request.height
            try:
                dumb = MapDumb(handle=request.handle)
                fcntl.ioctl(self.fd, 0xC01064B3, dumb)  # DRM_IOCTL_MODE_MAP_DUMB
                mapping = mmap.mmap(self.fd, size, offset=dumb.offset, prot=mmap.PROT_READ)
            except OSError:
                shared = ct.c_int()
                flags = os.O_CLOEXEC
                if self.drm.drmPrimeHandleToFD(self.fd, request.handle, flags, ct.byref(shared)):
                    raise OSError(ct.get_errno(), f'Cannot map active KMS framebuffer {fb}')
                try:
                    mapping = mmap.mmap(shared.value, size, prot=mmap.PROT_READ)
                finally:
                    os.close(shared.value)
        finally:
            fcntl.ioctl(self.fd, 0x40086409, struct.pack('=II', request.handle, 0))  # release this reader's handle
        self.maps[fb] = mapping, request.pitch
        return self.maps[fb]

    def probes(self, coordinates):
        pixels, stride = self.page()
        offsets = [(479 - y) * stride + (799 - x) * 4 for x, y in coordinates]
        return tuple(int.from_bytes(pixels[offset:offset + 3], 'little') for offset in offsets)

    def rail(self):
        return self.probes(((18, 40), (18, 120)))

    def home_ready(self):
        home, filament, dot = self.probes(((18, 40), (18, 120), (129, 30)))
        return (home, filament) == HOME and dot in (0x4FD88A, 0xB9BEC6)  # Ready, Finished, Stopped


def marks(path, after):
    events = set()
    for name in (path.with_name(path.name + '.1'), path):
        try:
            contents = name.read_bytes()
        except FileNotFoundError:
            continue
        events.update((float(stamp), event.decode(errors='replace')) for stamp, event in STARTUP.findall(contents)
                      if float(stamp) >= after)
    return sorted(events)


def complete_home(after, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        launches = [stamp for stamp, event in marks(OUT, after) if event == 'launching main.py']
        if len(launches) > 1:
            raise RuntimeError('The supervisor had to launch Python more than once')
        if launches:
            home = [stamp for stamp, event in marks(APP_LOG, launches[0]) if event == 'home rendered']
            if home:
                pid = deployed_pid()
                proc = (Path('/proc') / str(pid) / 'stat').read_text().rsplit(') ', 1)[1].split()
                launch = int(proc[19]) / os.sysconf('SC_CLK_TCK')
                if not after - .05 <= launch <= home[0]:
                    raise RuntimeError('The PID and Home milestone do not belong to the same launch')
                return launch, home[0], pid
        time.sleep(.10)
    raise RuntimeError('The supervisor never logged a presented Home frame')


def deployed_pid():
    pid = int(APP_PID.read_text())
    if (Path('/proc') / str(pid) / 'cwd').readlink() != APP:
        raise RuntimeError('The measured process is not the deployed app')
    return pid


def require_ui_input(pid):
    """Check the target and stock UI before the one authorized test gesture."""
    if deployed_pid() != pid:
        raise RuntimeError('The app restarted before the tap check')
    proc = Path('/proc')
    stock = []
    for entry in proc.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            if (entry / 'comm').read_text().strip() == 'K3SysUi':
                stock.append((entry / 'stat').read_text().rsplit(') ', 1)[1][0])
        except FileNotFoundError:
            continue
    if not stock or any(state != 'T' for state in stock):
        raise RuntimeError('K3SysUi must be present and paused before injecting a tap')
    for fd in (proc / str(pid) / 'fd').iterdir():
        try:
            if fd.readlink() == Path('/dev/input/event0'):
                return
        except FileNotFoundError:
            continue
    raise RuntimeError('The deployed app has no touchscreen descriptor')


def inject_filament():
    # Reuse the repository's ktouch.py, supplied over stdin even after a reboot.
    subprocess.run([sys.executable, '-B', '-', '52', '122', '0.11'], input=KTOUCH_SOURCE,
                   text=True, stdout=sys.stderr, timeout=3, check=True)


def accepted_tap(pid, expected_owner):
    with Scanout() as screen:
        until = time.monotonic() + 6
        while not screen.home_ready():
            if time.monotonic() >= until:
                raise RuntimeError('Interactive Home was not visible on scanout')
            time.sleep(POLL)
        guard_lock(expected_owner)
        require_ui_input(pid)
        invoked = time.monotonic()
        inject_filament()
        until = time.monotonic() + 20
        while time.monotonic() < until:
            if deployed_pid() != pid:
                raise RuntimeError('The app restarted during the tap check')
            if screen.rail() == FILAMENT:
                return invoked, time.monotonic()
            time.sleep(POLL)
    raise RuntimeError('No accepted Filament tap was visible within 20 seconds')


def elapsed(later, earlier):
    return round(later - earlier, 3)


def emit(**row):
    print(json.dumps(row), flush=True)


def guard_lock(expected_owner):
    lock = Path('/tmp/panel.lock')
    if not lock.exists():
        return
    owner = (lock / 'owner').read_text().split()
    if not owner or owner[0] != expected_owner:
        raise RuntimeError('The current panel lock belongs to another track')


def tap_times(synthetic, pid, expected_owner, launch, home):
    if not synthetic:
        return {}
    invoked, tap = accepted_tap(pid, expected_owner)
    return dict(injection_uptime=round(invoked, 3), tap_uptime=round(tap, 3),
                launch_to_tap_s=elapsed(tap, launch), home_to_tap_s=elapsed(tap, home),
                injection_to_tap_s=elapsed(tap, invoked))


def restart(expected_owner, synthetic):
    for run in range(1, 6):
        guard_lock(expected_owner)
        print(f'Restart {run}/5.', file=sys.stderr, flush=True)
        after = time.monotonic()
        subprocess.run(['sh', 'app.sh', 'start'], cwd=APP, stdout=sys.stderr, check=True, timeout=15)
        launch, home, pid = complete_home(after, timeout=20)
        emit(kind='restart', run=run, launch_uptime=launch, home_uptime=home,
             launch_to_home_s=elapsed(home, launch),
             **tap_times(synthetic, pid, expected_owner, launch, home))


def boot(expected_owner, expected_boot, synthetic):
    guard_lock(expected_owner)
    if BOOT_ID.read_text().strip() != expected_boot:
        raise RuntimeError('The boot ID changed again before the interactive check')
    launch, home, pid = complete_home(0, timeout=3)
    designs = [(stamp, event) for stamp, event in marks(OUT, 0)
               if event in ('boot player first frame written', 'splash written') and stamp <= home]
    first, kind = designs[0] if designs else (None, None)
    emit(kind='boot', first_frame_uptime=first, first_frame_source=kind, launch_uptime=launch,
         home_uptime=home, launch_to_home_s=elapsed(home, launch),
         **tap_times(synthetic, pid, expected_owner, launch, home))


if __name__ == '__main__':
    args = sys.argv[1:]
    synthetic = '--synthetic-tap' in args
    if synthetic:
        args.remove('--synthetic-tap')
    if args[0] == 'restart':
        restart(args[1], synthetic)
    else:
        boot(args[1], args[2], synthetic)
