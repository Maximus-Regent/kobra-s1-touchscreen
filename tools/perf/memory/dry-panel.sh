#!/usr/bin/env bash
# Run the immutable lock dispatcher and panel session without printer access.
set -euo pipefail
cd -- "$(dirname -- "$0")"
export MEMORY_TEST_BUSYBOX="${1:?Pass a local copy of the printer BusyBox executable}"
export MEMORY_TEST_SYSROOT=${2:-/home/z/memory-busybox-sysroot}
work=$(mktemp -d /home/z/memory-panel-dry.XXXXXX)
export MEMORY_PANEL_ROOT="$work/test" MEMORY_PANEL_RUNTIME="$work/runtime"
export MEMORY_PANEL_DEPLOYED="$work/deployed" MEMORY_PANEL_DEPLOYED_PID="$work/deployed.pid"
export MEMORY_PANEL_LOCK="$work/panel.lock" MEMORY_PANEL_FIFO="$work/panel.next"
export KOBRA_MOONRAKER=http://127.0.0.115:7199 no_proxy=127.0.0.115
cleanup() {
    for file in "$MEMORY_PANEL_DEPLOYED_PID" "$MEMORY_PANEL_RUNTIME/app.pid" "$MEMORY_PANEL_RUNTIME/proxy.ready"; do
        if [[ -s $file ]]; then
            kill "$(cat "$file")" 2>/dev/null || true
        fi
    done
    rm -r -- "$work"
}
trap cleanup EXIT
mkdir -p "$work/bin" "$work/deployed/fonts" "$work/stage"/{baseline,candidate,tools,fixture}
export PATH="$work/bin:$PATH"
cat > "$work/bin/ps" <<'SH'
#!/bin/sh
printf '%s\n' 'PID USER VSZ STAT COMMAND' '9999999 root 1024 T ./K3SysUi' '9999998 root 1024 S mjpg_streamer'
SH
cat > "$work/bin/busybox" <<'SH'
#!/bin/sh
exec qemu-arm -L "$MEMORY_TEST_SYSROOT" "$MEMORY_TEST_BUSYBOX" "$@"
SH
ln -s "$(command -v python3)" "$work/bin/python"
chmod +x "$work/bin/ps" "$work/bin/busybox"
cat > "$MEMORY_PANEL_DEPLOYED/main.py" <<'PY'
import os
from pathlib import Path
import time

time.sleep(.7)
Path(os.environ['MEMORY_PANEL_DEPLOYED_PID']).write_text(str(os.getpid()))
while True:
    time.sleep(.5)
PY
cat > "$MEMORY_PANEL_DEPLOYED/app.sh" <<'SH'
#!/bin/sh
cd "$MEMORY_PANEL_DEPLOYED"
case "$1" in
    start) python main.py </dev/null >/dev/null 2>&1 & ;;
    stop) kill "$(cat "$MEMORY_PANEL_DEPLOYED_PID")"; rm -f "$MEMORY_PANEL_DEPLOYED_PID" ;;
esac
SH
cp panel-session.sh panel_proxy.py "$work/stage/tools/"
cat > "$work/stage/tools/panel_fixture.py" <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"result": {"idle": true}}')


def serve():
    time.sleep(2.5)
    ThreadingHTTPServer(('127.0.0.115', 7199), Handler).serve_forever()
PY
cat > "$work/stage/tools/panel_app.py" <<'PY'
import os
from pathlib import Path
import time

runtime = Path(os.environ['MEMORY_PANEL_RUNTIME'])
runtime.joinpath('app.pid').write_text(str(os.getpid()))
time.sleep(.65)
runtime.joinpath('app.ready').write_text(str(os.getpid()))
while True:
    time.sleep(.5)
PY
cat > "$work/stage/tools/panel-taps.py" <<'PY'
import os
from pathlib import Path

runtime = Path(os.environ['MEMORY_PANEL_RUNTIME'])
assert runtime.joinpath('app.ready').read_text() == runtime.joinpath('app.pid').read_text()
print('Fake taps started after pid and first-frame readiness.')
PY
printf 'memory 1\nnext 2\n' > "$MEMORY_PANEL_FIFO"
sh "$MEMORY_PANEL_DEPLOYED/app.sh" start
for _ in {1..50}; do
    [[ ! -s $MEMORY_PANEL_DEPLOYED_PID ]] || break
    sleep .2
done
[[ -s $MEMORY_PANEL_DEPLOYED_PID ]]
tar -cf "$work/input.tar" -C "$work/stage" .
busybox ash acquire-panel.sh < "$work/input.tar"
[[ ! -e $MEMORY_PANEL_LOCK ]]
[[ $(cat "$MEMORY_PANEL_FIFO") = 'next 2' ]]
[[ -s $MEMORY_PANEL_DEPLOYED_PID ]]
echo 'Slow proxy and four ready-app arms passed. Restored one app and preserved the next queue entry.'
