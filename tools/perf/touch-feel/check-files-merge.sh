#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d /tmp/touch-feel-files.XXXXXX)
trap 'rm -r -- "$work"' EXIT
mkdir "$work/app"
cp ../files-fast/app/*.py "$work/app/"
cp app/touch_gesture.py app/ui_motion.py "$work/app/"
ln -s "$(realpath ../../design/assets/src-fonts)" "$work/app/fonts"
python3 - "$work/app/main.py" <<'PY'
from pathlib import Path
import sys

merged = Path(sys.argv[1])
motion = Path('app/main.py').read_text()
files = merged.read_text()
# As agreed with files-fast, keep its complete Files view and the touch lifecycle
# of the integrated patch. The other differences are imports and setup.
def copy_block(begin, end):
    global files
    m0 = motion.index(begin)
    m1 = motion.index(end, m0)
    f0 = files.index(begin)
    f1 = files.index(end, f0)
    files = files[:f0] + motion[m0:m1] + files[f1:]

copy_block('from ui_motion import', 'time.tzset')
copy_block('def _tap_down(', 'def set_fill(')
copy_block('def tap(', 'def button(')
files = files.replace('PRESS_RELEASES = {}\n', 'PRESS_RELEASES = {}\nCONTACT_PRESS = None\n')
files = files.replace('GUARD = [lambda: False]', 'GUARD = [lambda for_press=False: False]')
files = files.replace('        self.files_touch = None\n        self.files_drag = False\n',
                      '        self.contact = None\n        self.files_releases = []\n'
                      '        self.files_viewport_area = lv.area()\n'
                      '        self.contact_released = self.observes_reports = False\n')
copy_block('    def guard(', '    def backlight(')
merged.write_text(files)
PY
sed "s@track = Path(__file__).resolve().parent@track = Path('../files-fast').resolve()@" \
    ../files-fast/host-check.py >"$work/check.py"
cat >>"$work/check.py" <<'PY'

from traces import traces

clicks = []
app.open_start = clicks.append
for trace in traces():
    clicks.clear()
    app.files_page = trace.page
    app.render()
    start = time.monotonic()
    for ms, x, y in trace.samples:
        while time.monotonic() < start + ms / 1000:
            drive()
        point, down = (x, y), True
        app.touch.read()
    while time.monotonic() < start + trace.release_ms / 1000:
        drive()
    down = False
    app.touch.read()
    until = time.monotonic() + .32
    while time.monotonic() < until:
        drive()
    assert (app.files_page, len(clicks)) == (trace.target, int(trace.kind == 'tap')), trace
print('Retained Files view passed all 11 touch replay cases')
PY
KOBRA_MOONRAKER=http://127.0.0.1:7199 PYTHONPATH="$PWD" /home/z/venv-design/bin/python \
    "$work/check.py" "$work/app" "$work/evidence" >evidence/files-merge.log
cat evidence/files-merge.log
