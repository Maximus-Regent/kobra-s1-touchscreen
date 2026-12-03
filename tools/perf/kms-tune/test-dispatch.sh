#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-complete}
if [[ $mode == abort ]]; then
    export KMS_FAKE_FAIL_LABEL=compaction
fi
KMS_FAKE=$(mktemp -d "$PWD/dispatch-test.XXXXXX")
export KMS_FAKE
mkdir -p "$KMS_FAKE"/{bin,bundle/{base,app,tools},work,remote,exact}
cp panel.sh run-held.sh "$KMS_FAKE/work/"
sha256sum panel-stage.tar
tar -xf panel-stage.tar -C "$KMS_FAKE/exact"
isolated_python=${KMS_TEST_PYTHON:-$HOME/venv-design/bin/python3}
for arm in base app; do
    "$isolated_python" -I import-archive.py "$KMS_FAKE/exact/$arm/panel_app.py" "$HOME/design-host/pylv"
    "$isolated_python" -I import-archive.py "$KMS_FAKE/exact/tools/panel_slide.py" "$KMS_FAKE/exact/$arm"
done
for entry in fakemoon.py panel_probe.py panel_ready.py rp.py; do
    "$isolated_python" -I import-archive.py "$KMS_FAKE/exact/tools/$entry"
done
python3 -I - "$KMS_FAKE/exact" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys

archive = Path(sys.argv[1])
manifest = Path('../../integ/stack/L8-pre-kms/SHA256SUMS')
for line in manifest.read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    if not name.endswith('.py'):
        continue
    archived = (archive / 'base' / name).read_bytes()
    if name == './main.py':
        archived = archived.replace(b'/tmp/kms-tune/app.pid', b'/tmp/kobra-ui-app.pid')
        archived = archived.replace(b'/tmp/kms-tune/app.log', b'/tmp/kobra-ui.log')
    assert sha256(archived).hexdigest() == expected, name
print('PASS staged L8 Python manifest, allowing only registered log and PID path substitutions')
PY
for arm in base app; do
    KMS_PROBE_ENTRY="$KMS_FAKE/exact/$arm/panel_app.py" \
        "$isolated_python" -I host-startup.py "$KMS_FAKE/exact/$arm" >"$KMS_FAKE/$arm.startup.log"
    grep -E 'KMS open|KMS present|Boot claim calls|Panel tick returns' "$KMS_FAKE/$arm.startup.log"
done
cp -a "$KMS_FAKE/exact/app" "$KMS_FAKE/idle-compat"
patch --fuzz=0 -d "$KMS_FAKE/idle-compat" -p1 <../idle/PATCH-COMPAT-DELTA.diff
KMS_PROBE_ENTRY="$KMS_FAKE/exact/app/panel_app.py" \
    "$isolated_python" -I host-startup.py "$KMS_FAKE/idle-compat" >"$KMS_FAKE/idle-compat.startup.log"
grep -F 'Panel tick returns NoneType, effective deadline is numeric' "$KMS_FAKE/idle-compat.startup.log"
read -r KMS_FAKE_PORT KMS_FAKE_UPSTREAM < <(python3 - <<'PY'
import socket

with socket.socket() as proxy, socket.socket() as upstream:
    proxy.bind(('127.0.0.1', 0))
    upstream.bind(('127.0.0.1', 0))
    print(proxy.getsockname()[1], upstream.getsockname()[1])
PY
)
export KMS_FAKE_PORT KMS_FAKE_UPSTREAM

cat >"$KMS_FAKE/bin/ssh" <<'PY'
#!/usr/bin/env python3
import os
from pathlib import Path
import sys

root = Path(os.environ['KMS_FAKE'])
if sys.argv[1] == '-G':
    print('hostname 127.0.0.1')
    raise SystemExit
assert sys.argv[-2] == 'kobra'
command = sys.argv[-1]
for original in ('/useremain/tmp/kms-tune', '/tmp/panel.lock', '/tmp/panel.next',
                 '/tmp/kms-tune', '/useremain/home/rinkhals/apps/90-kobra-ui/fonts'):
    # Replace the long stage path before the short /tmp path if both apply.
    command = command.replace(original, str(root / ('REMOTE' + original.replace('/', '_'))))
os.execv('/bin/bash', ['bash', '-c', command])
PY
cat >"$KMS_FAKE/bin/ps" <<'SH'
#!/bin/sh
echo '7 root 64m T K3SysUi'
echo '8 root 16m S mjpg_streamer'
[ ! -f "$KMS_FAKE/REMOTE_tmp_kobra-ui-app.pid" ] || echo '424242 root 32m S python main.py'
SH
cat >"$KMS_FAKE/bin/readlink" <<'SH'
#!/bin/sh
if [ "$1" = /proc/424242/cwd ]; then
    printf '%s\n' "$KMS_FAKE/deployed"
else
    exec /usr/bin/readlink "$@"
fi
SH
printf '#!/bin/sh\nexit 0\n' >"$KMS_FAKE/bin/dmesg"
chmod +x "$KMS_FAKE/bin/"{ssh,ps,readlink,dmesg}
ln -s /usr/bin/python3 "$KMS_FAKE/bin/python"

cat >"$KMS_FAKE/work/panel_net.py" <<'PY'
from pathlib import Path
import sys
import time

Path(sys.argv[2], 'net.ready').touch()
time.sleep(30)
PY
mkdir -p "$KMS_FAKE/deployed"
cat >"$KMS_FAKE/deployed/app.sh" <<'SH'
if [ "$1" = stop ]; then
    rm "$KMS_FAKE/REMOTE_tmp_kobra-ui-app.pid"
else
    printf '%s\n' 424242 >"$KMS_FAKE/REMOTE_tmp_kobra-ui-app.pid"
