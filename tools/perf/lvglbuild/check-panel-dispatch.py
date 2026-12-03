"""Dry-run the exact panel archive and dispatcher with local fake hardware."""

import hashlib
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time


track = Path(__file__).resolve().parent
out = track / 'results/integ-panel'
payload = out / 'payload.tar'
dispatch = track / 'panel-dispatch.sh'
python = Path.home() / 'venv-design/bin/python3'
pylv = Path.home() / 'design-host/pylv'
busybox = Path.home() / 'memory-busybox-sysroot/busybox'
qemu = shutil.which('qemu-arm')
assert qemu and busybox.is_file()
simulate_timeout = sys.argv[1:] == ['--timeout']


def create(path, body):
    path.write_text(body)
    path.chmod(0o755)


with tempfile.TemporaryDirectory(prefix='ui-dry-') as work:
    work = Path(work)
    exact = work / 'exact'
    exact.mkdir()
    subprocess.run(['tar', '-xf', payload, '-C', exact], check=True)
    subprocess.run([python, '-I', exact / 'tools/panel-probe.py', '--archive-check', pylv], cwd=exact, check=True)
    subprocess.run([python, '-I', exact / 'tools/panel-walk.py', '--archive-check'], cwd=exact, check=True)
    subprocess.run(['sh', '-n', exact / 'tools/panel-hold.sh'], check=True)

    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = str(listener.getsockname()[1])
    binary = work / 'bin'
    deployed = work / 'deployed'
    remote = work / 'remote'
    runtime = work / 'runtime'
    lock = work / 'panel.lock'
    queue = work / 'panel.next'
    normal_pid = work / 'normal.pid'
    stock = work / 'proc/9'
    for directory in (binary, deployed / 'fonts', stock):
        directory.mkdir(parents=True)
    (stock / 'comm').write_text('K3SysUi\n')
    (stock / 'status').write_text('State:\tT (stopped)\n')
    queue.write_text(f'lvglbuild {int(time.time())}\nnext-track 1\n')
    create(deployed / 'app.sh', """#!/bin/sh
case "$1" in
    start) sleep 120 </dev/null >/dev/null 2>&1 & echo $! > "$LVGLBUILD_FAKE_ROOT/normal.pid" ;;
    stop) kill -TERM "$(cat "$LVGLBUILD_FAKE_ROOT/normal.pid")" && rm "$LVGLBUILD_FAKE_ROOT/normal.pid" ;;
    *) exit 2 ;;
esac
""")
    create(binary / 'ssh', """#!/usr/bin/env python3
import os
from pathlib import Path
import re
import subprocess
import sys

root = Path(os.environ['LVGLBUILD_FAKE_ROOT'])
remap = {
    '/useremain/home/rinkhals/apps/90-kobra-ui': str(root / 'deployed'),
    '/useremain/tmp/lvglbuild': str(root / 'remote'),
    '/tmp/kobra-ui-app.pid': str(root / 'normal.pid'),
    '/tmp/panel.lock': str(root / 'panel.lock'),
    '/tmp/panel.next': str(root / 'panel.next'),
    '/tmp/lvglbuild': str(root / 'runtime'),
    '/proc/$stock': str(root / 'proc/$stock'),
    '127.0.0.1:7199': '127.0.0.1:' + os.environ['LVGLBUILD_FIXTURE_PORT'],
}
pattern = re.compile('|'.join(map(re.escape, remap)))
def translate(text):
    return pattern.sub(lambda found: remap[found.group()], text)

assert sys.argv[-2] == 'kobra'
command = translate(sys.argv[-1])
if command == 'sh -s':
    result = subprocess.run(['/bin/sh', '-s'], input=translate(sys.stdin.read()), text=True)
    sys.exit(result.returncode)
if 'nohup sh tools/panel-hold.sh' in command:
    runner = root / 'remote/tools/panel-hold.sh'
    runner.with_suffix('.dry.sh').write_text(translate(runner.read_text()))
    command = command.replace('tools/panel-hold.sh', 'tools/panel-hold.dry.sh')
os.execv('/bin/sh', ['/bin/sh', '-c', command])
""")
    create(binary / 'ps', """#!/bin/sh
echo '9 root 64m T K3SysUi'
file="$LVGLBUILD_FAKE_ROOT/normal.pid"
if [ -s "$file" ]; then printf '%s root 32m S python main.py\n' "$(cat "$file")"; fi
""")
    create(binary / 'wget', """#!/bin/sh
case "$*" in
    *127.0.0.1:7125*) printf '%s\n' '{"result":{"status":{"print_stats":{"state":"standby"}}}}' ;;
    *) exec /usr/bin/wget "$@" ;;
esac
""")
    create(binary / 'usleep', """#!/bin/sh
[ "$1" = 200000 ] || exit 2
exec /bin/sleep .2
""")
    create(binary / 'rmdir', """#!/bin/sh
echo 'Unexpected dependency on rmdir' >&2
exit 100
""")
    create(binary / 'busybox', """#!/bin/sh
[ "$1" = timeout ] && [ "$2" = -t ] || exit 2
exec "$LVGLBUILD_FAKE_QEMU" -L "$LVGLBUILD_FAKE_BUSYBOX_ROOT" "$LVGLBUILD_FAKE_BUSYBOX_ROOT/busybox" \
    timeout -t "$3" /usr/bin/python3 -I "$LVGLBUILD_FAKE_ROOT/mock.py" png
""")
    create(binary / 'python', """#!/bin/sh
case "$2" in
    tools/panel-fixture.py) role=proxy ;;
    tools/panel-probe.py) role=app ;;
    tools/panel-walk.py) role=walk ;;
    *) exit 2 ;;
esac
exec /usr/bin/python3 -I "$LVGLBUILD_FAKE_ROOT/mock.py" "$role" "${3:-}"
""")
    create(work / 'mock.py', """import json
import os
from pathlib import Path
import sys
import time

root = Path(os.environ['LVGLBUILD_FAKE_ROOT'])
runtime = root / 'runtime'
mode = sys.argv[1]
if mode == 'proxy':
    time.sleep(float(os.environ['LVGLBUILD_FAKE_PROXY_DELAY']))
    python = sys.executable
    os.execv(python, [python, '-I', str(root / 'exact/tools/panel-fixture.py')])
elif mode == 'app':
    time.sleep(.75)
    (runtime / 'app.pid').write_text(str(os.getpid()))
    (runtime / 'app.log').write_text('dry-run app initialized\n')
    time.sleep(.5)
    Path('home.ready').write_text(str(os.getpid()))
    time.sleep(120)
elif mode == 'walk':
    assert Path('home.ready').read_text() == (runtime / 'app.pid').read_text()
    print(json.dumps({'step': 'dry-run KMS Home', 'arm': sys.argv[2]}))
elif mode == 'png':
    tuned = bool('/artifacts/tuned' in os.environ.get('LD_LIBRARY_PATH', ''))
    print(json.dumps(dict(attempts=8, opened=8 * tuned, cached=0, uncached=8 * tuned), separators=(',', ':')))
else:
    raise SystemExit(1)
""".replace("initialized\n'", "initialized\\n'"))
    env = dict(os.environ, PATH=f'{binary}:{os.environ["PATH"]}', LVGLBUILD_FAKE_ROOT=str(work),
               LVGLBUILD_DISPATCH_DRY_RUN='1', LVGLBUILD_FIXTURE_PORT=port,
               LVGLBUILD_FAKE_PROXY_DELAY='23' if simulate_timeout else '1.6',
               LVGLBUILD_FAKE_QEMU=qemu, LVGLBUILD_FAKE_BUSYBOX_ROOT=str(busybox.parent))
    sandbox_out = work / 'out'
    sandbox_out.mkdir()
    (sandbox_out / 'payload.tar').symlink_to(payload)
    log = out / ('dry-run-timeout.log' if simulate_timeout else 'dry-run.log')
    try:
        subprocess.run(['sh', 'app.sh', 'start'], cwd=deployed, env=env, check=True)
        with log.open('w') as stream:
            result = subprocess.run(['bash', dispatch, sandbox_out], env=env, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=55)
        assert result.returncode == int(simulate_timeout), log.read_text()
        assert not lock.exists() and not remote.exists() and not runtime.exists()
        assert queue.read_text() == 'next-track 1\n'
        assert normal_pid.is_file()
        if simulate_timeout:
            assert 'Fake Moonraker readiness timed out' in log.read_text()
        else:
            for arm in ('1-stock', '2-tuned', '3-tuned', '4-stock'):
                assert 'dry-run KMS Home' in (sandbox_out / (arm + '.walk.jsonl')).read_text()
        assert 'Restored one deployed app' in log.read_text()
    finally:
        if normal_pid.exists():
            try:
                os.kill(int(normal_pid.read_text()), signal.SIGTERM)
            except ProcessLookupError:
                pass

if simulate_timeout:
    print('Proxy readiness timeout aborted the hold, restored the normal app and released the fake lock.')
else:
    with (out / 'dry-run.sha256').open('w') as file:
        for item in (payload, dispatch):
            print(hashlib.sha256(item.read_bytes()).hexdigest(), item, sep='  ', file=file)
    print('Exact archive imports passed in isolation. Slow proxy, four arms, BusyBox timeout, restoration and lock release passed.')
