"""Round-2 reviewer repros against the author's dry-run fixture. Read-only w.r.t. scratch/deploy."""
import http.server
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading

DEPLOY = Path('/home/z/kobra/scratch/deploy')
STOCK = Path('/home/z/kobra/scratch/perf/stockload/retirement/app')
sys.path.insert(0, str(DEPLOY))
spec = importlib.util.spec_from_file_location('dryrun', DEPLOY / 'dry-run.py')
dr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dr)
import printer_idle  # noqa: E402
spec = importlib.util.spec_from_file_location('reboot_guard', STOCK / 'reboot_guard.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def book(live):
    return live.parent.parent / '.kobra-ui-backups'


def listing(live):
    return sorted(p.name for p in book(live).iterdir())


def build(parent):
    src = parent / 'src'
    dr.make_new(src)
    out = parent / 'pkg'
    dr.call('build-package.sh', src, '--output-dir', out)
    package, = out.glob('*.tar')
    return package


def scenario_rolled_back_snapshot(parent, pkg):
    with dr.fixture(parent, 'rb-snap') as (root, live, env, _):
        dr.call('deploy.sh', pkg, env=env)
        result = dr.call('rollback.sh', env=env)
        journal = json.loads((book(live) / 'journal.json').read_text())
        rb = journal.get('last_rolled_back')
        print('  rollback stdout mentions rolled-back snapshot:',
              'Verified rolled-back snapshot' in result.stdout)
        print('  journal last_rolled_back:', rb)
        print('  backup dir after rollback:', listing(live))
        print('  RESULT: rolled-back dir exists =', bool(rb) and (book(live) / rb['name']).exists())


def scenario_lost_journal(parent, pkg):
    with dr.fixture(parent, 'lost-journal') as (root, live, env, _):
        dr.call('deploy.sh', pkg, env=env)
        print('  live build after deploy:', (live / '.kobra-deploy-seq').read_text().strip())
        shutil.rmtree(book(live))  # owner "frees space" or the hidden dir is lost
        d = dr.call('deploy.sh', pkg, env=env, ok=False)
        print('  re-deploy rc =', d.returncode, '|', d.stderr.strip().splitlines()[-1])
        r = dr.call('rollback.sh', env=env, ok=False)
        print('  rollback rc =', r.returncode, '|', r.stderr.strip().splitlines()[-1])
        print('  RESULT: tool wedged =', d.returncode != 0 and r.returncode != 0)


class Mock(http.server.BaseHTTPRequestHandler):
    mmu = None
    unit = None
    hub = None
    raw_hub = None

    def do_GET(self):
        heaters = {'available_heaters': ['extruder', 'heater_bed']}
        if self.path == '/server/job_queue/status':
            result = {'queue_state': 'ready', 'queued_jobs': []}
        elif self.path == '/printer/objects/list':
            result = {'objects': ['heaters', 'mmu', 'mmu_machine', 'filament_hub']}
        elif self.path == '/printer/objects/query?heaters=available_heaters':
            result = {'status': {'heaters': heaters}}
        else:
            raw = dict(self.raw_hub, filament_hubs=[self.hub])
            result = {'status': {'print_stats': {'state': 'standby'}, 'idle_timeout': {'state': 'Idle'},
                                 'webhooks': {'state': 'ready'}, 'heater_bed': {'target': 0},
                                 'extruder': {'target': 0}, 'heaters': heaters,
                                 'mmu': self.mmu, 'mmu_machine': {'num_units': 1, 'unit_0': self.unit},
                                 'filament_hub': raw}}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'result': result}).encode())

    def log_message(self, *_):
        pass


def idle_state():
    Mock.mmu = {'action': 'Idle', 'operation': '', 'is_paused': False, 'print_state': 'unknown',
                'espooler_active': '', 'filament_direction': 0, 'gate_status': [1, 1, 0, 0], 'num_gates': 4}
    Mock.unit = {'dryer_status': 'stop', 'dryer_target_temp': 0, 'dryer_remaining': 0}
    Mock.hub = {'status': 'ready', 'slots': [{'status': 'ready'}] * 4,
                'dryer_status': {'status': 'stop', 'target_temp': 0, 'remaining_time': 0}}
    Mock.raw_hub = {'ext_spool_status': 'ready', 'cutter_state': 0}


def verdict(fn, *args):
    try:
        fn(*args)
        return 'PASS (would proceed)'
    except Exception as error:  # noqa: BLE001
        return f'BLOCK ({error})'


def scenario_preflight_diff():
    cases = {
        'idle baseline': lambda: None,
        'ACE feeding (mmu.action=Loading)': lambda: Mock.mmu.update(action='Loading'),
        'ACE operation set': lambda: Mock.mmu.update(operation='feed'),
        'ACE paused (mmu.is_paused)': lambda: Mock.mmu.update(is_paused=True),
        'espooler active': lambda: Mock.mmu.update(espooler_active='assist'),
        'filament moving (direction=1)': lambda: Mock.mmu.update(filament_direction=1),
        'slot shifting (gate_status=-1)': lambda: Mock.mmu.update(gate_status=[1, -1, 0, 0]),
        'dryer counting down (remaining>0)': lambda: Mock.unit.update(dryer_remaining=3600),
        'external cutter active': lambda: Mock.raw_hub.update(cutter_state=1),
        'hub slot busy': lambda: Mock.hub.update(status='busy'),
    }
    with http.server.ThreadingHTTPServer(('127.0.0.1', 7125), Mock) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for label, mutate in cases.items():
                idle_state()
                mutate()
                deploy = verdict(printer_idle.preflight, False)
                ref = verdict(lambda: guard.preflight())
                print(f'  {label:36s} deploy: {deploy:32.32s} | reference: {ref}')
        finally:
            server.shutdown()


def main():
    with tempfile.TemporaryDirectory(prefix='opus-deploy-r2-') as scratch:
        parent = Path(scratch)
        with http.server.ThreadingHTTPServer(('127.0.0.1', 7125), dr.Moonraker) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                pkg = build(parent)
                print('[A] rollback writes a rolled-back snapshot and prune deletes it')
                scenario_rolled_back_snapshot(parent, pkg)
                print('[B] journal lost while live carries a build marker')
                scenario_lost_journal(parent, pkg)
            finally:
                server.shutdown()
    print('[C] deploy preflight vs stockload reboot_guard reference')
    scenario_preflight_diff()


if __name__ == '__main__':
    main()
