"""Drive evdev and record each verified app view."""

import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fbprobe import Touch


def atomic(path, value):
    tmp = Path(path + '.next')
    tmp.write_text(value)
    tmp.replace(path)


def expect(name, view, redraw=False, **fields):
    deadline = time.monotonic() + 6
    answer = None
    counter = 0
    while time.monotonic() < deadline:
        counter += 1
        token = f'{"redraw" if redraw else "observe"}:{name}:{counter}'
        atomic('observe', token)
        while time.monotonic() < deadline:
            time.sleep(.08)
            path = Path('observation')
            if path.is_file():
                answer = json.loads(path.read_text())
                if answer['token'] == token:
                    break
        if (answer and answer['token'] == token and answer['view'] == view
                and all(answer[key] == value for key, value in fields.items())):
            print(json.dumps(dict(step=name, **answer)), flush=True)
            return
    raise RuntimeError(f'{name}: expected {view} {fields}, got {answer}')


def run():
    pid = int(Path('/tmp/lvglbuild/app.pid').read_text())
    path = Path(f'/proc/{pid}')
    assert Path.cwd() == path.joinpath('cwd').resolve()
    cmdline = path.joinpath('cmdline').read_bytes().split(b'\0')
    assert any(arg.endswith(b'/panel-probe.py') for arg in cmdline)
    library = 'artifacts/tuned/lvgl-arm-linux-uclibc.so' if sys.argv[1] == 'tuned' else '/rinkhals/ui/lvgl/lvgl-arm-linux-uclibc.so'
    mapped = [line.split()[-1] for line in path.joinpath('maps').read_text().splitlines()
              if 'lvgl-arm-linux-uclibc.so' in line]
    assert mapped and all(name.endswith(library) for name in mapped), mapped

    with Touch() as touch:
        def tap(x, y):
            touch.frame((x, y), True)
            time.sleep(.16)
            touch.frame(None, False)
            time.sleep(.2)

        expect('ready Home', 'home')
        time.sleep(2)
        expect('Home full redraw', 'home', redraw=True, display='KMS page flip')
        tap(52, 126)
        expect('Filament', 'filament')
        tap(52, 205)
        expect('Files page 1', 'files', page=0)
        tap(748, 86)
        expect('Files page 2', 'files', page=1)
        tap(680, 86)
        expect('Files page 1 again', 'files', page=0)
        tap(211, 171)
        expect('Start', 'start')
        tap(270, 220)
        expect('Slot picker', 'start', overlay=True)
        tap(400, 331)
        expect('Slot picker closed', 'start', overlay=False)
        tap(52, 286)
        expect('Controls', 'controls')
        tap(410, 88)
        expect('Move tab', 'controls', controls='move')
        tap(52, 442)
        expect('Settings', 'settings')
        tap(52, 48)
        expect('Home again', 'home')
        atomic('phase', 'printing')
        expect('Printing', 'print', state='printing')
        tap(524, 423)
        expect('Tune', 'print', overlay=True)
        tap(405, 300)
        expect('Tune closed', 'print', overlay=False)
        atomic('phase', 'paused')
        expect('Paused', 'print', state='paused')
        atomic('phase', 'complete')
        expect('Done', 'done', state='complete')
        tap(690, 420)
        expect('Home after Done', 'home')
        atomic('phase', 'printing')
        expect('Second print', 'print')
        atomic('phase', 'error')
        expect('Error', 'error', state='error')


if __name__ == '__main__' and sys.argv[1:] != ['--archive-check']:
    run()
