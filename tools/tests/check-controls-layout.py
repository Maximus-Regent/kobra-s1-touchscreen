#!/usr/bin/env python3
"""Drive Controls on host LVGL and compare its outgoing Moonraker command requests."""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
from urllib.parse import parse_qs
from unittest.mock import patch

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


def tabs(r):
    r.app.scr.update_layout()
    result = {}
    for label in r.texts(r.app.scr):
        name = label.get_text()
        if name in ('Temperature', 'Move'):
            face = label.get_parent()
            parent = face.get_parent()
            result[name] = {'face': rect(r, face), 'hit': intersect(rect(r, face, click=True), rect(r, parent))}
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
    home = next((label for label in r.texts(r.app.scr) if label.get_text() == 'Home all'), None)
    if home is None:
        return {}
    region = home.get_parent().get_parent().get_parent()
    return {rect(r, obj): obj for obj in (region.get_child(i) for i in range(region.get_child_count()))
            if getattr(obj, 'title', None) is not None}


def touch_tile(r, rect):
    x0, y0, x1, y1 = rect
    r.touch((x0 + x1) // 2, (y0 + y1) // 2)


def check_tiles(r, bounds, *, locked):
    tiles = move_tiles(r)
    assert set(tiles) == set(bounds)
    evidence = []
    for box in bounds:
        obj = tiles[box]
        nodes = list(descendants(obj))
        label = obj.title.get_text()
        events = sum(node.get_event_count() for node in nodes)
        clickable = obj.has_flag(r.lv.OBJ_FLAG.CLICKABLE)
        assert not any(node.has_flag(r.lv.OBJ_FLAG.CLICKABLE) for node in nodes[1:]), label
        # One click and five press-feedback/lifecycle handlers on an enabled tile.
        assert events == (0 if locked else 6) and clickable == (not locked), (label, events, clickable)
        if locked:
            assert obj._base_fill[0] == r.main.DIM, label
        evidence.append({'label': label, 'rect': box, 'nodes': len(nodes),
                         'events': events, 'clickable': clickable})
    return evidence


def jog_through_ack(r, bounds, next_bounds):
    tiles = move_tiles(r)
    jog = tiles[bounds]
    next_jog = tiles[next_bounds]
    callbacks = tuple(jog.get_event_dsc(i).get_cb() for i in range(jog.get_event_count()))
    assert len(callbacks) == 6 and len(set(callbacks)) == 4
    assert callbacks == tuple(next_jog.get_event_dsc(i).get_cb() for i in range(next_jog.get_event_count()))
    before = len(r.posts())
    with fixture.hold_post_reply(r, GCODE) as held:
        touch_tile(r, bounds)
        r.wait(lambda: held.is_set() and 'Moving…' in r.labels())
        assert move_tiles(r) == tiles
        assert r.labels(jog) == ('−10', 'Moving…')
        # The first press adds one motion cleanup handler.
        assert jog.get_event_count() == len(callbacks) + 1
        x0, y0, x1, y1 = bounds
        r.pointer[:] = [(x0 + x1) // 2, (y0 + y1) // 2, True]
        r.wait(lambda: r.main.CONTACT_PRESS is jog)
    r.wait(lambda: not r.app.moon.busy.get('jog'))
    # Force this refresh before lift. The normal update loop defers work while held.
    assert r.app.refresh_parts()
    assert r.main.CONTACT_PRESS is None
    assert move_tiles(r) == tiles
    assert r.labels(jog) == ('−10',)
    assert jog.get_event_count() == len(callbacks) + 1
    notice = r.app.moon.notice
    r.pointer[2] = False
    r.run_for(.15)
    assert r.app.moon.notice is notice
    assert len(r.posts()) == before + 3 and r.app.moon._jobs.empty()


def homing_round_trip(r, bounds, idle_tiles, baseline):
    before = len(r.posts())
    with fixture.hold_post_reply(r, GCODE) as held:
        touch_tile(r, bounds[0])
        r.wait(lambda: held.is_set() and 'Homing…' in r.labels())
        if baseline:
            assert not move_tiles(r)
            tiles = []
        else:
            assert 'Wait before jogging' in r.labels()
            tiles = check_tiles(r, bounds, locked=True)
        r.run_for(.2)
        r.shot('move-homing')
        for box in bounds:
            touch_tile(r, box)
            r.run_for(.10)
        assert len(r.posts()) == before + 1
    r.wait(lambda: not r.app.moon.busy.get('move') and 'Homed: XYZ' in r.labels())
    assert check_tiles(r, bounds, locked=False) == idle_tiles
    return {'tiles': tiles, 'locked_taps': len(bounds), 'extra_requests': 0}


def heat_steppers(r, baseline):
    app = r.app
    r.configure(post_delay_ms=0)
    measured = {}
    for heater, y, prefix, start, minimum in (
        ('extruder', 136, 'M104', 200, 170), ('heater_bed', 312, 'M140', 55, 40),
    ):
        minus = (344, y, 416, y + 72)
        plus = (712, y, 784, y + 72)

        def tile():
            app.scr.update_layout()
            return next(obj for obj in descendants(app.scr)
                        if getattr(obj, 'title', None) is not None and rect(r, obj) == minus)

        def clickable():
            return tile().has_flag(r.lv.OBJ_FLAG.CLICKABLE)

        before = len(r.posts())
        assert clickable() == baseline
        off = tile()
        if not baseline:
            assert off._base_fill[0] == r.main.DIM
            assert off.get_event_count() == 0
        r.shot(heater + '-off-rest')
        touch_tile(r, minus)
        r.shot(heater + '-off-pressed')
        r.run_for(.16)
        assert len(r.posts()) == before

        with fixture.hold_post_reply(r, GCODE) as held:
            touch_tile(r, plus)
            r.wait(lambda: held.is_set() and clickable())
            assert app.heater(heater)[1] == 0
            assert app.requested_target(heater, 0) == start
        r.wait(lambda: app.moon.command(('temperature', heater)) is None)
        r.configure({heater: {'target': minimum}})
        r.wait(lambda: app.heater(heater)[1] == minimum and app.requested_target(heater, minimum) == minimum)
        assert clickable()

        with fixture.hold_post_reply(r, GCODE) as held:
            touch_tile(r, minus)
            r.wait(lambda: held.is_set() and tile().title.get_text() == '…')
            assert app.heater(heater)[1] == minimum
            assert app.requested_target(heater, minimum) == 0
            assert clickable() == baseline
            if not baseline:
                assert tile().get_event_count() == 0
            touch_tile(r, minus)
            r.run_for(.15)
            assert len(r.posts()) == before + 2
            if heater == 'extruder':
                r.configure({heater: {'target': 0}})
                r.wait(lambda: app.heater(heater)[1] == 0)
        if heater == 'heater_bed':
            # The accepted reply does not confirm the target. After the local
            # estimate expires, the same bounds must become actionable again.
            r.wait(lambda: app.moon.command(('temperature', heater)) is None and clickable(), timeout=6)
            r.configure({heater: {'target': 0}})
        r.wait(lambda: app.heater(heater)[1] == 0 and clickable() == baseline
               and tile().title.get_text() == '−')
        actual = [(post.path, parse_qs(post.query)) for post in r.posts()[before:]]
        assert actual == [(GCODE, {'script': [f'{prefix} S{value}']}) for value in (start, 0)], actual
        measured[heater] = {'rect': minus, 'off_clickable': baseline, 'off_requests': 0, 'active_requests': len(actual)}
    return measured


def replay(r, baseline):
    app = r.app
    app.nav('controls')
    r.wait(lambda: 'Nozzle' in r.labels())
    tab_tree = tabs(r)
    thermal = heat_steppers(r, baseline)
    r.tap('Move')
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    idle = sorted(move_tiles(r), key=lambda box: (box[1], box[0]))
    assert len(idle) == 14
    idle_tiles = check_tiles(r, idle, locked=False)
    r.shot('move-idle')

    for axes, title in (('x', 'Y and Z aren’t homed'), ('yz', 'X isn’t homed'), ('', 'Not homed'),
                        ('xy', 'Z isn’t homed')):
        r.configure({'toolhead': {'homed_axes': axes}})
        r.wait(lambda: title in r.labels())
        assert 'Tap Home all' in r.labels() and 'Steps in mm' in r.labels()
        assert set(move_tiles(r)) == set(idle)
    r.shot('move-partial')
    previous = len(r.posts())
    for bounds in idle[-4:]:
        touch_tile(r, bounds)
        r.run_for(.15)
    assert len(r.posts()) == previous

    # Same idle touches and byte-for-byte request capture on baseline and candidate.
    r.configure({'toolhead': {'homed_axes': 'xyz'}})
    r.wait(lambda: 'Homed: XYZ' in r.labels())
    scripts = [['G28'], ['M84']]
    scripts.extend(['G91', f'G1 {axis}{step} F{feed}', 'G90'] for axis, feed in (('X', 6000), ('Y', 6000), ('Z', 600))
                   for step in (-10, -1, 1, 10))
    for bounds, expected in zip(idle, scripts):
        previous = len(r.posts())
        if expected == ['G28']:
            homing = homing_round_trip(r, idle, idle_tiles, baseline)
        elif expected == ['G91', 'G1 X-10 F6000', 'G90']:
            jog_through_ack(r, bounds, idle[3])
        else:
            touch_tile(r, bounds)
        r.wait(lambda: len(r.posts()) == previous + len(expected))
        r.wait(lambda: not app.moon.command('motors_off') and not app.moon.busy.get('move')
               and 'Motors off' in r.labels() and 'Moving…' not in r.labels())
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

    def tap_locked():
        for bounds in idle:
            touch_tile(r, bounds)
            r.run_for(.10)
        assert not attempted and len(r.posts()) == requests, (attempted, r.posts()[requests:])

    states = {}
    for state in ('printing', 'paused'):
        r.configure({'print_stats': {'state': state, 'filename': fixture.FILENAME}})
        r.wait(lambda: app.pstate() == state)
        if state == 'printing':
            # The worker publishes telemetry before the UI handles the new print.
            # Let the automatic navigation finish before returning to Controls.
            r.wait(lambda: app.view == ('print', 'print'))
            app.browse = True
            app.nav('controls')
        r.wait(lambda: app.view == ('browse', 'controls') and 'Locked during print' in r.labels())
        evidence = check_tiles(r, idle, locked=True)
        tap_locked()
        states[state] = {'tiles': evidence, 'taps': len(idle), 'send_calls': len(attempted),
                         'command_requests': len(r.posts()) - requests}
        # A real print end navigates away. Refresh the retained Controls
        # region in place to exercise re-registering and removing handlers.
        controls = app.current
        with patch.object(app, 'printing', return_value=False):
            assert app.refresh_parts() and app.current is controls
            unlocked = check_tiles(r, idle, locked=False)
            assert unlocked == idle_tiles
        assert app.refresh_parts() and app.current is controls
        relocked = check_tiles(r, idle, locked=True)
        assert relocked == evidence
        tap_locked()
        states[state].update(unlocked=unlocked, relocked=relocked, taps=2 * len(idle))
    return {'tabs': tab_tree, 'heat': thermal, 'homing': homing, 'locked': states}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=fixture.ROOT / 'app')
    parser.add_argument('--baseline', action='store_true', help='replay before the homing and heater Off fixes')
    parser.add_argument('--output', type=Path, help='save captures, LVGL measurements and command requests')
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='controls-layout-') as tmp:
        r = fixture.Replay(Path(tmp), args.app.resolve(), args.output)
        try:
            tree = replay(r, args.baseline)
            requests = b''.join(line.split(b' ', 1)[1] + b'\n' for line in r.log.read_bytes().splitlines())
            if args.output:
                (args.output / 'tree.json').write_text(json.dumps(tree, ensure_ascii=False, indent=2) + '\n',
                                                       encoding='utf-8')
                (args.output / 'commands.txt').write_bytes(requests)
            assert 'Traceback (most recent call last)' not in r.app_log.read_text()
        finally:
            r.close()
    locked_taps = tree['homing']['locked_taps'] + sum(state['taps'] for state in tree['locked'].values())
    print(f'PASS: {len(requests.splitlines())} active command requests and {locked_taps} locked taps with zero commands')


if __name__ == '__main__':
    main()
