"""Replay unverified and normal Start contacts and record the real request bytes."""

import argparse
import json
from io import BytesIO
from pathlib import Path
from queue import Empty
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit
from unittest.mock import patch

from screens import JOB, ROOT, Renderer, printer_state


START = (340, 428)
CONFIRM = (495, 324)
BACK = (175, 324)
QUERY = b'/printer/objects/query?mmu=ttg_map'
PRINT = b'/printer/print/start?filename=Lift%20handle.gcode.3mf'


def touch(renderer, position, pressed, frames):
    renderer.contact = *position, pressed
    renderer.app.touch.read()
    renderer.pump(frames)


def no_command(moon):
    assert moon._jobs.empty()
    assert moon.command('start') is None


def start_requests(renderer):
    """Run just the queued job with the existing Moon request builder."""
    moon, client = renderer.app.moon, renderer.moon
    mapping = renderer.app.ttg()
    requests = []

    def urlopen(request, *, timeout):
        url = urlsplit(request.full_url)
        target = (url.path + ('?' + url.query if url.query else '')).encode('ascii')
        requests.append((request.get_method(), target, request.data, timeout))
        if url.path == '/printer/gcode/script':
            mapping[:] = map(int, unquote(url.query).split('MAP=')[1].split(','))
        result = 'ok' if request.get_method() == 'POST' else {'status': {'mmu': {'ttg_map': mapping}}}
        return BytesIO(json.dumps({'result': result}).encode())

    assert moon._jobs.qsize() == 1
    with patch.object(client.urllib.request, 'urlopen', urlopen):
        try:
            client.Moon._job_loop(moon, SimpleNamespace(get=moon._jobs.get_nowait))
        except Empty:
            pass
    assert moon._jobs.empty()
    return requests


def reset(renderer, *, missing=False, partial=False):
    app, moon = renderer.app, renderer.app.moon
    app.close_overlay()
    moon.notice = None
    app.pending = None
    app.started_file = None
    app.overrides.clear()
    renderer.state(printer_state())
    renderer.files([JOB])
    complete = moon._meta[JOB]
    moon._meta_fail.pop(JOB, None)
    if missing:
        moon._meta.pop(JOB)
        moon._meta_fail[JOB] = renderer.clock.wall()
    if partial:
        moon._meta[JOB] = {**complete, 'tools': [complete['tools'][0],
                                               {**complete['tools'][1], 'type': ''}]}
    app.open_start(JOB)
    renderer.pump()
    return complete


