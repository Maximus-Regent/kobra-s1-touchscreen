#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
remote=/useremain/tmp/startup/cold
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
stage=$(mktemp -d)
owner=''
started=0
cleanup() {
    if [[ -n $owner && $started -eq 0 ]]; then
        "${ssh_cmd[@]}" "if test \"\$(cat /tmp/panel.lock/owner 2>/dev/null)\" = '$owner'; then
            rm -f /tmp/panel.lock/owner && rmdir /tmp/panel.lock; fi" || true
    fi
    rm -r -- "$stage"
}
trap cleanup EXIT
for arm in base candidate; do
    path=${1:-proto-base}
    if [[ $arm == candidate ]]; then path=${2:-app}; fi
    mkdir "$stage/$arm"
    cp "$path"/*.py "$stage/$arm/"
    cp "$path"/startup.raw "$stage/$arm/" 2>/dev/null || [[ $arm == base ]]
    sed -i -e 's|/tmp/kobra-ui-app.pid|/tmp/startup/app.pid|g' \
           -e 's|/tmp/kobra-ui.log|/tmp/startup/app.log|g' \
           "$stage/$arm/main.py"
    ln -s /useremain/home/rinkhals/apps/90-kobra-ui/fonts "$stage/$arm/fonts"
done
cp ../bench/{panel_state,fbprobe}.py panel-cold.py "$stage/"
sed -e 's|/tmp/fake.json|/tmp/startup/fake.json|g' \
    -e 's|/tmp/fake-posts.log|/tmp/startup/fake-posts.log|g' \
    -e '/^    def do_GET(self):/a\        if self.path == "/_startup_ready": return self.send(200, {"ready": True})' \
    ../../fakemoon.py > "$stage/fakemoon.py"
printf '%s\n' '{"status":{"webhooks":{"state":"ready"},"print_stats":{"state":"standby"}}}' > "$stage/fake.json"
if [[ ${3:-} == priority ]]; then touch "$stage/measure-priority"; fi
if [[ ${3:-} == check ]]; then
    python3 -m compileall -q "$stage"
    exit
fi
last=''
while :; do
    observation=$("${ssh_cmd[@]}" sh -s <<'REMOTE' || true
set -e
grep -q '^startup ' /tmp/panel.next 2>/dev/null || printf 'startup %s\n' "$(date +%s)" >> /tmp/panel.next
if [ -d /tmp/panel.lock ]; then
    printf 'Panel held by %s\n' "$(cat /tmp/panel.lock/owner 2>/dev/null || true)"
    exit 0
fi
head=$(head -1 /tmp/panel.next)
case "$head" in startup\ *) ;; *) printf 'FIFO head is %s\n' "$head"; exit 0 ;; esac
if ! ps | awk '$5 ~ /(^|\/)K3SysUi$/ && $4 ~ /^T/ {ok=1} END {exit !ok}'; then
    printf 'BLOCKED: K3SysUi is absent or running at the FIFO head\n'
    exit 0
fi
mkdir /tmp/panel.lock
printf 'startup %s\n' "$(date +%s)" > /tmp/panel.lock/owner
sed -i '1d' /tmp/panel.next
if [ ! -s /tmp/panel.next ]; then rm -f /tmp/panel.next; fi
cat /tmp/panel.lock/owner
REMOTE
    )
    if [[ $observation =~ ^startup\ [0-9]+$ ]]; then owner=$observation; break; fi
    if [[ $observation == BLOCKED:* ]]; then printf '%s\n' "$observation" >&2; exit 69; fi
    if [[ -n $observation && $observation != "$last" ]]; then
        printf '%s\n' "$observation"
        last=$observation
    fi
    sleep 45
done
"${ssh_cmd[@]}" "test ! -L '$remote' && test ! -L /tmp/startup && mkdir -p '$remote' /tmp/startup"
tar -cf - -C "$stage" . | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
"${ssh_cmd[@]}" "cp '$remote/fake.json' /tmp/startup/fake.json && cd '$remote' && python -m compileall -q -l base candidate"
result=results/panel-cold-$(date +%Y%m%d-%H%M%S)
mkdir -p "$result"
status=0
started=1
"${ssh_cmd[@]}" "cd '$remote' && python -B panel-cold.py" | tee "$result/timing.jsonl" || status=$?
"${ssh_cmd[@]}" "cd '$remote' && tar -cf - ./*.out ./*.log" | tar -xf - -C "$result"
if [[ $status -eq 0 ]]; then
    "${ssh_cmd[@]}" "rm -r '$remote' && rm -f /tmp/startup/app.pid /tmp/startup/fake.json /tmp/startup/fake-posts.log"
fi
exit "$status"
