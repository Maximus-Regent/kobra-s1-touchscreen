"""Exercise the KMS snapshot's Moon client against the panel fixture on the host."""

from http.server import HTTPServer
import importlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time


root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / 'perf-lab'))
from fixture import NAMES, prepare


def await_value(test):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        value = test()
        if value:
            return value
        time.sleep(.05)
    raise AssertionError('The fake status, file list or metadata did not arrive')


with TemporaryDirectory() as path:
    previous = Path.cwd()
    os.chdir(path)
    try:
        prepare(path)
        Path('phase').write_text('standby')
        handler = importlib.import_module('panel-fixture').Handler
        with HTTPServer(('127.0.0.1', 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                os.environ['KOBRA_MOONRAKER'] = f'http://127.0.0.1:{server.server_port}'
                sys.path.insert(0, str(root / 'integ-candidate'))
                import moon

                moon.GCODES = str(Path('gcodes').resolve())
                moon.Moon._poll_net = lambda _: None
                client = moon.Moon()
                await_value(lambda: client.state.get('online') and len(client.files) == 12)
                meta = await_value(lambda: client.meta(NAMES[0]))
                assert all(Path(src).is_file() for src, *_ in meta['thumbnail_variants'])
                for phase in ('printing', 'paused', 'complete', 'error'):
                    Path('phase').write_text(phase)
                    await_value(lambda: client.state.get('print_stats', {}).get('state') == phase)
                assert not Path('fake-posts.log').exists()
            finally:
                server.shutdown()
    finally:
        os.chdir(previous)
print('KMS app client received all 12 files, thumbnail paths and four fake print states over loopback')
