#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
label=${PANEL_L8_RUN:-panel-l8}
[[ $label =~ ^panel-(l8|design)(-[a-z0-9-]+)?$ ]]
out=$root/evidence/$label
archive=$out/payload.tar
remote=/useremain/tmp/integ
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
mkdir -p "$out"

if [[ ${1:-} == --prepare ]]; then
    stage=$(mktemp -d "$out/stage.XXXXXX")
    python3 -B stage-panel-l8.py "$stage"
    if [[ -f "$stage/combined-tab-memory" || -f "$stage/live-tabs" ]]; then
        # DrvFS presents permissive modes even after chmod. Set the deploy mode in the archive.
        python3 -B - "$stage" "$archive.next" <<'PYTAR'
import sys
import tarfile

def permission(member):
    if member.name == './l8-kms/hero_tint_worker':
        member.mode = 0o755
    return member

with tarfile.open(sys.argv[2], 'w', format=tarfile.GNU_FORMAT) as archive:
    archive.add(sys.argv[1], arcname='.', filter=permission)
PYTAR
    else
        tar -cf "$archive.next" -C "$stage" .
    fi
    mv "$archive.next" "$archive"
    printf '%s\n' "$stage" > "$out/STAGE"
    sha256sum "$archive" > "$out/payload.sha256"
    printf 'Prepared local archive %s\n' "$archive"
    exit
fi

if [[ ${1:-} == --dry-run ]]; then
    sha256sum -c "$out/payload.sha256"
    dry_dir=$(mktemp -d "$out/rehearsal.XXXXXX")
    dry_runtime=$(mktemp -d /tmp/kobra-l8-rehearsal.XXXXXX)
    dry_status=0
    if tar -tf "$archive" ./tools/panel_design.py >/dev/null 2>&1; then
        /home/z/venv-design/bin/python -B panel-design-dry.py "$archive" "$dry_runtime/run" |& tee "$dry_dir/session.log" || dry_status=$?
    else
        /home/z/venv-design/bin/python -B panel-l8-dry.py "$archive" "$dry_runtime/run" "${2:-l8}" |& tee "$dry_dir/session.log" || dry_status=$?
    fi
    tar --exclude=input.fifo --exclude='frame-*' --exclude=cache --exclude=hero --exclude=boot-assets \
        -cf - -C "$dry_runtime" . | tar -xf - -C "$dry_dir"
    rm -r -- "$dry_runtime"
    exit "$dry_status"
fi

[[ ${1:-} == --run && -f $archive ]]
sha256sum -c "$out/payload.sha256"
design_capture=0
if tar -tf "$archive" ./tools/panel_design.py >/dev/null 2>&1; then design_capture=1; fi
exec 9>/tmp/kobra-integ-panel.run
flock -n 9
test ! -e "$out/COMPLETED"

base_nice=${PANEL_L8_BASE_NICE:-10}
ui_nice=${UI_NICE:-10}
third_nice=${PANEL_L8_THIRD_NICE:-0}
for priority in "$base_nice" "$ui_nice" "$third_nice"; do [[ $priority =~ ^([0-9]|1[0-9])$ ]]; done
third_source=${PANEL_L8_THIRD_SOURCE:-auto}
[[ $third_source == auto || $third_source == l8 || $third_source == l8-kms ]]
followup_arg=
if [[ ${PANEL_L8_FOLLOWUP:-0} == 1 ]]; then followup_arg=--followup; fi
idle_arg=
if [[ ${PANEL_L8_IDLE_ATTRIBUTION:-0} == 1 ]]; then idle_arg=--idle-attribution; fi

"${ssh_cmd[@]}" 'set -e
    ! grep -Eq "^(BROKEN )?integ " /tmp/panel.lock/owner 2>/dev/null
    grep -q "^integ " /tmp/panel.next 2>/dev/null || printf "integ %s\n" "$(date +%s)" >> /tmp/panel.next'
echo 'integ is queued for the L8 combined hold'
while :; do
    # One lightweight shell-only poll every 45 seconds. No remote Python before the lock.
    if panel=$("${ssh_cmd[@]}" 'printf "owner="; cat /tmp/panel.lock/owner 2>/dev/null || printf "\n"; printf "head="; head -1 /tmp/panel.next 2>/dev/null || true'); then
        printf '%s\n' "$panel"
        if [[ $panel == $'owner=\nhead=integ '* ]]; then
            status=0
            reservation=$("${ssh_cmd[@]}" 'sh -s' <<'REMOTE'
set -eu
read -r head stamp < /tmp/panel.next
[ "$head" = integ ] || exit 75
stock=$(ps | awk '$5 ~ /(^|\/)K3SysUi$/ {print $1; exit}')
[ -n "$stock" ] || { echo 'K3SysUi missing; stopping before lock' >&2; exit 1; }
read -r _ _ state _ < "/proc/$stock/stat"
[ "$state" = T ] || { echo 'K3SysUi is not paused; stopping before lock' >&2; exit 1; }
[ "$(awk '$1=="MemAvailable:" {print $2; exit}' /proc/meminfo)" -gt 71680 ] || exit 75
mkdir /tmp/panel.lock 2>/dev/null || exit 75
stamp=$(date +%s)
printf 'integ %s\n' "$stamp" > /tmp/panel.lock/owner
if ! read -r head _ < /tmp/panel.next || [ "$head" != integ ]; then
    rm -rf /tmp/panel.lock
    exit 75
fi
sed -i '1d' /tmp/panel.next
[ -s /tmp/panel.next ] || rm -f /tmp/panel.next
printf '%s %s\n' "$stamp" "$stock"
REMOTE
) || status=$?
            if (( status == 0 )); then break; fi
            if (( status != 75 )); then exit "$status"; fi
        elif [[ $panel == *$'\nhead=' || $panel == *$'\nhead=\n' ]]; then
            echo 'FIFO entry disappeared before acquisition' >&2
            exit 1
        fi
    fi
    sleep 45
