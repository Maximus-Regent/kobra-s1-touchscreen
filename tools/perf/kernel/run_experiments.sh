#!/usr/bin/env bash
set -euo pipefail

session=${1:-exp1}
kdir=/home/z/kobra/scratch/perf/kernel
bench=/home/z/kobra/scratch/perf/bench
base=/home/z/kobra/scratch/perf/baseline
out="$kdir/results/$session"
remote="/tmp/kernel/bench-$session"
job="/useremain/tmp/kernel/bench-$session"
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)

mkdir -p "$out"

# Local syntax checks before touching printer
python3 -m py_compile "$kdir/kernel_exp.py"
sh -n "$kdir/kernel-panel.sh"

cleanup_allowed=1
cleanup_remote() {
    if (( cleanup_allowed )); then
        "${ssh_cmd[@]}" "rm -rf '$remote' '$job'; rmdir /tmp/kernel /useremain/tmp/kernel 2>/dev/null || true" || true
    fi
}
trap cleanup_remote EXIT

echo "Staging tools & baseline app to printer ($remote, $job)..."
"${ssh_cmd[@]}" "set -e; rm -rf '$remote' '$job'; mkdir -p '$remote/tools' '$remote/baseline' '$job'"

tools=(bench_app.py bench_host.py fakemoon.py fbprobe.py panel_state.py panel_queue.py perfmon.py scenarios.py stage.py)
tar -cf - -C "$bench" -- "${tools[@]}" | "${ssh_cmd[@]}" "tar -xf - -C '$remote/tools'"
tar -cf - -C "$base" -- main.py moon.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote/baseline'"
tar -cf - -C "$kdir" -- kernel_exp.py kernel-panel.sh | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"

# Rewrite PID/log paths and link fonts using bench/stage.py
"${ssh_cmd[@]}" "ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$remote/baseline/fonts' && python -B '$remote/tools/stage.py' '$remote/baseline' '$remote' wrapper && chmod +x '$remote/kernel-panel.sh'"

echo "Enqueuing 'kernel' in /tmp/panel.next (flock /tmp)..."
"${ssh_cmd[@]}" "python -B '$remote/tools/panel_queue.py' enqueue kernel"

echo "Waiting for our turn in /tmp/panel.next..."
while true; do
    set +e
    "${ssh_cmd[@]}" "cd '$remote' && sh ./kernel-panel.sh '$job'" >"$out/runner.log" 2>&1
    rc=$?
    set -e
    if [[ $rc -eq 0 ]]; then
        echo "Panel slot finished successfully!"
        break
    elif [[ $rc -eq 75 || $rc -eq 255 ]]; then
        pos=$("${ssh_cmd[@]}" "echo -n 'LOCK='; cat /tmp/panel.lock/owner 2>/dev/null || echo FREE; echo -n ' | HEAD='; head -n 1 /tmp/panel.next 2>/dev/null || echo EMPTY; echo -n ' | LEN='; wc -l < /tmp/panel.next 2>/dev/null || echo 0" 2>/dev/null || echo "ssh_busy")
        echo "[$(date +%H:%M:%S)] Waiting (rc=$rc)... ($pos)"
        sleep 20
        continue
    else
        echo "Panel run exited with rc=$rc — collecting logs!" >&2
        tail -n 40 "$out/runner.log" >&2 || true
        break
    fi
done

echo "Collecting results to $out..."
"${ssh_cmd[@]}" "tar -cf - -C '$job' ." | tar -xf - -C "$out" || true
echo "Done collecting results (rc=$rc)."
exit $rc
