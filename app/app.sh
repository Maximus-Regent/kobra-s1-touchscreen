. /useremain/rinkhals/.current/tools.sh

APP_ROOT=$(dirname "$(realpath "$0")")
. "$APP_ROOT/kms-tunables.sh"
runtime=${KOBRA_UI_RUNTIME:-/tmp}

pid_alive() { [ -n "$1" ] && [ -d /proc/$1 ] && grep -q "$2" /proc/$1/cmdline 2>/dev/null; }
sup_pid() {
    p=$(cat "$runtime/kobra-ui.pid" 2>/dev/null)
    pid_alive "$p" kobra-ui.sh && [ "$(readlink "/proc/$p/cwd")" = "$APP_ROOT" ] && echo "$p"
}
app_pids() {
    ps | awk '$5 ~ /(^|\/)python[0-9.]*$/ {print $1}' | while read -r pid; do
        [ "$(readlink "/proc/$pid/cwd")" = "$APP_ROOT" ] || continue
        [ -r "/proc/$pid/cmdline" ] || continue
        if tr '\000' '\n' 2>/dev/null < "/proc/$pid/cmdline" | awk '
            NR == 1 {python = $0 ~ /(^|\/)python[0-9.]*$/; next}
            skip {skip=0; next}
            /^-[WX]$/ {skip=1; next}
            /^-(c|m)$/ {exit}
            /^--$/ {next}
            /^-/ {next}
            {main = $0 ~ /(^|\/)main\.py$/; exit}
            END {exit !(python && main)}
        '; then
            echo "$pid"
        fi
    done
}

status() {
    PIDS=$(sup_pid)
    if [ "$PIDS" == "" ]; then
        report_status $APP_STATUS_STOPPED
    else
        report_status $APP_STATUS_STARTED "$PIDS"
    fi
}
kill_app() {
    # supervisor first, so it can't respawn the app
    supervisor=$(sup_pid)
    [ -n "$supervisor" ] && kill -9 "$supervisor"
    apps=$(app_pids)
    if [ -n "$apps" ]; then
        for p in $apps; do kill -TERM "$p" 2>/dev/null; done
        sleep 1
        for p in $(app_pids); do kill -KILL "$p" 2>/dev/null; done
    fi
    for p in $(ps | awk '$5 ~ /(^|\/)boot-player$/ {print $1}'); do
        [ "$(readlink "/proc/$p/exe")" = "$APP_ROOT/boot-player" ] && kill -9 "$p" 2>/dev/null
    done
    if [ -n "$supervisor" ]; then
        rm -f "$runtime/kobra-ui.ready.$supervisor" "$runtime/kobra-ui.ready.$supervisor.new"
        boot_dir=$runtime/kobra-ui-boot.$supervisor
        # Complete player/app shutdown before changing the scanned-out frame.
        if [ -f "$boot_dir/stage.lock" ]; then
            (flock -x 9) 9< "$boot_dir/stage.lock" || return 1
        fi
        rm -f "$boot_dir/stage" "$boot_dir/stage.tmp" "$boot_dir/stage.lock" "$boot_dir/handoff" "$boot_dir/handoff.next"
        case "$supervisor" in *[!0-9]*|'') ;; *) rm -rf "$boot_dir" ;; esac
    fi
    rm -f "$runtime/kobra-ui.pid" /tmp/kobra-ui-app.pid
    kms_tunables restore
    if [ -n "$apps" ] || [ -f "${KOBRA_FBCON_STATE:-/tmp/kobra-ui.fbcon}" ]; then
        python "$APP_ROOT/kms_restore.py"
    fi
}
start() {
    kill_app || return 1
    if [ -f "$APP_ROOT/.skip-once" ]; then
        requested_boot=$(cat "$APP_ROOT/.skip-once") || return 1
        boot_id=$(cat /proc/sys/kernel/random/boot_id) || return 1
        if [ -z "$requested_boot" ] || [ "$requested_boot" != "$boot_id" ]; then
            rm -f "$APP_ROOT/.skip-once" || return 1
            log "kobra-ui: skipped once (stock screen requested)"
            return
        fi
    fi
    cd "$APP_ROOT" || return 1
    chmod +x kobra-ui.sh
    ./kobra-ui.sh </dev/null >/dev/null 2>&1 &
}
stop() {
    kill_app || return 1
    cd "$APP_ROOT" || return 1
    # Anycubic's UI stays paused (it can't redraw until a restart); say so on the panel
    if [ ! -f stopped.raw ] && [ -f stopped.bmp ]; then
        LD_LIBRARY_PATH=/ac_lib/lib/third_lib /ac_lib/lib/third_bin/ffmpeg -loglevel error -y -i stopped.bmp -vf vflip,hflip -pix_fmt bgra -f rawvideo stopped.raw.tmp &&
            mv -f stopped.raw.tmp stopped.raw
    fi
    [ -f stopped.raw ] && cat stopped.raw > /dev/fb0
}

case "$1" in
    status) status ;;
    start) start ;;
    stop) stop ;;
    *) echo "Usage: $0 {status|start|stop}" >&2; exit 1 ;;
esac
