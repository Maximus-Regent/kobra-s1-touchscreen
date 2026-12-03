#!/usr/bin/env bash
# Source in WSL for the lead's owner-attended session. --prepare is host-only.
R3_ROOT=/home/z/kobra/scratch/perf/stockload/retirement
R3_DEPLOY=/home/z/kobra/scratch/deploy
R3_PYTHON=/home/z/.local/kobra-deploy-venv/bin/python3.11
R3_APP=/useremain/home/rinkhals/apps/90-kobra-ui
R3_REMOTE=/useremain/tmp/kobra-deploy
R3_LOCK=
R3_STAGED=
R3_DEPLOYED=
R3_BOOT_SENT=
R3_BOOTED=
R3_EMERGENCY_SENT=
R3_LAST_TAP=
R3_WAKE_OK=
R3_RESTARTED=

r3_abort() { printf 'ABORT: %s\n' "$*" >&2; return 1; }
r3_ssh() { ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra "$@"; }
r3_confirm() {
    local answer
    read -r -p "$1 [yes to continue] " answer && [[ $answer == yes ]]
}

r3_select_release() {
    local tag
    R3=$1
    R3_BUNDLE=
    PKG=
    read -r tag < "$R3/release-name" || return 1
    [[ $tag =~ ^[a-zA-Z0-9][a-zA-Z0-9._+-]*$ ]] || return 1
    R3_CANDIDATE=$tag-stock-retirement.tar.gz
    R3_RECOVERY=$tag-same-boot-recovery.tar.gz
    R3_CANDIDATE_SHA=$(awk -v name="$R3_CANDIDATE" '$2 == name {print $1}' "$R3/SHA256SUMS") || return 1
    R3_RECOVERY_SHA=$(awk -v name="$R3_RECOVERY" '$2 == name {print $1}' "$R3/SHA256SUMS") || return 1
    [[ $R3_CANDIDATE_SHA =~ ^[0-9a-f]{64}$ && $R3_RECOVERY_SHA =~ ^[0-9a-f]{64}$ ]] || return 1
    if [[ -f $R3/panel-kit/PKG ]]; then
        R3_BUNDLE=$R3/panel-kit
        read -r PKG < "$R3_BUNDLE/PKG" || return 1
        [[ $PKG == "$R3_BUNDLE/"* && -f $PKG && -f $PKG.sha256 ]] || return 1
    fi
}

r3_check_package() {
    "$R3_PYTHON" -B - "$R3_DEPLOY" "$1" "$2" "$3" <<'PY'
from importlib.util import cache_from_source
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])
from package import check_snapshot, skip
from tree import digest, extract, verify_tar_checksum

candidate, archive, destination = (Path(arg) for arg in sys.argv[2:])
verify_tar_checksum(archive)
destination.mkdir()
manifest = extract(archive, destination)
check_snapshot(candidate)
check_snapshot(destination)
expected = {}
generated = set()
for path in candidate.rglob('*'):
    relative = path.relative_to(candidate)
    if any(skip(part, False) for part in (relative, *relative.parents) if part.parts):
        continue
    expected[relative.as_posix()] = digest(path) if path.is_file() else None
    if path.suffix == '.py':
        bytecode = Path(cache_from_source(str(relative)))
        generated.update((bytecode.as_posix(), bytecode.parent.as_posix()))
payload = {name: item[1] for name, item in manifest.items() if name not in generated}
assert payload == expected, 'Deploy package inputs differ from the reviewed R3 tree'
assert generated <= manifest.keys(), 'Expected Python bytecode is absent'
print(f'Verified deploy manifest and {len(expected)} distributable R3 inputs')
PY
}

