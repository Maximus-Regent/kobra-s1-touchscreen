#!/usr/bin/env bash
# review-motion: stage baseline + motion candidate on printer flash, queue, run remote.sh, collect evidence.
set -euo pipefail
cd "$(dirname "$0")"
trial=${1:?trial}
shift
[[ $trial =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 ]]
perf=/home/z/kobra/scratch/perf
flash=/useremain/tmp/review-motion
remote=$flash/app
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
"${ssh_cmd[@]}" "grep MemAvailable /proc/meminfo; df -k /useremain | tail -1"
for build in baseline candidate; do
    "${ssh_cmd[@]}" "mkdir -p '$remote/$build' '$flash/cache/$build';
        ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$remote/$build/fonts';
        ln -sfn '$flash/cache/$build' '$remote/$build/cache'"
    if [[ $build == candidate ]]; then src=$perf/motion; files=(main.py moon.py ui_motion.py); else src=$perf/baseline; files=(main.py moon.py); fi
    (cd "$src" && sha256sum "${files[@]}") > "/tmp/review-motion-$build.sha256"
    tar -cf - -C "$src" "${files[@]}" | "${ssh_cmd[@]}" "tar -xf - -C '$remote/$build'"
    "${ssh_cmd[@]}" "sed -i -e 's|/tmp/kobra-ui-app\.pid|/tmp/review-motion/app.pid|g' -e 's|/tmp/kobra-ui\.log|/tmp/review-motion/app.log|g' '$remote/$build/main.py';
        grep -c 'kobra-ui-app.pid\|/tmp/kobra-ui.log' '$remote/$build/main.py' || true"
done
tar -cf - swipe.py probe.py remote.sh ./*.json fake_proxy.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
tar -cf - -C $perf/bench perfmon.py panel_queue.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
# Join the FIFO with the shared flock helper (no-op if already queued).
"${ssh_cmd[@]}" "cd '$remote' && python -B panel_queue.py enqueue review-motion; cat /tmp/panel.next 2>/dev/null; cat /tmp/panel.lock/owner 2>/dev/null || echo 'lock free'"
while :; do
    status=0
    timeout 600 "${ssh_cmd[@]}" "cd '$remote' && sh remote.sh '$trial' $*" || status=$?
    if [[ $status == 75 ]]; then
        echo "waiting for panel ($(date +%T)): $("${ssh_cmd[@]}" 'head -3 /tmp/panel.next 2>/dev/null; cat /tmp/panel.lock/owner 2>/dev/null' | tr '\n' ' ')"
        sleep 20
    else
        break
    fi
done
dest=../evidence/$trial
mkdir -p "$dest"
if "${ssh_cmd[@]}" "test -d '$flash/trials/$trial'"; then
    "${ssh_cmd[@]}" "tar -cf - -C '$flash/trials/$trial' ." | tar -xf - -C "$dest"
fi
cp /tmp/review-motion-*.sha256 "$dest/" || true
"${ssh_cmd[@]}" "ps | grep -c '[p]ython main.py'; cat /tmp/panel.lock/owner 2>/dev/null || echo 'lock free'; grep MemAvailable /proc/meminfo" | tee "$dest/after.txt"
echo "status=$status"
exit "$status"
