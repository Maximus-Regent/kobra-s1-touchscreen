#!/bin/bash
# The archived panel payload is immutable after its successful local dry run.
set -euo pipefail
out=$(realpath "${1:?pass the result directory with the panel payload}")
if [[ ${LVGLBUILD_DISPATCH_DRY_RUN:-0} != 1 ]]; then
    sha256sum --strict --status -c "$out/dry-run.sha256"
fi
remote=/useremain/tmp/lvglbuild
runtime=/tmp/lvglbuild
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
exec 9>"$out/waiter.lock"
flock -n 9
owner=
release_failed_stage() {
    if [[ -n $owner ]]; then
        "${ssh_cmd[@]}" "if [ \"\$(cat /tmp/panel.lock/owner 2>/dev/null)\" = '$owner' ]; then
            rm -rf '$remote' '$runtime' /tmp/panel.lock; fi"
    fi
}
trap release_failed_stage EXIT

acquire() {
    "${ssh_cmd[@]}" 'sh -s' <<'SH'
set -eu
queue=/tmp/panel.next
lock=/tmp/panel.lock
if ! ps | awk '/[K]3SysUi/ && $0 !~ /awk/ { found=1 } END { exit !found }'; then
    echo 'K3SysUi missing; tell the lead' >&2
    exit 88
fi
grep -q '^lvglbuild ' "$queue" 2>/dev/null ||
    printf 'lvglbuild %s\n' "$(date +%s)" >> "$queue"
read -r first stamp < "$queue"
current=$(cat "$lock/owner" 2>/dev/null || true)
if [ "$first" != lvglbuild ] || [ -d "$lock" ]; then
    printf 'WAIT head=%s owner=%s\n' "$first" "$current"
    exit
fi
if ! mkdir "$lock" 2>/dev/null; then echo 'WAIT lock changed'; exit; fi
owner="lvglbuild $(date +%s)"
printf '%s\n' "$owner" > "$lock/owner"
if ! read -r first stamp < "$queue" || [ "$first" != lvglbuild ]; then
    rm -rf "$lock"
    echo 'WAIT head changed'
    exit
fi
sed -i '1d' "$queue"
[ -s "$queue" ] || rm -f "$queue"
printf '%s\n' "$owner"
SH
}

while :; do
    status=0
    panel=$(acquire) || status=$?
    printf '%s status=%d %s\n' "$(date -Is)" "$status" "$panel"
    if [[ $panel =~ ^lvglbuild\ [0-9]+$ ]]; then owner=$panel; break; fi
    if (( status == 88 )); then exit 1; fi
    sleep 45
done

"${ssh_cmd[@]}" "set -eu; [ \"\$(cat /tmp/panel.lock/owner)\" = '$owner' ];
    test ! -L '$remote'; test ! -L '$runtime';
    mkdir -p '$remote' '$runtime'; cd '$remote'; tar -xf -;
    test -L fonts || ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts fonts" < "$out/payload.tar"

# The remote cleanup trap now owns the reservation, including on connection loss.
reserved=$owner
owner=
status=0
"${ssh_cmd[@]}" "cd '$remote' &&
    nohup sh tools/panel-hold.sh '$reserved' > hold.log 2>&1 </dev/null;
    status=\$?; cat '$remote/hold.log'; exit \$status" || status=$?
"${ssh_cmd[@]}" "cd '$remote'; tar -cf - hold.log health.tsv *.out *.jsonl *.err *.log 2>/dev/null" |
    tar -xf - -C "$out" || true
if (( status != 255 )); then
    "${ssh_cmd[@]}" "if ! grep -Eq '^(BROKEN )?lvglbuild ' /tmp/panel.lock/owner 2>/dev/null; then
        rm -rf '$remote' '$runtime'; fi"
fi
exit "$status"
