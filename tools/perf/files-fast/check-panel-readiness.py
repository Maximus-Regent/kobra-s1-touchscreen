"""Run the frozen panel coordinator against a slow host fixture and a fake lock."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.request import urlopen

track = Path(__file__).resolve().parent
sys.path[:0] = [str(track.parent / 'bench'), str(track.parent / 'perf-lab')]
sys.modules['rp'] = SimpleNamespace()
spec = importlib.util.spec_from_file_location('panel_measure', track / 'panel-measure.py')
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    lock = root / 'panel.lock'
    lock.mkdir()
    (lock / 'owner').write_text('files-fast host dry run\n')
    actions = []
    servers = []
    real_server = panel.ThreadingHTTPServer

    def bind_slow(_, handler):
        time.sleep(1.2)
        server = real_server(('127.0.0.1', 0), handler)
        servers.append(server)
        return server

    def command(args, **kwargs):
        assert (lock / 'owner').read_text().startswith('files-fast')
        action = args[-1]
        if action == 'stop':
            server = servers[-1]
            with urlopen(f'http://127.0.0.1:{server.server_port}/server/files/list', timeout=2) as response:
                assert response.status == 200
        actions.append(action)

    panel.ThreadingHTTPServer = bind_slow
    panel.verify_health = lambda *a: 100000
    panel.panel_state.normal = lambda *a: 22
    panel.panel_state.deployed_processes = lambda: ([], [])
    panel.panel_state.check_openers = lambda *a: None
    panel.subprocess.run = command
    panel.run_arm = lambda arm, _: actions.append(arm)
    sys.argv = [__file__, '21']
    panel.main()
    assert actions == ['stop', 'A1', 'B1', 'B2', 'A2', 'start']

    def failed_bind(*_):
        raise OSError('fixture cannot bind')

    actions.clear()
    panel.ThreadingHTTPServer = failed_bind
    try:
        panel.main()
    except OSError:
        assert actions == []
    else:
        raise AssertionError('bad bind proceeded')

    def announce():
        time.sleep(1.2)
        (root / 'app.ready').touch()

    future = threading.Thread(target=announce)
    future.start()
    panel.wait_app(SimpleNamespace(pid=55, poll=lambda: None), root, 21)
    future.join()

print('Slow proxy responded before stop, failed bind left the app alone, and the delayed Home marker was polled')
