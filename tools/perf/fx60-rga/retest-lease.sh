# This shell body is sent as the SSH command. stdin is the staged tarball.
set -eu
lock=/tmp/panel.lock
queue=/tmp/panel.next
flash=/useremain/tmp/fx60-rga/retest-$run_name
head=$(head -n 1 "$queue" 2>/dev/null) || exit 75
[ "${head%% *}" = fx60-rga ] || exit 75
mkdir "$lock" 2>/dev/null || exit 75
owner="fx60-rga $(date +%s)"
printf '%s\n' "$owner" >"$lock/owner"

finish_lease() {
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then rm -rf "$lock"; fi
}
trap finish_lease EXIT
trap 'exit 130' HUP INT TERM
[ "$(head -n 1 "$queue")" = "$head" ] || exit 75
sed -i '1d' "$queue"
[ -s "$queue" ] || rm -f "$queue"
echo "Panel lease acquired: $owner" >&2
test ! -L /useremain/tmp/fx60-rga
mkdir -p /useremain/tmp/fx60-rga
test ! -L "$flash"
mkdir -p "$flash"
cd "$flash"
if [ -e kernel-before.log ]; then
    echo 'STOP: this staged retest already started in an earlier lease' >&2
    exit 1
fi
tar -xf -
sh -n retest-session.sh
rc=0
sh retest-session.sh "$plan" "$owner" >session.log 2>&1 || rc=$?
cat session.log >&2
tar -cf - ./*.log
exit "$rc"
