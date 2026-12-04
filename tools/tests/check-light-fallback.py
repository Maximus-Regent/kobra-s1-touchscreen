#!/usr/bin/env python3
"""Replay the failed lamp reconciliation from PR #70's probe, seed 1."""

import argparse
from pathlib import Path
import socket
import sys
import threading
import time


def check(app):
    sys.path.insert(0, str(app.resolve()))
    import moon

    # Leave the command and refresh workers intact, with no printer connection.
    moon.Moon._subscribe = lambda self: None
    moon.Moon._read_net = lambda self: None
    moon.Moon._meta_loop = lambda self: None
    first_read = threading.Event()
    release_read = threading.Event()
    posts, reads = [], []

    def request(path, method='GET', params=None, timeout=6):
        if path == '/machine/device_power/device' and method == 'POST':
            action = params['action']
            posts.append(action)
            if action == 'off':
                raise moon.MoonError('rejected')
            return {'result': {'chamber_light': 'on'}}
        assert path == '/machine/device_power/devices' and method == 'GET', (method, path)
        reads.append(path)
        if first_read.is_set():
            raise socket.timeout('timed out')
        # Seed 1's first GET returns after the second tap. Gate it explicitly
        # so the test exercises that ordering at any host speed.
        first_read.set()
        assert release_read.wait(5)
        return {'result': {'devices': [{'device': 'chamber_light', 'status': 'on'}]}}

    moon._req = request
    client = moon.Moon()
    client._set_light(False)
    client.send('light', what='Light')
    try:
        assert first_read.wait(5)
        client.send('light', what='Light')
    finally:
        release_read.set()

    deadline = time.monotonic() + 5
    while len(reads) < 2 or client.command('light') is not None or client._light_preview is not None:
        assert time.monotonic() < deadline, (posts, reads)
        time.sleep(.005)

    assert posts == ['on', 'off'] and len(reads) == 2, (posts, reads)
    assert client.notice and client.notice[5] == 'Light failed'
    assert client.light_status(time.monotonic()) == (True, False), 'lost readback hid the acknowledged On state'
    print('PASS seed 1: acknowledged On survives a rejected Off and a lost readback')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=Path(__file__).resolve().parents[2] / 'app')
    check(parser.parse_args().app)