r3_prepare() {
    [[ -n ${R3_CANDIDATE:-} ]] || { r3_abort 'select a release evidence directory first'; return 1; }
    if [[ -n ${1:-} ]]; then
        R3_BUNDLE=$1
        mkdir "$R3_BUNDLE" || return 1
    else
        R3_BUNDLE=$(mktemp -d "$R3_ROOT/panel-kit-$(date -u +%Y%m%dT%H%M%SZ).XXXXXX") || return 1
    fi
    (
        set -euo pipefail
        tmp=$(mktemp -d /tmp/stockload-panel-package.XXXXXX)
        trap 'rm -rf -- "$tmp"' EXIT
        archive="$R3/$R3_CANDIDATE"
        printf '%s  %s\n' "$R3_CANDIDATE_SHA" "$archive" |
            sha256sum -c -
        tar -xzf "$archive" -C "$tmp"
        (cd "$tmp/app" && sha256sum --quiet -c ../SHA256SUMS)
        KOBRA_PYTHON311="$R3_PYTHON" bash "$R3_DEPLOY/build-package.sh" "$tmp/app" \
            --host-path /home/z/design-host/pylv --output-dir "$tmp/packages"
        packages=("$tmp"/packages/kobra-ui-*.tar)
        [[ ${#packages[@]} == 1 && -f ${packages[0]} ]]
        PKG=${packages[0]}
        r3_check_package "$tmp/app" "$PKG" "$tmp/verified"
        cp "$PKG" "$PKG.sha256" "$R3_BUNDLE/"
        printf '%s\n' "$R3_BUNDLE/${PKG##*/}" > "$R3_BUNDLE/PKG"
    ) 2>&1 | tee "$R3_BUNDLE/prepare.log"
    local build_status=${PIPESTATUS[0]}
    ((build_status == 0)) || { r3_abort 'package build or artifact comparison failed'; return 1; }
    read -r PKG < "$R3_BUNDLE/PKG" || return 1
    printf 'PKG=%s\n' "$PKG"
}

r3_preflight() {
    r3_ssh 'python - panel-standby' < "$R3/deploy-kit/reboot_guard.py"
}

r3_take_lock() {
    local token
    [[ -z $R3_LOCK ]] || { r3_abort 'this shell already owns a hold'; return 1; }
    token=$(r3_ssh 'flock -x /tmp sh -s' <<'SH'
set -eu
[ ! -e /tmp/panel.lock ] || { cat /tmp/panel.lock/owner >&2; exit 75; }
head=$(head -1 /tmp/panel.next 2>/dev/null || :)
case "$head" in
    ''|lead-retire-r3\ *) ;;
    *) echo "Panel FIFO headed by $head; wait at least 45 seconds before checking again" >&2; exit 75 ;;
esac
mkdir /tmp/panel.lock
token="lead-retire-r3 $(date +%s) $$"
printf '%s\n' "$token" > /tmp/panel.lock/owner || { rm -rf /tmp/panel.lock; exit 1; }
if [ -n "$head" ]; then
    sed -i '1d' /tmp/panel.next || { rm -rf /tmp/panel.lock; exit 1; }
    [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
fi
printf '%s\n' "$token"
SH
) || return 1
    [[ $token =~ ^lead-retire-r3\ [0-9]+\ [0-9]+$ ]] || return 1
    R3_LOCK=$token
}

r3_release_lock() {
    [[ $R3_LOCK =~ ^lead-retire-r3\ [0-9]+\ [0-9]+$ ]] || return 1
    r3_ssh "flock -x /tmp sh -s -- '$R3_LOCK'" <<'SH' || return 1
set -eu
[ "$(cat /tmp/panel.lock/owner)" = "$1" ]
rm -rf /tmp/panel.lock
SH
    R3_LOCK=
}

r3_locked() {
    [[ $R3_LOCK =~ ^lead-retire-r3\ [0-9]+\ [0-9]+$ ]] || return 1
    r3_ssh "test \"\$(cat /tmp/panel.lock/owner)\" = '$R3_LOCK'"
}

r3_stage() {
    [[ -f ${PKG:-} && -f $PKG.sha256 ]] || { r3_abort 'run r3_prepare first'; return 1; }
    (cd "$(dirname "$PKG")" && sha256sum -c "${PKG##*/}.sha256") || return 1
    printf '%s  %s\n' "$R3_RECOVERY_SHA" "$R3/$R3_RECOVERY" | sha256sum -c - || return 1
    r3_confirm 'Owner present at the panel and available for the full 30-minute session after upload?' ||
        { r3_abort 'DEFER; owner unavailable'; return 1; }
    r3_preflight && r3_take_lock || return 1
    if ! r3_ssh "mkdir -p '$R3_REMOTE'" ||
       ! scp -O -o BatchMode=yes "$R3/deploy-kit/"{deploy.sh,rollback.sh,transaction.py,journal.py,tree.py,printer_idle.py,stockload_idle.py,reboot_guard.py} \
           "$PKG" "$PKG.sha256" "$R3/$R3_RECOVERY" "$R3/promote-recovery.sh" "kobra:$R3_REMOTE/"; then
        r3_release_lock || printf 'Staging lock still needs attention\n' >&2
        r3_abort 'upload failed before the timer'
        return 1
    fi
    r3_release_lock || return 1
    R3_STAGED=yes
    printf 'Staged on flash. The session timer has not started.\n'
}

r3_wait_result() {
    local run=$1 limit=$2 kind=$3
    [[ $run =~ ^/useremain/tmp/kobra-deploy/run-[a-zA-Z0-9_-]+$ && $limit =~ ^[0-9]+$ ]] || return 1
    if ! r3_ssh "sh -s -- '$run' '$limit'" > "$R3_BUNDLE/$kind-result.json" <<'SH'
set -eu
deadline=$(($(date +%s) + $2))
until [ -s "$1/result.json" ]; do
    [ "$(date +%s)" -lt "$deadline" ] || exit 124
    sleep 3
done
cat "$1/result.json"
SH
    then
        r3_ssh "cat '$run/run.log'" > "$R3_BUNDLE/$kind-run.log" || :
        r3_abort "$kind result unavailable or timed out; check $run and do not reboot"
        return 1
    fi
    r3_ssh "cat '$run/run.log'" > "$R3_BUNDLE/$kind-run.log" || return 1
    python3 - "$R3_BUNDLE" "$kind" <<'PY'
from pathlib import Path
import json
import sys

root, kind = Path(sys.argv[1]), sys.argv[2]
result = json.loads((root / f'{kind}-result.json').read_text())
log = (root / f'{kind}-run.log').read_text()
if result.get('status') != 'ok' or 'automatic rollback' in log.lower():
    sys.exit(f'ABORT: failed {kind} or automatic rollback; no reboot. See {root}')
print(log.rstrip())
PY
}

r3_deploy() {
    [[ $R3_STAGED == yes && -z $R3_DEPLOYED && -z $R3_BOOT_SENT ]] || return 1
    r3_confirm 'Owner still present for 30 minutes and other panel tracks held out through boot?' ||
        { r3_abort 'DEFER; owner or panel reservation unavailable'; return 1; }
    r3_preflight || return 1
    R3_START=$(date +%s)
    R3_PRE_BOOT=$(r3_ssh 'cat /proc/sys/kernel/random/boot_id') || return 1
    r3_ssh "cd '$R3_REMOTE' && sh rollback.sh --list" > "$R3_BUNDLE/builds-before.txt" || return 1
    PRE_BUILD=$(sed -n 's/^Active build: //p' "$R3_BUNDLE/builds-before.txt")
    [[ $PRE_BUILD =~ ^[0-9]+$ ]] || return 1
    printf '%s\n' "$PRE_BUILD" > "$R3_BUNDLE/PRE_BUILD"
    local name reply
    name=${PKG##*/}
    [[ $name =~ ^kobra-ui-[0-9TZ]+\.tar$ ]] || return 1
    reply=$(r3_ssh "cd '$R3_REMOTE' && sh deploy.sh '$name'") ||
        { r3_abort 'deploy did not start; no reboot'; return 1; }
    deploy_run=$(sed -n 's/^Trial started in background\. Results: //p' <<< "$reply")
    r3_wait_result "$deploy_run" 240 deploy || return 1
    r3_ssh "cd '$R3_REMOTE' && sh rollback.sh --list" > "$R3_BUNDLE/builds-after.txt" || return 1
    grep -q "^Build $PRE_BUILD  " "$R3_BUNDLE/builds-after.txt" ||
        { r3_abort 'verified pre-retirement build is not retained; no reboot'; return 1; }
    R3_DEPLOYED=yes
    printf 'Warm deployment passed; verified rollback build %s\n' "$PRE_BUILD"
}

r3_wait_boot() {
    local old=$1 new deadline=$((SECONDS + 180))
    while ((SECONDS < deadline)); do
        new=$(r3_ssh 'cat /proc/sys/kernel/random/boot_id' 2>/dev/null) || new=
        if [[ $new =~ ^[a-f0-9-]{36}$ && $new != "$old" ]]; then
            R3_BOOT_ID=$new
            R3_SSH_UP=$(date +%s)
            R3_LOCK=
            printf '%s\n' "$R3_BOOT_ID" > "$R3_BUNDLE/boot-id"
            return 0
        fi
        sleep 8
    done
    r3_abort 'no verified new boot ID; do not repeat the reboot'
}

r3_boot() {
    [[ $R3_DEPLOYED == yes && -z $R3_BOOT_SENT ]] || return 1
    r3_confirm 'Owner present and lead authorizes the one planned cold reboot?' || return 1
    r3_take_lock || return 1
    [[ $(r3_ssh 'cat /proc/sys/kernel/random/boot_id') == "$R3_PRE_BOOT" ]] ||
        { r3_abort 'unexpected boot ID; no reboot'; return 1; }
    R3_BOOT_SENT=yes
    local status=0
    r3_ssh "sh -s -- '$R3_LOCK'" <<'SH' || status=$?
set -eu
[ "$(cat /tmp/panel.lock/owner)" = "$1" ] && [ ! -s /tmp/panel.next ]
cd /useremain/home/rinkhals/apps/90-kobra-ui
for marker in .keep-stock-ui .skip-once .no-auto-reboot; do
    if [ -e "$marker" ] || [ -L "$marker" ]; then echo "ABORT: $marker exists" >&2; exit 1; fi
done
python reboot_guard.py hold-arm
python reboot_guard.py reboot panel "$$"
status=$?
exit "$status"
SH
    if ((status != 0 && status != 255)); then
        r3_abort 'planned reboot refused; do not retry; inspect the hold and stock markers'
        return 1
    fi
    r3_wait_boot "$R3_PRE_BOOT" && r3_take_lock || return 1
    R3_BOOTED=yes
    r3_ssh "cd '$R3_APP' && python reboot_guard.py hold-check"
}

r3_cold_home() {
    [[ $R3_BOOTED == yes ]] && r3_locked || return 1
    local answer remaining=$((R3_SSH_UP + 120 - $(date +%s)))
    ((remaining > 0)) || { r3_abort 'owner did not confirm lit Home within 120 seconds of SSH'; return 1; }
    read -r -t "$remaining" -p 'Owner: lit readable Home and Settings → Home worked? Reply yes immediately after the last tap: ' answer &&
        [[ $answer == yes ]] || { r3_abort 'lit Home not confirmed'; return 1; }
    R3_LAST_TAP=$(date +%s)
    printf 'Last tap recorded. Do not touch for 180 seconds.\n'
}

r3_last_tap() {
    [[ -n $R3_LAST_TAP && -z $R3_WAKE_OK ]] && r3_locked || return 1
    r3_confirm 'Owner: did the last tap just happen, with Home now showing?' || return 1
    R3_LAST_TAP=$(date +%s)
    printf 'Last tap recorded. Do not touch for 180 seconds.\n'
}

r3_dim_wake() {
    r3_locked && [[ -n $R3_LAST_TAP ]] || return 1
    local wait=$((R3_LAST_TAP + 180 - $(date +%s)))
    if ((wait > 0)); then sleep "$wait"; fi
    r3_confirm 'Owner: did Home visibly dim, then brighten on touch and respond to navigation?' ||
        { r3_abort 'dim/wake did not pass'; return 1; }
    R3_WAKE_OK=yes
}

r3_restart() {
    r3_locked && [[ $R3_WAKE_OK == yes ]] && r3_preflight || return 1
    r3_ssh "sh -s -- '$R3_LOCK' '$R3_BOOT_ID'" <<'SH' || return 1
set -eu
[ "$(cat /tmp/panel.lock/owner)" = "$1" ]
[ "$(cat /proc/sys/kernel/random/boot_id)" = "$2" ]
cd /useremain/home/rinkhals/apps/90-kobra-ui
python reboot_guard.py hold-check
sh app.sh stop
sh app.sh start
SH
    R3_RESTARTED=yes
}

r3_health() {
    local mode=${1:-retired}
    [[ $mode == retired || $mode == recovery ]] || return 1
    r3_locked || return 1
    r3_ssh "python - '$mode'" <<'PY'
from pathlib import Path
import os
import re
import subprocess
import sys
from urllib.request import ProxyHandler, build_opener

def check_app_log(tmp, pid):
    chunks = []
    for name in ('kobra-ui.log.1', 'kobra-ui.log'):
        try:
            chunks.append((tmp / name).read_text(errors='replace'))
        except FileNotFoundError:
            continue
    log = '\n'.join(chunks)
    starts = list(re.finditer(rf'^.*touch grabbed pid={pid}\r?$', log, re.MULTILINE))
    assert starts, 'No touch-grab record for this PID'
    assert 'Using normal rail navigation' not in log[starts[-1].end():], (
        'Snapshot navigation unavailable for this launch; use the recovery path')


app = '/useremain/home/rinkhals/apps/90-kobra-ui'
live = {}
mains = []
stock_states = []
for proc in Path('/proc').iterdir():
    if not proc.name.isdecimal():
        continue
    try:
        state = (proc / 'stat').read_text(errors='replace').rsplit(') ', 1)[1].split()[0]
        if state == 'Z':
            continue
        comm = (proc / 'comm').read_text().strip()
        if comm == 'K3SysUi':
            stock_states.append(state)
        argv = (proc / 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
        live.setdefault(comm, []).append((proc, argv))
        if any(arg.rsplit(b'/', 1)[-1] == b'main.py' for arg in argv):
            mains.append(proc)
    except (OSError, IndexError):
        continue
assert not stock_states or (sys.argv[1] == 'recovery' and stock_states == ['T']), (
    f'Unexpected K3SysUi states: {stock_states}')
assert len(mains) == 1 and os.readlink(mains[0] / 'cwd') == app, 'Expected a sole deployed main.py'
pid = mains[0].name
devices = set()
for fd in (mains[0] / 'fd').iterdir():
    try:
        devices.add(os.readlink(fd))
    except OSError:
        pass
assert {'/dev/input/event0', '/dev/dri/card0'} <= devices, 'Missing touch or KMS device handle'
check_app_log(Path('/tmp'), pid)
assert all(live.get(name) for name in ('gklib', 'gkapi', 'wpa_supplicant', 'mjpg_streamer')), 'Required worker missing'
assert any(b'wlan0' in argv or b'-iwlan0' in argv for _, argv in live.get('udhcpc', ())), 'DHCP worker missing'
assert any(arg.endswith(b'mdns_responder.py') for entries in live.values() for _, argv in entries for arg in argv), 'mDNS responder missing'
wpa = subprocess.check_output(['wpa_cli', '-i', 'wlan0', 'status'], text=True, timeout=3)
assert 'wpa_state=COMPLETED' in wpa.splitlines(), 'Wi-Fi association missing'
network = subprocess.check_output(['ifconfig', 'wlan0'], text=True, timeout=3)
assert 'inet addr:' in network, 'wlan0 lacks IPv4'
with build_opener(ProxyHandler({})).open('http://127.0.0.1:8080/?action=snapshot', timeout=3) as camera:
    assert camera.read(2) == b'\xff\xd8', 'Camera snapshot is not a JPEG'
mem = next(line for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
assert int(mem.split()[1]) > 60 * 1024, mem
stock = 'stock absent' if not stock_states else 'stock suspended'
print(f'Sole deployed PID {pid}; KMS and the touch grab recorded; {stock}')
print('Wi-Fi associated, IPv4 and DHCP present; gklib/gkapi, mDNS responder and JPEG camera present')
print(mem)
for line in Path('/tmp/kobra-ui.out').read_text(errors='replace').splitlines():
    if any(tag in line for tag in ('retired paused K3SysUi', 'backlight before init',
                                  'MemAvailable before', 'same-boot Wi-Fi')):
        print(line)
PY
    local health_status=$?
    ((health_status == 0)) || return "$health_status"
    r3_preflight
}

r3_hold_status() {
    r3_locked || return 1
    r3_ssh "sh -s -- '$R3_APP'" <<'SH'
for marker in "$1/.keep-stock-ui" "$1/.skip-once" "$1/.no-auto-reboot" /tmp/kobra-ui.recovery; do
    if [ -e "$marker" ] || [ -L "$marker" ]; then
        ls -ld "$marker"
    else
        printf 'Absent: %s\n' "$marker"
    fi
done
SH
}

r3_finish() {
    [[ $R3_RESTARTED == yes ]] && r3_hold_status || return 1
    [[ $(r3_ssh 'cat /proc/sys/kernel/random/boot_id') == "$R3_BOOT_ID" ]] || return 1
    r3_confirm 'Owner confirms warm lit Home; all hardware checks passed and scheduled stock markers accounted for?' ||
        return 1
    r3_ssh "cd '$R3_APP' && rm -f .no-auto-reboot" || return 1
    r3_release_lock || return 1
    printf 'PASS\n' | tee "$R3_BUNDLE/outcome"
}

r3_dropout() {
    [[ $R3_DEPLOYED == yes ]] && r3_locked || return 1
    r3_confirm 'Owner left; no failure was observed and the current app is running?' || return 1
    r3_ssh "touch '$R3_APP/.keep-stock-ui' && rm -f '$R3_APP/.no-auto-reboot'" || return 1
    r3_release_lock || return 1
    printf 'INCONCLUSIVE: owner unavailable; current app retained, stock kept next boot\n' |
        tee "$R3_BUNDLE/outcome"
}

r3_sameboot_recovery() {
    r3_locked && r3_preflight || return 1
    r3_confirm 'Owner present and same-boot recovery authorized; candidate supervisor/backlight usable?' || return 1
    r3_ssh "sh -s -- '$R3_LOCK' '$R3_RECOVERY' '$R3_RECOVERY_SHA'" <<'SH'
set -eu
[ "$(cat /tmp/panel.lock/owner)" = "$1" ]
app=/useremain/home/rinkhals/apps/90-kobra-ui
staged=/useremain/tmp/kobra-deploy
cd "$staged"
printf '%s  %s\n' "$3" "$2" | sha256sum -c -
sh "$app/app.sh" stop
sh "$staged/promote-recovery.sh" "$app" "$staged/$2"
sh "$app/app.sh" start
SH
}

r3_emergency_stock() {
    r3_locked && [[ $R3_BOOTED == yes && -z $R3_EMERGENCY_SENT ]] && r3_preflight || return 1
    r3_confirm 'Same-boot recovery unavailable; owner present and lead explicitly authorizes emergency SECOND reboot?' ||
        return 1
    R3_EMERGENCY_SENT=yes
    local before status=0
    before=$(r3_ssh 'cat /proc/sys/kernel/random/boot_id') || return 1
    r3_ssh "sh -s -- '$R3_LOCK'" <<'SH' || status=$?
set -eu
[ "$(cat /tmp/panel.lock/owner)" = "$1" ] && [ ! -s /tmp/panel.next ]
cd /useremain/tmp/kobra-deploy
python reboot_guard.py panel-standby
. /useremain/rinkhals/.current/tools.sh
disable_app 90-kobra-ui
if [ "$(is_app_enabled 90-kobra-ui)" != 0 ]; then
    enable_app 90-kobra-ui
    exit 1
fi
if python reboot_guard.py reboot normal "$$"; then
    exit 0
fi
enable_app 90-kobra-ui
exit 1
SH
    ((status == 0 || status == 255)) || { r3_abort 'emergency reboot refused'; return 1; }
    r3_wait_boot "$before" && r3_take_lock || return 1
    r3_confirm 'Owner sees lit stock and Wi-Fi is connected?' && R3_STOCK_LIT=yes
}

r3_terminal_rollback() {
    r3_locked && r3_preflight && [[ $R3_DEPLOYED == yes && $PRE_BUILD =~ ^[0-9]+$ ]] || return 1
    if [[ $R3_EMERGENCY_SENT == yes && ${R3_STOCK_LIT:-} != yes ]]; then
        r3_abort 'stock is not confirmed after the emergency boot'
        return 1
    fi
    r3_ssh 'ps | grep "[K]3SysUi" && wpa_cli -i wlan0 status | grep -qx wpa_state=COMPLETED' || return 1
    r3_confirm "Owner present; K3SysUi present, and terminal restore of build $PRE_BUILD authorized?" || return 1
    r3_release_lock || return 1
    local reply run
    reply=$(r3_ssh "cd '$R3_REMOTE' && sh rollback.sh --to '$PRE_BUILD'") || return 1
    run=$(sed -n 's/^Trial started in background\. Results: //p' <<< "$reply")
    r3_wait_result "$run" 240 rollback || return 1
    grep -Fq "Rollback complete. Active build $PRE_BUILD." "$R3_BUNDLE/rollback-run.log" || return 1
    r3_confirm 'Owner sees lit Home on the restored pre-retirement app?' || return 1
    printf 'RESTORED pre-retirement build %s\n' "$PRE_BUILD" | tee "$R3_BUNDLE/outcome"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    if [[ ${1:-} == --prepare && -n ${2:-} ]]; then
        r3_select_release "$2" && r3_prepare "${3:-}"
    else
        printf 'Source this script with a release directory. --prepare RELEASE_DIR builds locally only.\n'
    fi
elif [[ -n ${1:-} ]]; then
    r3_select_release "$1"
fi
