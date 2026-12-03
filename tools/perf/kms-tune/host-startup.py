"""Run Startup's real host LVGL fixture with an emulated DRM device and the panel wrapper."""
import builtins
import mmap
import os
from pathlib import Path
import runpy
import sys
import time


def install_kms(main, lv, root, painted):
    import fbdev_180
    import kms_display as kms

    times = {'queued': [], 'presented': [], 'claims': 0}
    console = root / 'fb0.raw'
    console.write_bytes(b'\0' * kms.SIZE)

    class FakeDisplay:
        def __init__(self):
            self.fd = os.open(console, os.O_RDONLY)
            self.library = self
            self.pending = None
            times['drm opened'] = time.monotonic()

        def create_buffer(self):
            handle = len(getattr(self, 'pages', [])) + 1
            if handle == 1:
                self.pages = []
            self.pages.append(handle)
            return handle, handle, kms.STRIDE, mmap.mmap(-1, kms.SIZE)

        def remember_console(self):
            pass

        def queue(self, fb):
            assert self.pending is None
            self.pending = fb
            now = time.monotonic()
            times['queued'].append(now)
            self.flip_deadline = now + .5

        def wait(self):
            assert self.pending is not None
            time.sleep(max(0, times['queued'][-1] + 1/76.22 - time.monotonic()))
            self.pending = None
            ts = time.monotonic_ns()
            times['presented'].append(ts / 1e9)
            painted.append(ts / 1e9)
            return ts

        def restore(self):
            pass

        def drmModeRmFB(self, *args):
            return 0

    class Sysfs:
        def __truediv__(self, name):
            return type('Attribute', (), {'read_text': lambda _: {
                'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'
            }[name]})()

    kms.Display = FakeDisplay
    fbdev_180.Path = lambda _: Sysfs()
    fbdev_180.open = lambda name, *args, **kwargs: builtins.open(
        console if name == '/dev/fb0' else name, *args, **kwargs)
    original_claim = main.finish_boot_player

    def observed_claim():
        times['claims'] += 1
        return original_claim()

    main.finish_boot_player = observed_claim
    entry = Path(os.environ['KMS_PROBE_ENTRY'])
    probe = runpy.run_path(str(entry))
    probe['PanelApp'].tick.__globals__['ROOT'] = root
    main.App = probe['PanelApp']
    FakeDisplay.wait = probe['observe_flip'](FakeDisplay.wait)
    return times


def inspect_gate(app, lv, times, root, start):
    anchor = times['presented'][0]
    print(f'Constructor start → KMS open {(times["drm opened"] - start) * 1000:.1f} ms')
    print(f'Constructor start → first emulated KMS present {(anchor - start) * 1000:.1f} ms')
    print(f'Boot claim calls {times["claims"]}, initial view {app.view}')
    ready = root / 'ready'
    while not ready.exists() and time.monotonic() < start + 8:
        lv.timer_handler()
        time.sleep(.006)
    assert ready.read_text() == str(os.getpid()), 'missing readiness marker from actual Home REFR_READY event'
    assert app.view == ('browse', 'home')
    assert len(times['presented']) >= (2 if times['initial_offline'] else 1)
    print(f'Constructor start → Home KMS present {(times["presented"][-1] - start) * 1000:.1f} ms')
    result = app.tick()
    deadline = result if result is not None else app.update_deadline
    assert isinstance(deadline, (int, float))
    print(f'Panel tick returns {type(result).__name__}, effective deadline is numeric')
    app.display_pipeline.close()
    app.pointer.close()


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    source = root.parent / 'startup' / 'host-cold.py'
    program = source.read_text()
    program = program.replace(
        '    start = time.monotonic()\n    app = main.App()\n',
        '    kms_times = install_kms(main, lv, root, painted)\n'
        '    start = time.monotonic()\n    app = main.App()\n'
        '    kms_times["initial_offline"] = app.view == ("offline", "offline")\n'
        '    try:\n'
        '        inspect_gate(app, lv, kms_times, root, start)\n'
        '    finally:\n'
        '        print((root / "app.log").read_text(), end="")\n'
        '    return\n')
    program = program.replace("tempfile.TemporaryDirectory(prefix='startup-cold-')",
                              "tempfile.TemporaryDirectory(prefix='startup-cold-', dir=os.environ['KMS_TRACK'])")
    for name in ('KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_BOOT_PID', 'KOBRA_SPLASH_SHOWN'):
        os.environ.pop(name, None)
    os.environ['KMS_TRACK'] = str(root)
    os.environ['KOBRA_INSTANT_NAV'] = '0'
    os.environ['KOBRA_PROFILE_STARTUP'] = '1'
    exec(compile(program, str(source), 'exec'),
         {'__file__': str(source), 'install_kms': install_kms, 'inspect_gate': inspect_gate})
