"""Check the Files notification bridge in Moonclient's merged catalog worker."""
from pathlib import Path
import sys
import tempfile
import threading
import time


track = Path(__file__).resolve().parent
moonclient = track.parent / 'moonclient'
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    sys.path.insert(0, str(moonclient / 'app'))
    import moon

    # Route the socket worker away from network. The real catalog worker still
    # consumes its condition queue and applies each notice.
    moon.Moon._subscribe = lambda self: None
    moon.Moon._read_net = lambda self: None
    moon.GCODES = str(root / 'gcodes')
    calls = []

    def request(path, **_):
        calls.append(path)
        if path == '/server/files/list':
            return {'result': [{'path': 'reconciled.gcode', 'modified': 1, 'size': 88}]}
        if path == '/server/history/list':
            return {'result': {'jobs': []}}
        raise AssertionError(path)

    moon._req = request
    client = moon.Moon()
    client.set_view('files')

    def wait_for(check):
        until = time.monotonic() + 3
        while not check():
            assert time.monotonic() < until
            time.sleep(.01)

    notice = {'root': 'gcodes', 'path': 'new.gcode', 'modified': 1, 'size': 77}
    client._schedule_file_change({'action': 'create_file', 'item': notice})
    wait_for(lambda: bool(client.files))
    assert client.files[0]['path'] == 'new.gcode'
    assert calls == []
    client._schedule_refresh('history')
    wait_for(lambda: bool(calls))
    assert calls == ['/server/history/list']
    client._schedule_file_change({'action': 'move_dir', 'item': notice})
    wait_for(lambda: client.files[0]['path'] == 'reconciled.gcode')
    assert '/server/files/list' in calls

print('Moonclient catalog worker handled deltas and history independently, then reconciled an unsupported notice')