done

read -r stamp stock <<< "$reservation"
[[ $stamp =~ ^[0-9]+$ && $stock =~ ^[0-9]+$ ]]
owner="integ $stamp"
job="$remote/l8-$stamp"
if [[ $third_source == auto ]]; then
    third_source=l8
    report=../perf/kms-tune/REPORT.md
    staged_patch=$(cat "$out/STAGE")/kms-tune.diff
    if [[ -f $staged_patch ]] && cmp -s "$staged_patch" ../perf/kms-tune/PATCH-INTEG.diff &&
        grep -E '^\| Home↔Files slide missed vblanks' "$report" | grep -qv Pending; then
        third_source=l8-kms
    fi
fi
if (( design_capture )); then
    entry=panel_design.py
    lease=455
    if tar -tf "$archive" ./tools/panel_performance.py >/dev/null 2>&1; then entry=panel_performance.py; fi
    if tar -tf "$archive" ./tools/panel_adaptive.py >/dev/null 2>&1; then
        entry=panel_adaptive.py
        lease=700
    fi
    if tar -tf "$archive" ./tools/panel_idle_compare.py >/dev/null 2>&1; then
        entry=panel_idle_compare.py
        lease=580
    fi
    if tar -tf "$archive" ./production-rail >/dev/null 2>&1; then lease=345; fi
    if tar -tf "$archive" ./combined-tab-memory >/dev/null 2>&1; then
        entry=panel_adaptive.py
        lease=890
    fi
    if [[ $lease == 345 ]]; then
        echo 'Production defaults, nice=0, six taps per rail destination'
    else
        echo "Integrated design archive entry $entry"
    fi | tee "$out/arms.txt"
    invocation="remaining=\$(( $lease - (\$(date +%s) - $stamp) ))
    [ \"\$remaining\" -gt 45 ]
    timeout -t \"\$remaining\" python -B '$job/tools/$entry' '$owner' '$stock'"
else
    printf 'A READY nice=%s, B L8 nice=%s, C %s nice=%s\n' "$base_nice" "$ui_nice" "$third_source" "$third_nice" | tee "$out/arms.txt"
    invocation="nohup python -B '$job/tools/panel_l8.py' '$owner' '$stock' \
        --base-nice '$base_nice' --ui-nice '$ui_nice' --third-nice '$third_nice' --third-source '$third_source' $followup_arg $idle_arg"
fi
status=0
"${ssh_cmd[@]}" "set -eu
    lock=/tmp/panel.lock
    [ \"\$(cat \"\$lock/owner\")\" = '$owner' ]
    cleanup() {
        if [ \"\$(cat \"\$lock/owner\" 2>/dev/null)\" = '$owner' ]; then
            if [ -f '$job/restored' ] || [ ! -e '$job/swap-started' ]; then
                rm -rf \"\$lock\"
            else
                printf 'BROKEN %s\n' '$owner' > \"\$lock/owner\"
            fi
        fi
    }
    trap cleanup EXIT
    test ! -L '$remote'; test ! -L /tmp/integ
    test ! -e '$job'
    mkdir -p '$job'
    tar -xf - -C '$job'
    $invocation </dev/null > '$job/runner.log' 2>&1" < "$archive" || status=$?

if (( status == 255 )); then
    echo 'SSH connection lost during hold. Keep the lock in place and check for restoration.' >&2
    exit "$status"
fi
"${ssh_cmd[@]}" "if [ -d '$job' ]; then cd '$job'; set -- runner.log; 
    for file in metrics.jsonl symbols.log restore.log bench-results design-captures restored \
      perf-summary.json perf-memory.jsonl fade-frames.jsonl design-run/press-files \
      design-run/app.out design-run/app.log design-run/kms-restore.log design-run/boot.log \
      design-run/boot.receipt design-run/posts.log design-run/files-stages.jsonl \
      design-run/tint-worker-rss.json design-run/rail design-run/fade design-run/fade-trace.jsonl \
      dmesg-before.txt dmesg-after.txt adaptive-pressure.jsonl design-run/supervisor.log \
      design-run/supervised-visible.jsonl design-run/lean-observed.json \
      design-run/smaps-rich.txt design-run/smaps-lean.txt \
      design-run/smaps-lean-fast.txt design-run/smaps-lean-settled.txt \
      design-run/A-rail design-run/B-rail design-run/A-fade design-run/B-fade \
      design-run/A-production design-run/B-production design-run/production \
      design-run/A-fade-trace.jsonl design-run/B-fade-trace.jsonl \
      design-run/production-transitions.jsonl design-run/release-cut design-run/fade-fade \
      design-run/art design-run/python-control design-run/python-control-transitions.jsonl design-run/trace design-run/trace-transitions.jsonl \
      design-run/fade-fade-trace.jsonl; \
      do [ ! -e \"\$file\" ] || set -- \"\$@\" \"\$file\"; done;
    tar -cf - \"\$@\"; fi" | tar -xf - -C "$out" || status=1
if [[ -f $out/runner.log ]]; then tail -25 "$out/runner.log"; fi
if [[ -f $out/restored ]]; then
    "${ssh_cmd[@]}" "rm -rf '$job'"
    touch "$out/COMPLETED"
fi
exit "$status"
