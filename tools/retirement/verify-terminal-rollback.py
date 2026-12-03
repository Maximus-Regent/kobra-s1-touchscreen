"""Exercise the deploy tool's verified backup rollback after a simulated stock boot."""
from pathlib import Path
import importlib.util
import os
import subprocess
import sys
import tempfile


def exercise(kit, scratch):
    sys.path.insert(0, str(kit))
    from journal import BUILD, Journal
    from tree import inventory

    spec = importlib.util.spec_from_file_location('deploy_fixture', kit / 'dry-run.py')
    deploy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deploy)
    launcher = scratch / 'test-printer-python'
    launcher.write_text(
        '#!' + sys.executable + '\n'
        'import runpy, sys\n'
        'from pathlib import Path\n'
        'entry = Path(sys.argv[3])\n'
        'sys.path[:0] = [str(entry.parent), str(entry.parent.parent)]\n'
        'from verify import moon_get\n'
        'import stockload_idle\n'
        'stockload_idle.get = moon_get\n'
        'sys.argv = sys.argv[3:]\n'
        'runpy.run_path(str(entry), run_name="__main__")\n')
    launcher.chmod(0o755)

    with deploy.fixture(scratch, 'deployed-terminal') as (root, live, env, original_pid):
        subprocess.run(['/bin/sh', 'app.sh', 'stop'], cwd=live, env=env, check=True)
        old_supervisor = live / 'kobra-ui.sh'
        lines = old_supervisor.read_text().splitlines(keepends=True)
        lines.insert(1, 'while [ ! -f "$KOBRA_DEPLOY_FAKE_ROOT/tmp/k3-live" ]; do sleep .02; done\n')
        old_supervisor.write_text(''.join(lines))
        expected_old = inventory(live)
        store = live.parent.parent / '.kobra-ui-backups'
        store.mkdir()
        journal = Journal(store)
        journal.snapshot(live, 0, 1, lambda: None)
        (live / BUILD).write_text('1\n')
        (live / 'version.txt').write_text('r3\n')
        (live / '.enabled').unlink()
        disabled = live.with_name(live.name + '.disabled')
        disabled.touch()
        journal.data.update(last_good=1, previous_good=0, sequence=1)
        journal.save()

        # The terminal runbook waits for stock after an owner-attended emergency
        # boot, before giving the verified backup to the old SIGSTOP supervisor.
        assert not (root / 'tmp/k3-live').exists()
        (root / 'tmp/k3-live').touch()
        actual = deploy.call('rollback.sh', '--to', '0',
                             env={**env, 'KOBRA_PYTHON': str(launcher),
                                  'KOBRA_FIXTURE_HEALTH_SECONDS': '0.25'})
        assert 'Rollback complete. Active build 0.' in actual.stdout, actual.stdout
        assert 'Healthy main.py' in actual.stdout, actual.stdout
        deploy.verify_live(live, expected_old)
        assert not disabled.exists() and not (root / 'tmp/panel.lock').exists()
        assert (root / 'tmp/kobra-ui-app.pid').read_text() != original_pid
        assert Journal(store, read_only=True).data['last_good'] == 0
        print('Terminal rollback: exact deploy-tool command restored the verified previously deployed build')
        print('The old supervisor reached Home and cleared the emergency disable marker after simulated stock boot')


if __name__ == '__main__':
    # Use the WSL Linux filesystem for the deploy tool's exact permission and
    # renameat2 checks. On DrvFS the backup .disabled mode does not round-trip.
    with tempfile.TemporaryDirectory(prefix='stockload-terminal-', dir='/tmp') as fixture_root:
        exercise(Path(sys.argv[1]).resolve(), Path(fixture_root).resolve())
