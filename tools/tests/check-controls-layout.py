#!/usr/bin/env python3
"""Drive Controls on host LVGL and compare its outgoing Moonraker command requests."""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
from urllib.parse import parse_qs

from screens_layout import intersect


SUPPORT = spec_from_file_location('command_feedback', Path(__file__).with_name('check-command-feedback.py'))
fixture = module_from_spec(SUPPORT)
SUPPORT.loader.exec_module(fixture)
GCODE = '/printer/gcode/script'


def rect(r, obj, *, click=False):
    area = r.lv.area()
    (obj.get_click_area if click else obj.get_coords)(area)
    a = area._pointer[0]
    return a.x1, a.y1, a.x2 + 1, a.y2 + 1


def descendants(obj):
    yield obj
    for i in range(obj.get_child_count()):
        yield from descendants(obj.get_child(i))


def tabs(r, baseline):
    r.app.scr.update_layout()
    result = {}
    for label in r.texts(r.app.scr):
        name = label.get_text()
        if name in ('Temperature', 'Move'):
            face = label.get_parent()
            parent = face.get_parent()
            result[name] = {'face': rect(r, face), 'hit': intersect(rect(r, face, click=True), rect(r, parent))}
    if not baseline:
        assert result == {
            'Temperature': {'face': (124, 76, 296, 116), 'hit': (120, 64, 296, 128)},
            'Move': {'face': (296, 76, 468, 116), 'hit': (296, 64, 472, 128)},
        }, result
        # Exercise both sides of the seam, the new corners and the outer edges on real pointer input.
        for x, y, key in ((296, 64, 'move'), (295, 127, 'heat'), (471, 127, 'move'), (120, 64, 'heat'),
                          (472, 96, 'heat'), (296, 63, 'heat'), (296, 128, 'heat')):
            r.touch(x, y)
            r.run_for(.10)
            assert r.app.ctl_tab == key, (x, y, r.app.ctl_tab, key)
    return result


def move_tiles(r):
    r.app.scr.update_layout()
    home = next(label for label in r.texts(r.app.scr) if label.get_text() == 'Home all')
    region = home.get_parent().get_parent().get_parent()
    return {rect(r, obj): obj for obj in (region.get_child(i) for i in range(region.get_child_count()))
            if getattr(obj, 'title', None) is not None}


def touch_tile(r, rect):
    x0, y0, x1, y1 = rect
    r.touch((x0 + x1) // 2, (y0 + y1) // 2)


def replay(r, baseline):
    app = r.app
    app.nav('controls')
    r.wait(lambda: 'Nozzle' in r.labels())
    tab_tree = tabs(r, baseline)
    r.tap('Move')
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    idle = sorted(move_tiles(r), key=lambda box: (box[1], box[0]))
    assert len(idle) == 14

    r.configure({'toolhead': {'homed_axes': 'xy'}}, post_delay_ms=0)
    r.wait(lambda: (('Homed: XY' if baseline else "Z isn't homed") in r.labels()))
    if not baseline:
        assert 'Tap Home all' in r.labels() and 'Steps in mm' in r.labels()
        assert set(move_tiles(r)) == set(idle)
        for axes, title in (('x', "Y and Z aren't homed"), ('yz', "X isn't homed"), ('', 'Not homed'),
                            ('xy', "Z isn't homed")):
            r.configure({'toolhead': {'homed_axes': axes}})
            r.wait(lambda: title in r.labels())
            assert 'Tap Home all' in r.labels() and 'Steps in mm' in r.labels()
    for bounds in idle[-4:]:
        touch_tile(r, bounds)
        r.run_for(.15)
    assert not r.posts()

    # Same idle touches and byte-for-byte request capture on baseline and candidate.
    r.configure({'toolhead': {'homed_axes': 'xyz'}})
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    scripts = [['G28'], ['M84']]
    scripts.extend(['G91', f'G1 {axis}{step} F{feed}', 'G90'] for axis, feed in (('X', 6000), ('Y', 6000), ('Z', 600))
                   for step in (-10, -1, 1, 10))
    for bounds, expected in zip(idle, scripts):
        previous = len(r.posts())
        touch_tile(r, bounds)
        r.wait(lambda: len(r.posts()) == previous + len(expected))
        r.wait(lambda: not app.moon.command('motors_off') and not app.moon.busy.get('move')
               and 'Moving…' not in r.labels())
        assert app.homed() == 'xyz'
        actual = [(post.path, parse_qs(post.query)) for post in r.posts()[previous:]]
        assert actual == [(GCODE, {'script': [script]}) for script in expected], actual

    requests = len(r.posts())
    original_send = app.moon.send
    attempted = []

    def send(*args, **kwargs):
        attempted.append((args, kwargs))
        return original_send(*args, **kwargs)

    app.moon.send = send
    locked_title = 'Move controls are locked' if baseline else 'Locked during print'
    states = {}
    for state in ('printing', 'paused'):
        r.configure({'print_stats': {'state': state, 'filename': fixture.FILENAME}})
        r.wait(lambda: app.pstate() == state)
        if app.view != ('browse', 'controls'):
            app.browse = True
            app.nav('controls')
        r.wait(lambda: locked_title in r.labels())
        evidence = []
        if not baseline:
            tiles = move_tiles(r)
            assert set(tiles) == set(idle)
            for bounds in idle:
                obj = tiles[bounds]
                nodes = list(descendants(obj))
                events = sum(node.get_event_count() for node in nodes)
                clickable = any(node.has_flag(r.lv.OBJ_FLAG.CLICKABLE) for node in nodes)
                assert obj._base_fill[0] == r.main.DIM and not events and not clickable, obj.title.get_text()
                evidence.append({'label': obj.title.get_text(), 'rect': bounds, 'nodes': len(nodes),
                                 'events': events, 'clickable': clickable})
        for bounds in idle:
            touch_tile(r, bounds)
            r.run_for(.10)
        assert not attempted and len(r.posts()) == requests, (attempted, r.posts()[requests:])
        states[state] = {'tiles': evidence, 'taps': len(idle), 'send_calls': len(attempted),
                         'command_requests': len(r.posts()) - requests}
    return {'tabs': tab_tree, 'locked': states}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=fixture.ROOT / 'app')
    parser.add_argument('--baseline', action='store_true', help='capture traces with the pre-fix Controls layout')
    parser.add_argument('--output', type=Path, help='save the LVGL tree measurements and command requests')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='controls-layout-') as tmp:
        r = fixture.Replay(Path(tmp), args.app.resolve(), None)
        try:
            tree = replay(r, args.baseline)
            requests = b''.join(line.split(b' ', 1)[1] + b'\n' for line in r.log.read_bytes().splitlines())
            if args.output:
                args.output.mkdir(parents=True, exist_ok=True)
                (args.output / 'tree.json').write_text(json.dumps(tree, ensure_ascii=False, indent=2) + '\n')
                (args.output / 'commands.txt').write_bytes(requests)
            assert 'Traceback (most recent call last)' not in r.app_log.read_text()
        finally:
            r.close()
    print(f'PASS: {len(requests.splitlines())} active command requests and 28 locked taps with zero commands')


if __name__ == '__main__':
    main()
