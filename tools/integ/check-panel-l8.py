"""Exercise the staged panel fixture and correctness plan without hardware."""
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
from urllib.request import ProxyHandler, build_opener
import json


stage = (Path(sys.argv[1]) if len(sys.argv) > 1 else
         Path((Path(__file__).parent / 'evidence/panel-l8/STAGE').read_text().strip()))
sys.path.insert(0, str(stage.resolve() / 'tools'))
import exercise
import panel_l8 as runner
import panel_l8_fixture as fixture
from moonwire import WebSocket


assert runner.arm_plan(10, 10, 0, 'l8-kms') == [
    ('A1', 'ready', 10, True), ('B1', 'l8', 10, True), ('C1', 'l8-kms', 0, True),
    ('B2', 'l8', 10, False), ('C2', 'l8-kms', 0, False), ('A2', 'ready', 10, False)]

with TemporaryDirectory() as directory:
    os.chdir(directory)
    fixture.CONFIG = Path(directory) / 'fake.json'
    config = dict(status=exercise.STATUS, metrics=True)
    runner.config(fixture.CONFIG, config)
    with ThreadingHTTPServer(('127.0.0.1', 0), fixture.Handler) as server:
        running = threading.Thread(target=server.serve_forever, daemon=True)
        running.start()
        base = f'http://127.0.0.1:{server.server_port}'
        http = build_opener(ProxyHandler({}))
        with http.open(base + '/server/files/list', timeout=2) as response:
            assert len(json.load(response)['result']) == 12
        with http.open(base + '/server/files/metadata?filename=Panel%20plate%2000.gcode', timeout=2) as response:
            assert json.load(response)['result']['thumbnails'][0]['relative_path'] == 'plate-00.png'
        with http.open(base + '/printer/objects/query?print_stats=state', timeout=2) as response:
            assert json.load(response)['result']['status'] == {'print_stats': {'state': 'standby'}}
        ws = WebSocket.connect(base)
        try:
            ws.send_json(dict(id=1, method='printer.objects.subscribe', params={'objects': {'print_stats': ['state']}}))
            assert json.loads(ws.receive(2)[1])['result']['status']['print_stats']['state'] == 'standby'
            config['fixture'] = True
            config['status']['print_stats']['state'] = 'printing'
            runner.config(fixture.CONFIG, config)
            notices = [json.loads(ws.receive(3)[1]) for _ in range(2)]
            assert {notice['method'] for notice in notices} == {'notify_filelist_changed', 'notify_status_update'}
        finally:
            ws.close()
            server.shutdown()

    checks = []
    exercise.expect = lambda name, *_args, **_kwargs: checks.append(name)
    exercise.tap = exercise.overlay = exercise.mark = exercise.shot = lambda *args, **kwargs: None
    exercise.time.sleep = lambda _: None

    class Touch:
        def frame(self, *_):
            pass

    Path('fake-posts.log').write_text('POST /printer/print/pause\nPOST /printer/print/resume\n'
                                     'POST /machine/device_power/device\n')
    exercise.run(Touch())
    assert len(checks) == 65, len(checks)

print('Three interleaved arms, six warm files per page, 65 assertion steps, HTTP and websocket fixture passed')
