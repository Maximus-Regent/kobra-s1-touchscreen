#!/usr/bin/env python3
"""Exercise Tune with seeded delays and lost replies against the isolated printer."""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from random import Random
import tempfile
from threading import Event
from time import monotonic


spec = spec_from_file_location('command_feedback', Path(__file__).with_name('check-command-feedback.py'))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
GCODE = '/printer/gcode/script'
SPEEDS = (50, 75, 100, 125, 150)


def check(r, *, wire_only=False):
    app, moon = r.app, r.app.moon
    rng = Random(11)
    plans = [('lost', 'ok'), ('ok', 'reject'), ('ok', 'lost'),
             ('ok', 'ok'), ('lost', 'reject'), ('reject', 'ok')]
    r.configure({'print_stats': {'state': 'printing', 'filename': fixture.FILENAME}})
    r.wait(lambda: 'Tune' in r.labels())
    trace = []
    expected = []

    def speed(percent):
        r.configure({'gcode_move': {'speed_factor': percent / 100}})
        r.wait(lambda: moon.state.get('gcode_move', {}).get('speed_factor') == percent / 100)

    def open_tune():
        r.tap('Tune')
        r.wait(lambda: app.overlay is not None)
        r.run_for(.25)

    def show(*labels):
        if not wire_only:
            r.wait(lambda: set(labels).issubset(r.labels(app.overlay)))

    def close_tune():
        r.tap('Close', root=app.overlay)
        r.wait(lambda: app.overlay is None)

    def select(percent):
        expected.append(f'{GCODE}?script=M220%20S{percent}')
        released = r.tap('%d%%' % percent, root=app.overlay)
        r.wait(lambda: app.overlay is None and moon.command(('speed', percent)) is not None)
        return released, moon.command(('speed', percent))

    for index, outcomes in enumerate(plans):
        first, latest = (50, 150) if index == 0 else rng.sample(SPEEDS, 2)
        delays = [rng.randint(20, 120) for _ in outcomes]
        entered = [Event(), Event()]
        replies = [Event(), Event()]
        request = r.moon._req
        start = len(trace)

        def held_reply(url, method='GET', *args, **kwargs):
            if url != GCODE or method != 'POST':
                return request(url, method, *args, **kwargs)
            slot = len(trace) - start
            assert slot < 2, 'Unexpected extra Tune POST'
            trace.append({'at': monotonic(), 'method': method, 'path': url, 'params': args[0],
                          'timeout': kwargs['timeout']})
            try:
                return request(url, method, *args, **kwargs)
            finally:
                entered[slot].set()
                replies[slot].wait(10)

        def reply_plan(slot):
            outcome = outcomes[slot]
            r.configure(post_delay_ms=delays[slot], post_disconnect=outcome == 'lost',
                        post_error='Fixture rejected speed' if outcome == 'reject' else None)

        r.moon._req = held_reply
        try:
            speed(95)
            reply_plan(0)
            open_tune()
            first_release, older = select(first)
            r.wait(entered[0].is_set)
            open_tune()
            show('Current 95%', 'Setting %d%%…' % first)
            # The busy preset still ignores a repeat tap.
            r.tap('%d%%' % first, root=app.overlay)
            r.run_for(.12)
            assert app.overlay is not None and moon.command(('speed', first)) is older
            latest_release, newer = select(latest)
            assert len(trace) == start + 1, 'A newer speed bypassed the FIFO'
            show('%d%%…' % latest)
            open_tune()
            show('Current 95%', 'Setting %d%%…' % latest)
            reply_plan(1)
            replies[0].set()
            r.wait(entered[1].is_set)
            assert older.finished and older.failed == (outcomes[0] != 'ok')
            # Older telemetry can report the actual speed while the new request is pending.
            if outcomes[0] != 'reject':
                speed(first)
            confirmed = first if outcomes[0] != 'reject' else 95
            show('Current %d%%' % confirmed, 'Setting %d%%…' % latest)
            replies[1].set()
            r.wait(lambda: newer.finished)
            assert newer.failed == (outcomes[1] != 'ok')
            if newer.failed:
                show('Current %d%%' % confirmed, 'Couldn’t set %d%%' % latest)
                close_tune()
                show('Set failed')
                open_tune()
                show('Current %d%%' % confirmed, 'Couldn’t set %d%%' % latest)
                if outcomes[1] == 'lost':
                    speed(latest)
                    show('Current %d%%' % latest)
                    if not wire_only:
                        assert 'Couldn’t set %d%%' % latest not in r.labels(app.overlay)
            else:
                show('Current %d%%' % confirmed, 'Sent %d%% · waiting for printer' % latest)
                speed(latest)
                show('Current %d%%' % latest)
                if not wire_only:
                    assert 'Sent %d%% · waiting for printer' % latest not in r.labels(app.overlay)
            close_tune()
            r.app.dismiss_toast()
            trace[start]['release_ms'] = round((trace[start]['at'] - first_release) * 1000, 1)
            trace[start + 1]['release_ms'] = round((trace[start + 1]['at'] - latest_release) * 1000, 1)
        finally:
            for reply in replies:
                reply.set()
            r.moon._req = request
    assert [p.geturl() for p in r.posts()] == expected
    print('PASS seed 11: 6 request pairs, 12 FIFO POSTs, delayed, lost and rejected replies')
    return trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=fixture.ROOT / 'app')
    parser.add_argument('--wire-output', type=Path, help='save the request envelopes and release-to-POST times')
    parser.add_argument('--wire-only', action='store_true', help='run the same input sequence on an older app')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='tune-feedback-') as tmp:
        r = fixture.Replay(Path(tmp), args.app.resolve(), None)
        try:
            trace = check(r, wire_only=args.wire_only)
            if args.wire_output:
                args.wire_output.mkdir(parents=True, exist_ok=True)
                log = r.log.read_text().splitlines()
                (args.wire_output / 'posts.log').write_text(''.join(line.split(' ', 1)[1] + '\n' for line in log))
                (args.wire_output / 'trace.json').write_text(json.dumps(trace, indent=2) + '\n')
        finally:
            r.close()
        assert 'Traceback (most recent call last)' not in r.app_log.read_text()


if __name__ == '__main__':
    main()