fi
SH

cat >"$KMS_FAKE/upstream.py" <<'PY'
from http.server import BaseHTTPRequestHandler, HTTPServer
import os


class Fake(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"result":{"status":{"print_stats":{"state":"standby"}}}}')


HTTPServer(('127.0.0.1', int(os.environ['KMS_FAKE_UPSTREAM'])), Fake).serve_forever()
PY
python3 -I "$KMS_FAKE/upstream.py" >"$KMS_FAKE/upstream.log" 2>&1 &
upstream_pid=$!
trap 'kill "$upstream_pid" 2>/dev/null || :; wait "$upstream_pid" 2>/dev/null || :' EXIT
cat >"$KMS_FAKE/bundle/tools/fakemoon.py" <<'PY'
import os
from pathlib import Path
import sys
import time

time.sleep(6)
staged = Path(os.environ['KMS_FAKE'], 'exact/tools/fakemoon.py')
os.environ['KOBRA_FAKE_PORT'] = os.environ['KMS_FAKE_PORT']
os.environ['KOBRA_FAKE_REAL'] = f"http://127.0.0.1:{os.environ['KMS_FAKE_UPSTREAM']}"
bootstrap = 'import runpy, sys; sys.path.insert(0, sys.argv[1]); runpy.run_path(sys.argv[2], run_name="__main__")'
exe = sys.executable
os.execv(exe, [exe, '-I', '-c', bootstrap, str(staged.parent), str(staged)])
PY
cat >"$KMS_FAKE/bundle/app/panel_app.py" <<'PY'
import os
from pathlib import Path
import time

runtime = Path(os.environ['KMS_FAKE'], 'REMOTE_tmp_kms-tune')
(runtime / 'app.pid').write_text(str(os.getpid()))
time.sleep(.5)
(runtime / 'ready').write_text(str(os.getpid()))
time.sleep(60)
PY
cp "$KMS_FAKE/bundle/"{app,base}/panel_app.py
printf 'def restore_console():\n    pass\n' >"$KMS_FAKE/bundle/app/kms_restore.py"
printf 'import sys\nprint("stub", sys.argv[1])\n' >"$KMS_FAKE/bundle/tools/panel_probe.py"
cat >"$KMS_FAKE/bundle/tools/panel_slide.py" <<'PY'
import os
import sys


print("stub", sys.argv[1])
if os.environ.get('KMS_FAKE_FAIL_LABEL') == sys.argv[1]:
    raise SystemExit(43)
PY
cp "$KMS_FAKE/exact/tools/panel_ready.py" "$KMS_FAKE/bundle/tools/"
KMS_FAKE="$KMS_FAKE" python3 - <<'PY'
import os
from pathlib import Path

root = Path(os.environ['KMS_FAKE'])
paths = {
    '/useremain/tmp/kms-tune': root / 'REMOTE_useremain_tmp_kms-tune',
    '/useremain/home/rinkhals/apps/90-kobra-ui': root / 'deployed',
    '/tmp/panel.lock': root / 'REMOTE_tmp_panel.lock',
    '/tmp/kms-tune': root / 'REMOTE_tmp_kms-tune',
    '/tmp/kobra-ui-app.pid': root / 'REMOTE_tmp_kobra-ui-app.pid',
}
for name, value in (
        ('/proc/sys/vm/compaction_proactiveness', 20),
        ('/sys/module/drm/parameters/vblankoffdelay', 5000),
        ('/proc/sys/net/core/netdev_budget_usecs', 6666),
        ('/proc/sys/net/core/netdev_budget', 300)):
    path = root / Path(name).name
    path.write_text(f'{value}\n')
    paths[name] = path

for source, target in (
        ('tools/panel-session.sh', 'tools/panel-session.sh'),
        ('app/kms-tunables.sh', 'app/kms-tunables.sh')):
    text = (root / 'exact' / source).read_text()
    for original, substitute in paths.items():
        text = text.replace(original, str(substitute))
    text = text.replace('7199', os.environ['KMS_FAKE_PORT'])
    assert '/proc/sys/' not in text and '/sys/module/' not in text
    (root / 'bundle' / target).write_text(text)
(root / 'REMOTE_tmp_kobra-ui-app.pid').write_text('424242\n')
PY

printf 'kms-tune 1\nnext-track 2\n' >"$KMS_FAKE/REMOTE_tmp_panel.next"
tar -cf "$KMS_FAKE/work/panel-stage.tar" -C "$KMS_FAKE/bundle" .
(
    cd "$KMS_FAKE/work"
    rc=0
    PATH="$KMS_FAKE/bin:$PATH" timeout 40 bash panel.sh wait || rc=$?
    if [[ $mode == abort ]]; then
        [[ $rc == 43 ]]
        grep -q 'WINDOW compaction begin' evidence/pair-*/session.log
        ! grep -q 'WINDOW compaction end' evidence/pair-*/session.log
    else
        [[ $rc == 0 ]]
        grep -q 'Completed panel work' evidence/pair-*/session.log
    fi
    grep -q 'Fake Moonraker ready, read-only status standby' evidence/pair-*/session.log
    grep -q 'Exactly one deployed app restored: 424242' evidence/pair-*/session.log
    grep -q ' RELEASED$' evidence/pair-*/session.log
    cmp evidence/pair-*/tunables.before evidence/pair-*/tunables.after
)
test ! -e "$KMS_FAKE/REMOTE_tmp_panel.lock"
test ! -e "$KMS_FAKE/REMOTE_useremain_tmp_kms-tune"
grep -qx 'next-track 2' "$KMS_FAKE/REMOTE_tmp_panel.next"
echo "PASS $mode fixture: fake FIFO, 6 s proxy, app readiness, restoration, collection"