def verify(renderer, baseline):
    app, moon = renderer.app, renderer.app.moon
    expected = [('GET', QUERY, None, 6), ('POST', PRINT, b'', 75)]
    remapped = [
        ('GET', QUERY, None, 6),
        ('POST', b'/printer/gcode/script?script=MMU_TTG_MAP%20MAP%3D2%2C1%2C2%2C3', b'', 15),
        ('GET', QUERY, None, 6),
        ('POST', PRINT, b'', 75),
    ]

    reset(renderer)
    touch(renderer, START, 1, 3)
    no_command(moon)
    touch(renderer, START, 0, 1)
    normal = start_requests(renderer)
    assert normal == expected, normal
    print('Readable: queue on first release frame, requests:', normal)

    reset(renderer, missing=True)
    if baseline:
        renderer.tap(*START)
        unreadable = start_requests(renderer)
        assert unreadable == expected, unreadable
        print('Unreadable: one tap queues a start, requests:', unreadable)
    else:
        # A double tap at Start or within the sheet and a partial hold must all queue zero.
        renderer.tap(*START)
        renderer.tap(*START)
        no_command(moon)
        if not app.modal_open():
            renderer.tap(*START)
        assert app.modal_open()
        renderer.tap(*CONFIRM)
        renderer.tap(*CONFIRM)
        touch(renderer, CONFIRM, 1, 28)
        touch(renderer, CONFIRM, 0, 3)
        no_command(moon)
        touch(renderer, CONFIRM, 1, 70)
        touch(renderer, CONFIRM, 0, 3)
        renderer.tap(*CONFIRM)
        unreadable = start_requests(renderer)
        assert unreadable == expected, unreadable
        print('Unreadable: zero on rapid taps and early release, one on hold, requests:', unreadable)

    reset(renderer, partial=True)
    # Select another physical slot using the existing picker.
    renderer.tap(266, 274)
    assert app.modal_open()
    renderer.tap(472, 218)
    assert app.overrides[JOB] == {0: 2}
    renderer.tap(*START)
    if baseline:
        renderer.label('Start anyway')
        no_command(moon)
        touch(renderer, START, 1, 70)
        touch(renderer, START, 0, 3)
    else:
        assert app.modal_open()
        no_command(moon)
        touch(renderer, CONFIRM, 1, 70)
        touch(renderer, CONFIRM, 0, 3)
    partial = start_requests(renderer)
    assert partial == remapped, partial
    print('Partial with manual slot 3: requests:', partial)

    if baseline:
        return

    # Publish fully readable details during the contact, before the overlay can refresh.
    complete = reset(renderer, missing=True)
    renderer.tap(*START)
    touch(renderer, CONFIRM, 1, 8)
    moon._meta[JOB] = {**complete, 'tools': [complete['tools'][0]]}
    moon.meta_ver += 1
    moon.notify()
    renderer.pump(64)
    touch(renderer, CONFIRM, 0, 3)
    assert app.modal_open()
    renderer.label('File details or slot plan changed.', app.overlay)
    old_warning = 'File material and slot assignments are unverified.'
    assert all(obj.get_text() != old_warning for obj, _, _ in renderer.layout.visible(app.overlay, (0, 0, 800, 480))
               if isinstance(obj, renderer.lv.label))
    renderer.tap(*CONFIRM)
    no_command(moon)
    renderer.tap(*BACK)
    assert not app.modal_open()
    renderer.tap(*START)
    assert start_requests(renderer) == expected
    print('Late details during hold: no command until a fresh Start tap')

    reset(renderer)
    moon.offline_since = renderer.clock.monotonic()
    moon._publish_state({'online': False})
    assert app.st()['stale']
    renderer.tap(*START)
    renderer.pump()
    no_command(moon)
    renderer.label('Printer not ready')
    print('Readable Start while offline: visible reason and zero requests')

    reset(renderer)
    touch(renderer, START, 1, 3)
    moon._publish_state(printer_state(webhooks={'state': 'startup'}))
    touch(renderer, START, 0, 3)
    renderer.pump()
    no_command(moon)
    assert app.toast_obj is not None
    renderer.label('Printer not ready', app.toast_obj)
    print('Firmware becomes unavailable during ordinary Start: visible banner and zero requests')

    reset(renderer, missing=True)
    renderer.tap(*START)
    touch(renderer, CONFIRM, 1, 8)
    # Preserve the last-good view during the offline grace period.
    moon.offline_since = renderer.clock.monotonic()
    moon._publish_state({'online': False})
    assert app.st()['stale']
    renderer.pump(64)
    touch(renderer, CONFIRM, 0, 3)
    no_command(moon)
    renderer.label('Printer unavailable.', app.overlay)
    renderer.state(printer_state())
    touch(renderer, CONFIRM, 1, 70)
    touch(renderer, CONFIRM, 0, 3)
    no_command(moon)
    print('Offline at hold completion: zero requests before and after reconnecting with the blocked review')

    reset(renderer, missing=True)
    renderer.tap(*START)
    touch(renderer, CONFIRM, 1, 8)
    moon.offline_since = renderer.clock.monotonic()
    moon._publish_state({'online': False})
    renderer.pump(16)
    no_command(moon)
    renderer.state(printer_state())
    renderer.pump(48)
    touch(renderer, CONFIRM, 0, 3)
    assert start_requests(renderer) == expected
    print('Recovered before the same hold completed: one deliberate start')

    reset(renderer, missing=True)
    renderer.tap(*START)
    touch(renderer, CONFIRM, 1, 8)
    # Replace the file under the same name while the same fallback would still be shown.
    moon.files = [{**moon.files[0], 'size': moon.files[0]['size'] + 1}]
    moon._by_path = {JOB: moon.files[0]}
    moon.files_ver += 1
    moon.notify()
    renderer.pump(64)
    touch(renderer, CONFIRM, 0, 3)
    no_command(moon)
    renderer.label('File details or slot plan changed.', app.overlay)
    print('Replaced file during hold: zero requests')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='original app checkout for recording pre-change requests')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='kobra-start-review-') as temporary:
        work = Path(temporary)
        renderer = Renderer(work)
        renderer.install(args.baseline.resolve() if args.baseline else ROOT, work)
        verify(renderer, args.baseline is not None)


if __name__ == '__main__':
    main()
