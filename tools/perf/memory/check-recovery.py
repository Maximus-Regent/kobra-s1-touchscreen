"""Send SIGKILL to this test's main app and observe the exact supervisor loop."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen


def shell(path, lines):
    path.write_text('#!/bin/sh\n' + lines + '\n')
    path.chmod(0o755)


def wait(predicate, description, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if found := predicate():
            return found
        time.sleep(.025)
    raise RuntimeError(f'{description} timed out')


def run(app, fixture, icons):
    with tempfile.TemporaryDirectory(prefix='kobra-recovery-') as directory:
        root = Path(directory)
        staged, bin_dir = root / 'app', root / 'bin'
        staged.mkdir()
        bin_dir.mkdir()
        for source in app.glob('*.py'):
            shutil.copyfile(source, staged / source.name)
        for name in ('assets', 'fonts', 'hero', 'boot-assets'):
            (staged / name).symlink_to(app / name)
        for name in ('tools',):
            (root / name).symlink_to(fixture / name)
        (root / 'check_printmode.py').write_text((fixture / 'check_printmode.py').read_text().replace(
            '127.0.0.23', '127.0.0.85'))
        shutil.copyfile(Path(__file__).with_name('recovery-app.py'), staged / 'recovery_app.py')
        source = (staged / 'main.py').read_text()
        entry = "if __name__ == '__main__':\n"
        assert source.count(entry) == 1
        source = source.replace(entry, entry + '    from recovery_app import install\n    install(globals())\n')
        source = source.replace('/tmp/kobra-ui-app.pid', str(root / 'app.pid'))
        (staged / 'main.py').write_text(source.replace('/tmp/kobra-ui.log', str(root / 'app.log')))
        supervisor = (app / 'kobra-ui.sh').read_text()
        assert 'sleep 2\ndone' in supervisor and 'nice -n "$launch_priority" python main.py' in supervisor
        shell(staged / 'kobra-ui.sh', supervisor.replace('/tmp/kobra-ui.pid', str(root / 'supervisor.pid'))
              .replace('/tmp/kobra-ui.out', str(root / 'supervisor.log')))
        shell(staged / 'kms-tunables.sh', 'kms_tunables() { return 0; }')
        shell(bin_dir / 'ps', 'printf "%s x x T /fake/K3SysUi\\n" "$KOBRA_RECOVERY_STOCK"\n'
              'printf "13 x x S /fake/wpa_supplicant wlan0\\n"')
        shell(bin_dir / 'wpa_cli', 'printf "wpa_state=COMPLETED\\n"')
        shell(bin_dir / 'ifconfig', 'printf "wlan0 inet addr:127.0.0.1\\n"')
        shell(bin_dir / 'wget', 'printf \'{"state":"standby"}\\n\'')
        shell(bin_dir / 'reboot', 'exit 91')
        shell(bin_dir / 'python', '[ "$1" != kms_restore.py ] || exit 0\nexec "$KOBRA_RECOVERY_PY" "$@"')
        url = 'http://127.0.0.85:7199'
        config = root / 'fixture.json'
        config.write_text(json.dumps(dict(status=dict(print_stats=dict(state='standby'),
            idle_timeout=dict(state='Idle'), extruder=dict(target=0), heater_bed=dict(target=0),
            mmu=dict(action='Idle')), live_print=True, fixture_start=time.monotonic())))
        env = dict(os.environ, KOBRA_FAKE_REAL='http://127.0.0.1:1', KOBRA_FAKE_CONFIG=str(config),
                   KOBRA_MOONRAKER=url, KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0',
                   KOBRA_RECOVERY_ROOT=str(root), PRINT_LIVE_HOST_ICONS=str(icons),
                   KOBRA_RECOVERY_PY=sys.executable,
                   KOBRA_APP_LOG_PATH=str(root / 'app.log'), KOBRA_LOG_PATH=str(root / 'app.log'),
                   PYTHONPATH=os.pathsep.join(map(str, (root / 'tools', '/home/z/design-host/pylv'))),
                   PATH=f'{bin_dir}:{os.environ["PATH"]}', PYTHONDONTWRITEBYTECODE='1')
        proxy = subprocess.Popen([sys.executable, '-B', root / 'check_printmode.py', 'serve'], env=env)
        stock = subprocess.Popen(['sleep', '90'])
        control = None

        def ready():
            if proxy.poll() is not None:
                raise RuntimeError('Fake Moonraker exited')
            try:
                with urlopen(url + '/moonclient-ready', timeout=.2) as reply:
                    return reply.status == 200
            except OSError:
                return False

        def visible(count):
            path = root / 'visible.jsonl'
            if path.is_file():
                rows = [json.loads(row) for row in path.read_text().splitlines() if row.endswith('}')]
                if len(rows) >= count:
                    return rows[count - 1]
            return None

        try:
            wait(ready, 'Fake Moonraker')
            os.kill(stock.pid, signal.SIGSTOP)
            env['KOBRA_RECOVERY_STOCK'] = str(stock.pid)
            control = subprocess.Popen(['sh', staged / 'kobra-ui.sh'], env=env, start_new_session=True)
            first = wait(lambda: visible(1), 'Initial Home')
            assert first['view'] == ['browse', 'home'] and first['oom_score_adj'] == 250
            assert (root / 'app.pid').read_text() == str(first['pid'])
            killed_at = time.monotonic()
            os.kill(first['pid'], signal.SIGKILL)
            restarted = wait(lambda: visible(2), 'Relaunched Home')
            assert restarted['pid'] != first['pid'] and restarted['view'] == first['view']
            assert restarted['boot_stage'] is None and restarted['oom_score_adj'] == 250
            assert 'app exited rc=137' in (root / 'supervisor.log').read_text()
            seconds = restarted['frame'] - killed_at
            assert seconds >= 2, seconds
            print(json.dumps(dict(signal='SIGKILL', kill_to_home_ms=round(seconds * 1000, 1),
                                  first=first, restart=restarted, warm_home=True), indent=2))
        except Exception:
            for log in (root / 'supervisor.log', root / 'app.log'):
                if log.is_file():
                    print(log.read_text(), file=sys.stderr)
            raise
        finally:
            if control is not None and control.poll() is None:
                os.killpg(control.pid, signal.SIGTERM)
                control.wait(5)
            stock.kill()
            stock.wait(5)
            proxy.terminate()
            proxy.wait(5)


if __name__ == '__main__':
    run(*(Path(item).resolve() for item in sys.argv[1:]))
