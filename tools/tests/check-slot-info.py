#!/usr/bin/env python3
"""Exercise slot saves over HTTP and WebSocket against the isolated fake."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'app'), str(ROOT / 'tools/fakemoon')]
import moon
import fakemoon


class TestMoon(moon.Moon):
    # Use the actual command and subscription workers. No catalogue or disk I/O.
    def _refresh_loop(self):
        pass

    def _meta_loop(self):
        pass


def wait_for(check):
    deadline = time.monotonic() + 5
    while not check():
        assert time.monotonic() < deadline, 'Timed out waiting for fixture state'
        time.sleep(.01)


def run(work):
    config_path = work / 'config.json'
    post_log = work / 'posts.log'
    fakemoon.CONFIG, fakemoon.POST_LOG = str(config_path), str(post_log)
    fakemoon.REAL = ''  # The fake has no upstream.
    moon.SLOT_INFO_READBACK = 1.2
    reads = []

    def configure(**config):
        staged = work / 'config.next'
        staged.write_text(json.dumps(dict(slot_info=True, **config)))
        staged.replace(config_path)

    def posts():
        return [line.split(' ', 2)[2] for line in post_log.read_text().splitlines()] if post_log.exists() else []

    class TraceHandler(fakemoon.H):
        def send(self, code, response):
            if self.command == 'GET' and self.path.startswith('/printer/objects/query?') and 'filament_hub=' in self.path:
                reads.append((self.path, response['result']['status']))
            super().send(code, response)

    configure(post_delay_ms=300)
    with fakemoon.ThreadingHTTPServer(('127.0.0.1', 0), TraceHandler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            moon.BASE = 'http://127.0.0.1:%d' % server.server_port
            client = TestMoon()
            client.set_view('filament')
            wait_for(lambda: client.slot_info_editable(0)[0])
            assert client.slot_info_editable(0) == (True, '')
            assert 'RFID' in client.slot_info_editable(1)[1]
            assert 'Load a spool' in client.slot_info_editable(3)[1]

            first = client.set_slot_info(0, (254, 209, 65), 'PETG')
            assert not first.finished
            assert client.set_slot_info(0, (1, 2, 3), 'PLA') is first
            assert client.state['mmu']['gate_material'][0] == 'PLA'
            wait_for(lambda: first.finished)
            assert not first.failed and first.error is None
            wait_for(lambda: client.state['mmu']['gate_material'][0] == 'PETG')
            assert moon.parse_hex(client.state['mmu']['gate_color'][0]) == 0xfed141
            assert posts() == [moon.SLOT_INFO_PATH + ' {"id":0,"index":0,"color":{"R":254,"G":209,"B":65},"type":"PETG"}']
            path, status = reads[-1]
            physical = status['filament_hub']['filament_hubs'][0]['slots'][0]
            assert (physical['color'], physical['type'], status['mmu']['gate_color'][0],
                    status['mmu']['gate_material'][0]) == ([254, 209, 65], 'PETG', 'fed141ff', 'PETG')
            print('POST ' + posts()[0])
            print('GET ' + path)
            print(json.dumps({'slot': physical, 'gate_color': status['mmu']['gate_color'],
                              'gate_material': status['mmu']['gate_material']}, separators=(',', ':')))

            # A new subscription snapshot and HTTP query both rebuild from the
            # fake firmware values after the original command has finished.
            client.set_view('home')
            wait_for(lambda: 'filament_hub' not in client.state)
            client.set_view('filament')
            wait_for(lambda: client.slot_info_editable(0)[0])
            assert client.state['mmu']['gate_material'][0] == 'PETG'
            same = client.set_slot_info(0, (254, 209, 65), 'PETG')
            wait_for(lambda: same.finished)
            assert not same.failed and len(posts()) == 1

            def expect_block(slot, reason, rgb=(0, 0, 0), material='PLA'):
                before = len(posts())
                command = client.set_slot_info(slot, rgb, material)
                wait_for(lambda: command.finished)
                assert command.failed and reason in command.error, command.error
                assert len(posts()) == before

            expect_block(1, 'RFID')
            expect_block(3, 'Load a spool')
            expect_block(4, 'Choose a slot')
            expect_block(False, 'Choose a slot')
            expect_block(0, 'valid filament colour', rgb=(True, 1, 2))
            expect_block(0, 'valid filament colour', rgb=(-1, 1, 256))
            expect_block(0, 'known filament material', material='PLA\nM104 S200')
            for override, reason in (
                ({'print_stats': {'state': 'printing'}}, 'Finish the print'),
                ({'print_stats': {'state': 'paused'}}, 'Finish the print'),
                ({'mmu': {'action': 'Loading'}}, 'finish moving'),
                ({'mmu': {'action': 'Unloading'}}, 'finish moving'),
                ({'filament_hub': {'filament_hubs': [
                    {'id': 0, 'status': 'ready', 'dryer_status': {'status': 'drying'},
                     'slots': [physical]}]}}, 'Stop the dryer'),
                ({'filament_hub': {'filament_hubs': None}}, 'report this spool'),
            ):
                configure(status=override)
                wait_for(lambda: reason in client.slot_info_editable(0)[1])
                expect_block(0, reason)

            configure()
            wait_for(lambda: client.slot_info_editable(0)[0])
            # Keep the subscribed snapshot idle while the fresh HTTP guard sees
            # the printer change state just before the command is dispatched.
            configure(ws_stall=True, status={'print_stats': {'state': 'printing'}})
            assert client.slot_info_editable(0)[0]
            expect_block(0, 'Finish the print')
            configure()
            wait_for(lambda: client.slot_info_editable(0)[0])
            with client._ace_motion_lock:
                expect_block(0, 'finish moving')

            configure(slot_info_ignore=True)
            ignored = client.set_slot_info(0, (1, 2, 3), 'PLA')
            wait_for(lambda: ignored.finished)
            assert ignored.failed and 'did not confirm' in ignored.error
            assert len(posts()) == 2  # Acknowledgement only, no automatic retry.
            assert client.state['mmu']['gate_material'][0] == 'PETG'

            # A current physical slot read is insufficient if the app-facing
            # MMU still reports the old values.
            old_mmu = {key: client.state['mmu'][key] for key in ('gate_color', 'gate_material')}
            configure(status={'mmu': old_mmu})
            unmatched = client.set_slot_info(0, (0, 0, 0), 'PLA')
            wait_for(lambda: unmatched.finished)
            assert unmatched.failed and 'did not confirm' in unmatched.error
            assert len(posts()) == 3
            configure()
            wait_for(lambda: client.state['mmu']['gate_material'][0] == 'PLA')
            black = client.set_slot_info(2, (0, 0, 0), 'PLA')
            wait_for(lambda: black.finished)
            assert not black.failed
            wait_for(lambda: moon.parse_hex(client.state['mmu']['gate_color'][2]) == 0)
            assert len(posts()) == 4
            print('PASS slot save, refreshed status, dedupe, guards, ignored write, mismatched readback and black')
        finally:
            server.shutdown()
            worker.join()


if __name__ == '__main__':
    with TemporaryDirectory(prefix='kobra-slot-info-') as tmp:
        run(Path(tmp))
