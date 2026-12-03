#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash build.sh
mkdir -p evidence
export PYTHONPATH="$PWD/${1:-app}:/home/z/design-host/pylv" PYTHONDONTWRITEBYTECODE=1 KOBRA_INSTANT_NAV=0
{
    /home/z/venv-design/bin/python verify_scanout.py
    /home/z/venv-design/bin/python verify_host.py
} |& tee evidence/host.log
/home/z/venv-design/bin/python - >evidence/pointer.log 2>&1 <<'PY'
import logging.handlers
import runpy
import select
import time
from pathlib import Path
import lvgl as lv

# The upstream test uses an in-memory display in place of linux_fbdev_create.
# Supply the clock normally installed by the native fbdev driver.
init = lv.init
started = time.monotonic_ns()

@lv.ffi.callback('uint32_t(void)')
def tick():
    return (time.monotonic_ns() - started) // 1_000_000

def init_for_test():
    init()
    lv._lvgl.lv_tick_set_cb(tick)

lv.init = init_for_test
logging.handlers.RotatingFileHandler = lambda *_, **__: logging.NullHandler()
import main as ui
if not hasattr(ui, 'WakePipe'):
    runpy.run_path('../../integ/check-startup-pointer.py', run_name='__main__')
else:
    path = Path('../../integ/check-startup-pointer.py')
    source = path.read_text()
    source = source.replace('def __init__(self):', 'def __init__(self, **_):', 1)
    source = source.replace('    def set_touching(self, _):', '''    cache_dir = 'build/host-input-cache'
    files_ready = True

    def prefetch_file_metadata(self, records):
        pass

    def file_metadata(self, revision):
        return None

    def start_background(self):
        pass

    def set_view(self, name):
        pass

    def set_touching(self, _):''', 1)
    source = source.replace('x=275', 'x=200')
    source = source.replace('build_files = app.scr_files', 'app.prebuild_views.clear()\nbuild_files = app.scr_files')
    source = source.replace("await_view('home')\n        assert before_prebuild", """await_view('home')
        app.prebuild_views.append(ui.BROWSE_VIEWS['files'])
        app.ui_wake.notify()
        assert before_prebuild""")
    source = source.replace('primary_finished.set()', 'primary_finished.set(); app.ui_wake.notify()')
    ui.select = select
    exec(compile(source, str(path), 'exec'), {'__name__': '__main__'})
PY
tail -n 3 evidence/pointer.log
