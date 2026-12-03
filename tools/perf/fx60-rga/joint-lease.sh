# SSH body. Only the verified FIFO head can stream its tar into the panel directory.
set -eu
lock=/tmp/panel.lock
queue=/tmp/panel.next
flash=/useremain/tmp/fx60-rga/joint-$run_name
head=$(head -n 1 "$queue" 2>/dev/null) || exit 75
[ "${head%% *}" = fx60-rga ] || exit 75
mkdir "$lock" || exit 75
owner="fx60-rga $(date +%s)"
printf '%s\n' "$owner" >"$lock/owner"
release() {
    if [ -f "$flash/restore-required" ] && [ ! -f "$flash/restored" ]; then return 1; fi
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then rm -rf "$lock"; fi
}
trap release EXIT
trap 'exit 130' HUP INT TERM
[ "$(head -n 1 "$queue")" = "$head" ] || exit 75
sed -i '1d' "$queue"
[ -s "$queue" ] || rm -f "$queue"
echo "Panel lease acquired: $owner" >&2
test ! -L /useremain/tmp/fx60-rga
mkdir -p /useremain/tmp/fx60-rga
mkdir "$flash"
cd "$flash"
tar -xf -
rc=0
python -B tools/joint-session.py "$owner" >session.log 2>&1 || rc=$?
if release; then
    echo 'Released panel lock' >>session.log
else
    echo 'STOP: Restoration unverified. Lock retained for the lead.' >>session.log
    rc=1
fi
cat session.log >&2
tar -cf - ./*.log
exit "$rc"
