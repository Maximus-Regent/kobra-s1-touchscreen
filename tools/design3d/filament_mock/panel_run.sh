#!/usr/bin/env bash
# Stage, run, or collect the isolated physical-panel validation from WSL.
set -euo pipefail
track=$(cd "$(dirname "$0")" && pwd)
app=$track/../proto_fil
scratch=$track/../..
remote=/useremain/tmp/design3d/ace-filament
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 -o ServerAliveCountMax=2 kobra)
case "${1:?stage | preflight | queue | run | release-empty | collect | clean}" in
    preflight)
        ssh kobra 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next'
        ;;
    stage)
        work=$(mktemp -d)
        trap 'rm -rf -- "$work"' EXIT
        cp "$app"/{moon,thumbs,thumbs_lv,ace_widget}.py "$work/"
        cp "$scratch/design/app/main.py" "$work/main.py"
        patch --no-backup-if-mismatch -p1 -d "$work" < "$track/PATCH.diff"
        cmp "$work/main.py" "$app/main.py"
        cp -R "$app/assets" "$work/"
        cp "$track"/{check_widget,panel_app,panel_drive,scenarios}.py "$work/"
        cp "$track/panel_session.sh" "$work/"
        cp "$scratch/design/tools/r4_fixture.py" "$scratch/ktouch.py" "$work/"
        sh -n "$work/panel_session.sh"
        python3 -m compileall -q "$work"
        tar -C "$work" --exclude=__pycache__ -czf - . | "${ssh_cmd[@]}" \
            "case \$(cat /tmp/panel.lock/owner 2>/dev/null) in
                'ace-filament '*) mkdir -p '$remote' && tar xzf - -C '$remote' ;;
                *) echo 'Staging requires the ace-filament panel lock' >&2; exit 75 ;;
            esac"
        ;;
    queue) "${ssh_cmd[@]}" "sh '$remote/panel_session.sh' enqueue" ;;
    run) "${ssh_cmd[@]}" "sh '$remote/panel_session.sh' session" 2>&1 | tee "$track/panel/session.log" ;;
    release-empty)
        grep -q '^MemAvailable after restore:' "$track/panel/session.log"
        grep -q 'rmdir: not found' "$track/panel/session.log"
        "${ssh_cmd[@]}" 'set -e; test -d /tmp/panel.lock && test -z "$(ls -A /tmp/panel.lock)" || exit 1; rm -rf /tmp/panel.lock; echo "Released empty ace-filament lock after verified restore"' \
            | tee -a "$track/panel/session.log"
        ;;
    collect)
        mkdir -p "$track/panel"
        "${ssh_cmd[@]}" "tar czf - -C '$remote/results' ." | tar xzf - --exclude=cache --exclude=gcodes -C "$track/panel"
        ;;
    clean)
        "${ssh_cmd[@]}" 'sh -s' <<'SH'
set -eu
case "$(cat /tmp/panel.lock/owner 2>/dev/null || true)" in
    'ace-filament '*) echo 'Cannot clean the active ace-filament session' >&2; exit 1 ;;
esac
if [ -f /tmp/panel.next ]; then
    sed -i '/^ace-filament [0-9][0-9]*$/d' /tmp/panel.next
fi
rm -rf /useremain/tmp/design3d/ace-filament
echo 'Removed the ace-filament staging directory and unused queue entry'
SH
        ;;
    *) exit 2 ;;
esac
