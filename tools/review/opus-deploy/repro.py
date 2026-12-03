"""Reviewer repros against the dry-run fixture. Read-only w.r.t. scratch/deploy."""
import http.server
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

DEPLOY = Path('/home/z/kobra/scratch/deploy')
sys.path.insert(0, str(DEPLOY))
spec = importlib.util.spec_from_file_location('dryrun', DEPLOY / 'dry-run.py')
dr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dr)
from tree import APP, inventory, verify  # noqa: E402


def build(parent, name, version, main=None):
    src = parent / name
    dr.make_new(src)
    (src / 'version.txt').write_text(version)
    if main is not None:
        (src / 'main.py').write_text(main)
    out = parent / (name + '-pkg')
    dr.call('build-package.sh', src, '--output-dir', out)
    package, = out.glob('*.tar')
    return package


def live_version(live):
    return (live / 'version.txt').read_text()


def backups(live):
    return sorted(p.name for p in live.parent.iterdir()
                  if p.name.startswith(APP + '.bak-') and p.is_dir())


def scenario_double_rollback(parent, pkg):
    with dr.fixture(parent, 'double-rb') as (root, live, env, _):
        dr.call('deploy.sh', pkg, env=env)
        print('  after deploy      :', live_version(live), backups(live))
        time.sleep(61)  # new minute, so backup names are distinct like real use
        dr.call('rollback.sh', env=env)
        print('  after rollback #1 :', live_version(live), backups(live))
        time.sleep(61)
        dr.call('rollback.sh', env=env)
        print('  after rollback #2 :', live_version(live), backups(live))
        print('  RESULT: second default rollback reinstalled', live_version(live))


def scenario_clock_skew(parent, pkg_a, pkg_b):
    with dr.fixture(parent, 'skew') as (root, live, env, _):
        dr.call('deploy.sh', pkg_a, env={**env, 'TZ': 'AHEAD-14'})
        print('  deploy A (clock +14h):', live_version(live), backups(live))
        dr.call('deploy.sh', pkg_b, env={**env, 'TZ': 'BEHIND+12'})
        print('  deploy B (clock -12h):', live_version(live), backups(live))
        dr.call('rollback.sh', env=env)
        print('  default rollback from B restored:', live_version(live), '(expected A = "new")')


CRASH_LATER = dr.MAIN.replace(
    "    while True:\n        time.sleep(0.1)\n",
    "    time.sleep(3)\n    raise SystemExit('crash 3 s after first frame')\n")


def scenario_late_crash(parent):
    pkg = build(parent, 'late-crash', 'new', CRASH_LATER)
    with dr.fixture(parent, 'late') as (root, live, env, _):
        result = dr.call('deploy.sh', pkg, env=env, ok=False)
        print('  deploy rc =', result.returncode, '|', result.stdout.strip().splitlines()[-1])
        time.sleep(4)
        mains = [p for p in Path('/proc').iterdir() if p.name.isdigit()
                 and _cwd(p) == str(live)]
        print('  processes with cwd=live 4 s later:', len(mains))
        # fixture teardown expects a running app; restart old so teardown is clean
        dr.call('rollback.sh', env=env)


def _cwd(p):
    try:
        return os.readlink(p / 'cwd')
    except OSError:
        return None


def main():
    with http.server.ThreadingHTTPServer(('127.0.0.1', 7125), dr.Moonraker) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix='opus-deploy-repro-') as scratch:
                parent = Path(scratch)
                pkg_a = build(parent, 'a', 'new')
                pkg_b = build(parent, 'b', 'new-b')
                print('[1] late crash after 1 s stability window')
                scenario_late_crash(parent)
                print('[2] clock skew in backup names')
                scenario_clock_skew(parent, pkg_a, pkg_b)
                print('[3] two consecutive default rollbacks')
                scenario_double_rollback(parent, pkg_a)
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
