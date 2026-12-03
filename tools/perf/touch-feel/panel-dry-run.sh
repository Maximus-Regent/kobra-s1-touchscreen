#!/bin/bash
# Exercise the actual archive, lock, readiness, A/B and restore dispatch with fake hardware.
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d /tmp/touch-feel-dry.XXXXXX)
export TOUCH_FEEL_DRY_ROOT=$tmp TOUCH_FEEL_TEST_PYTHON=$(command -v python3)
deploy=$tmp/useremain/home/rinkhals/apps/90-kobra-ui
cleanup() {
    if [ -s "$tmp/tmp/kobra-ui-app.pid" ]; then
        kill "$(cat "$tmp/tmp/kobra-ui-app.pid")" 2>/dev/null || true
    fi
    rm -rf "$tmp"
}
trap cleanup EXIT
mkdir -p "$tmp/tmp" "$tmp/bin" "$deploy/fonts"
port=$("$TOUCH_FEEL_TEST_PYTHON" - <<'PY'
import socket
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    print(probe.getsockname()[1])
PY
)
export TOUCH_FEEL_DRY_URL="http://127.0.0.1:$port"
printf 'touch-feel %s\nnext-track 1\n' "$(date +%s)" >"$tmp/tmp/panel.next"

cat >"$deploy/app.sh" <<'SH'
set -eu
file=$TOUCH_FEEL_DRY_ROOT/tmp/kobra-ui-app.pid
if [ "$1" = stop ]; then
    kill -TERM "$(cat "$file")"
    rm -f "$file"
else
    cd "$(dirname "$0")"
    sleep 120 </dev/null >/dev/null 2>&1 &
    echo $! >"$file"
fi
SH
cat >"$tmp/bin/ssh" <<'SH'
#!/bin/sh
for argument in "$@"; do command_text=$argument; done
exec sh -c "$command_text"
SH
cat >"$tmp/bin/ps" <<'SH'
#!/bin/sh
echo '925 root 96000 T ./K3SysUi'
echo '926 root 1000 S /sbin/mjpg_streamer'
file=$TOUCH_FEEL_DRY_ROOT/tmp/kobra-ui-app.pid
if [ -s "$file" ]; then
    printf '%s root 47000 SN python main.py\n' "$(cat "$file")"
fi
SH
cat >"$tmp/bin/timeout" <<'SH'
#!/bin/sh
test "$1" = -t || exit 2
shift
exec /usr/bin/timeout "$@"
SH
cat >"$tmp/bin/rmdir" <<'SH'
#!/bin/sh
echo 'Unexpected dependency on rmdir' >&2
exit 100
SH
cat >"$tmp/bin/python" <<'SH'
#!/bin/sh
case "$1" in
    panel_proxy.py) exec "$TOUCH_FEEL_TEST_PYTHON" "$TOUCH_FEEL_DRY_ROOT/mock.py" proxy ;;
    panel_fixture.py) exec "$TOUCH_FEEL_TEST_PYTHON" "$TOUCH_FEEL_DRY_ROOT/mock.py" app ;;
    evdev_info.py) echo '{"name":"fts_ts","mock":true}' ;;
    rp.py) echo '70 "mock KMS" active=1' ;;
    panel_rp.py|panel_replay.py)
        test "$(cat "$TOUCH_FEEL_DRY_ROOT/tmp/touch-feel/ready")" = 'KMS page flip'
        echo "verified $1 after scanout"
        ;;
    */kms_restore.py) : ;;
    *) exec "$TOUCH_FEEL_TEST_PYTHON" "$@" ;;
esac
SH
cat >"$tmp/mock.py" <<'PY'
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        body = b'{"result":{"status":{"print_stats":{"state":"standby"}}}}'
        self.wfile.write(body)


if sys.argv[1] == 'proxy':
    time.sleep(2)
    HTTPServer(('127.0.0.1', urlsplit(os.environ['TOUCH_FEEL_DRY_URL']).port), Handler).serve_forever()
else:
    path = Path(os.environ['TOUCH_FEEL_DRY_ROOT']) / 'tmp/touch-feel'
    (path / 'app.pid').write_text(str(os.getpid()))
    time.sleep(1.5)
    (path / 'ready').write_text('KMS page flip')
    time.sleep(120)
PY
chmod +x "$tmp/bin/"*
sh "$deploy/app.sh" start
PATH="$tmp/bin:$PATH" bash panel.sh run
test ! -e "$tmp/tmp/panel.lock"
test "$(cat "$tmp/tmp/panel.next")" = 'next-track 1'
for label in base1 candidate1 base2 candidate2; do
    grep -q 'verified panel_rp.py after scanout' "$tmp/useremain/tmp/touch-feel/evidence/$label.lat"
    grep -q 'verified panel_replay.py after scanout' "$tmp/useremain/tmp/touch-feel/evidence/$label.csv"
done
echo 'Dry run passed with delayed HTTP and scanout, four paired arms, restoration and FIFO preservation'
