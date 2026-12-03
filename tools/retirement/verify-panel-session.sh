#!/usr/bin/env bash
# Host-only wrapper rehearsal. Every remote command runs in a disposable fixture.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/panel-session.sh" "${1:-}"
bash -n "$R3_ROOT/panel-session.sh"
if [[ -n ${1:-} ]]; then
    (cd "$R3" && sha256sum -c SHA256SUMS)
    (cd "$R3_BUNDLE" && sha256sum -c "${PKG##*/}.sha256")
    printf 'PASS session selected matching release candidate, recovery archive, and deploy tar\n'
fi
python3 -B - "$R3_ROOT/panel-session.sh" <<'PY'
from pathlib import Path
import re
import subprocess
import sys

source = Path(sys.argv[1]).read_text()
for body in re.findall(r"<<'SH'[^\n]*\n(.*?)\nSH\n", source, re.S):
    subprocess.run(['dash', '-n'], input=body, text=True, check=True)
for body in re.findall(r"<<'PY'[^\n]*\n(.*?)\nPY\n", source, re.S):
    compile(body, '<panel helper>', 'exec')
print('PASS Bash, remote shell, and Python syntax')

from tempfile import TemporaryDirectory

block = re.search(r'def check_app_log\(.*?(?=\n\n\n)', source, re.S).group()
namespace = {'re': re}
exec(block, namespace)
check_app_log = namespace['check_app_log']
with TemporaryDirectory() as temp:
    tmp = Path(temp)
    (tmp / 'kobra-ui.log.1').write_text('Using normal rail navigation: previous launch\n')
    (tmp / 'kobra-ui.log').write_text('touch grabbed pid=42\nhome rendered\n')
    check_app_log(tmp, '42')
    (tmp / 'kobra-ui.log.1').write_text('touch grabbed pid=42\nUsing normal rail navigation: current launch\n')
    (tmp / 'kobra-ui.log').write_text('home rendered\n')
    try:
        check_app_log(tmp, '42')
    except AssertionError as error:
        assert 'Snapshot navigation unavailable' in str(error)
    else:
        raise AssertionError('Panel health accepted a fresh navigation fallback')
print('PASS panel health rejects a current fallback across log rotation and ignores a stale fallback')
PY

fixture=$(mktemp -d /tmp/stockload-panel-test.XXXXXX)
trap 'rm -rf -- "$fixture"' EXIT
mkdir "$fixture"/{bundle,run,app,bin}
R3_BUNDLE=$fixture/bundle
R3_APP=$fixture/app
R3_PRE_BOOT=00000000-0000-0000-0000-000000000001
R3_STAGED=yes
PKG=$fixture/kobra-ui-20261203T042048548745Z.tar
run=/useremain/tmp/kobra-deploy/run-test
export TEST_APP=$fixture/app
cat > "$fixture/bin/python" <<'SH'
#!/bin/sh
case "$2" in
    hold-arm) touch "$TEST_APP/.no-auto-reboot";;
    reboot) touch "$TEST_APP/reboot-requested";;
    *) exit 1;;
esac
SH
chmod +x "$fixture/bin/python"
export PATH="$fixture/bin:$PATH"

r3_ssh() {
    local command=$1
    case "$command" in
        "cat /proc/sys/kernel/random/boot_id")
            printf '%s\n' "$R3_PRE_BOOT";;
        *'sh rollback.sh --list')
            printf 'Active build: 7\nBuild 7  pre-retirement\n';;
        *'sh deploy.sh '*)
            printf 'Trial started in background. Results: %s\n' "$run";;
        "sh -s -- '$run' "*)
            local limit=${command##* }
            sh -s -- "$fixture/run" "${limit//\'/}";;
        "cat '$run/run.log'")
            cat "$fixture/run/run.log";;
        'flock -x /tmp sh -s'*|'sh -s -- '*)
            local rewritten
            rewritten=${command/flock -x \/tmp /flock -x "$fixture" }
            sed -e "s@/tmp/panel\.@$fixture/panel.@g" \
                -e "s@/useremain/home/rinkhals/apps/90-kobra-ui@$fixture/app@g" |
                sh -c "$rewritten";;
        'test "'*|'touch '*)
            sh -c "${command/\/tmp\/panel.lock/$fixture/panel.lock}";;
        *) printf 'Unexpected fixture command: %s\n' "$command" >&2; return 99;;
    esac
}
r3_preflight() { :; }
expect_failure() {
    if "$@"; then
        printf 'Expected %s to fail\n' "$1" >&2
        return 1
    fi
}

printf 'other 1\nlead-retire-r3 2\n' > "$fixture/panel.next"
expect_failure r3_take_lock
[[ ! -e $fixture/panel.lock && $(head -n 1 "$fixture/panel.next") == 'other 1' ]]
printf 'lead-retire-r3 2\nother 3\n' > "$fixture/panel.next"
r3_take_lock
r3_locked
[[ $(cat "$fixture/panel.next") == 'other 3' ]]
token=$R3_LOCK
R3_LOCK='lead-retire-r3 123 123'
expect_failure r3_release_lock
[[ $(cat "$fixture/panel.lock/owner") == "$token" ]]
R3_LOCK=$token
r3_release_lock
[[ ! -e $fixture/panel.lock ]]
rm "$fixture/panel.next"
printf 'PASS FIFO head, next waiter, and whole-token release protection\n'

printf 'Warm deployment completed\n' > "$fixture/run/run.log"
(sleep 0.2; printf '{"status":"ok"}\n' > "$fixture/run/result.json") &
r3_wait_result "$run" 5 delay
rm "$fixture/run/result.json"
expect_failure r3_wait_result "$run" 0 timeout
printf 'PASS result waits for delayed file and timeout returns to caller\n'

printf '{"status":"failed"}\n' > "$fixture/run/result.json"
expect_failure r3_deploy <<< yes
expect_failure r3_boot <<< yes
printf '{"status":"ok"}\n' > "$fixture/run/result.json"
printf 'Automatic rollback verified\n' > "$fixture/run/run.log"
expect_failure r3_deploy <<< yes
expect_failure r3_boot <<< yes
[[ -z $R3_BOOT_SENT && ! -e $fixture/app/reboot-requested ]]
printf 'PASS failed deploy and automatic rollback cannot reach reboot\n'

printf 'Warm deployment completed\n' > "$fixture/run/run.log"
r3_deploy <<< yes
[[ $R3_DEPLOYED == yes && $PRE_BUILD == 7 ]]
for marker in .skip-once .keep-stock-ui; do
    touch "$fixture/app/$marker"
    expect_failure r3_boot <<< yes
    [[ ! -e $fixture/app/.no-auto-reboot && ! -e $fixture/app/reboot-requested ]]
    rm "$fixture/app/$marker"
    r3_release_lock
    R3_BOOT_SENT=
done
printf 'PASS stock markers refuse reboot before hold-arm\n'

r3_take_lock
touch "$fixture/app/.no-auto-reboot"
printf 'running app\n' > "$fixture/app/current-app"
r3_dropout <<< yes
[[ -f $fixture/app/.keep-stock-ui && ! -e $fixture/app/.no-auto-reboot ]]
[[ ! -e $fixture/panel.lock && ! -e $fixture/app/reboot-requested ]]
[[ $(cat "$fixture/app/current-app") == 'running app' ]]
grep -q '^INCONCLUSIVE:' "$R3_BUNDLE/outcome"
printf 'PASS owner dropout keeps the running app and releases the hold\n'
