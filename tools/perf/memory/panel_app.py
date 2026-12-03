"""Run the real application against an isolated fixture and sample its own procfs."""
import os
from pathlib import Path
import sys
import time

from profile_memory import PROC, report, snapshot, values


def instrument_trim(app, label):
    if not getattr(getattr(app, 'heap_trim', None), 'trim', None):
        return
    trim = app.heap_trim.trim
    rollup = PROC / 'smaps_rollup'

    def measured(pad):
        before = values(rollup)['Rss']
        start = time.monotonic()
        result = trim(pad)
        elapsed = (time.monotonic() - start) * 1000
        after = values(rollup)['Rss']
        report(label=label, phase='trim', before_kib=before, after_kib=after,
               malloc_trim_result=result, trim_ms=round(elapsed, 3))
        return result

    if rollup.exists():
        app.heap_trim.trim = measured


def main():
    appdir, label = sys.argv[1:3]
    sys.path.insert(0, appdir)
    import main as module
    import moon
    import panel_fixture

    panel_fixture.install(module, moon)
    module.App.backlight = lambda self, level: None
    if hasattr(module, 'KOBRA_LOG'):
        module.KOBRA_LOG = '/tmp/memory/app.log'
    app = module.App()
    instrument_trim(app, label)
    start = time.monotonic()
    counter = 0

    def sample(timer=None):
        nonlocal counter
        capture = snapshot(app, module, detailed=counter % 8 == 0)
        phase = app.view[1] if app.view else None
        stats = {}
        thumb = getattr(module, 'THUMBNAILS', None) or getattr(app, 'thumb_cache', None)
        if thumb is not None:
            stats.update(thumbnail_bytes=thumb.bytes, thumbnail_entries=len(thumb.entries))
        report(label=label, view=phase, seconds=round(time.monotonic() - start, 3),
               **capture, **stats)
        counter += 1

    sample()
    runtime = Path(os.environ.get('MEMORY_PANEL_RUNTIME', '/tmp/memory'))
    runtime.joinpath('app.pid').write_text(str(os.getpid()))

    def first_home(timer):
        if app.view and app.view[1] == 'home' and app.moon.files:
            # The staged 18:23 app uses synchronous fbdev flush.
            module.lv.refr_now(app.disp)
            runtime.joinpath('app.ready').write_text(str(os.getpid()))
            timer.pause()

    module.lv.timer_create(first_home, 100, None)
    module.lv.timer_create(sample, 1000, None)
    app.run()


if __name__ == '__main__':
    main()
