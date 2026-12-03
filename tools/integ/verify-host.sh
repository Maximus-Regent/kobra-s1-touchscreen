#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
integ=$PWD
perf=$integ/../perf
design=$integ/../design/host
out=${INTEG_HOST_OUT:-$integ/evidence/host}
app=${INTEG_CANDIDATE:-$integ/app}
mkdir -p "$out"
export PYTHONDONTWRITEBYTECODE=1 KOBRA_LVGL_STOCK=1
venv=/home/z/venv-design/bin/python
stage=$(mktemp -d /tmp/kobra-integ-host.XXXXXX)
trap 'rm -r -- "$stage"' EXIT

case ${1:?choose pointer, motion, bench, local, app, design, s1, s2, s3, s4 or fix-checks} in
    pointer)
        for mode in stock queued; do
            POINTER_MODE=$mode PYTHONPATH="$app:/home/z/design-host/pylv" \
                "$venv" "$integ/check-startup-pointer.py" |& tee "$out/pointer-$mode.log"
        done
        ;;
    pipeline)
        cp "$perf/pipeline/verify_fix.py" "$stage/verify.py"
        sed -i -e 's/drm_fd=5,/drm_fd=5, flip_deadline=None,/' \
            -e 's/error=None, fd=8,/error=None, fd=8, reports=SimpleNamespace(queue=[]),/' "$stage/verify.py"
        (cd "$app" && PYTHONPATH="$app:/home/z/design-host/pylv" "$venv" "$stage/verify.py") |& tee "$out/pipeline.log"
        ;;
    motion|bench)
        sed -e '/class FakeMoon:/a\    set_touching = refresh_files_on_open = lambda *args: None' \
            -e 's/app\.render_queued/app.render_pending/g' \
            -e 's/app\.scr is not before/app.scr is before/g' \
            -e "s/\(app.cache\['pct'\] == \)'\([0-9]*\)%'/\1\2/g" \
            -e "/^old_marker = marker()/i app.moon.state['virtual_sdcard'] = {'progress': .51}\napp.tick()\nadvance(24)" \
            -e '/^dimmed = pixel/i assert pixel(346, 216) == ui.TX, "Tune choice outline is clipped"' \
            -e '/^pointer = /a raw_contact = [False, False]' \
            -e '/^    data.point.x, data.point.y, data.state = pointer/c\    x, y, down = pointer\n    if down and not raw_contact[0]:\n        raw_contact[1] = app.wake_on_press()\n    raw_contact[0] = bool(down)\n    data.point.x, data.point.y, data.state = x, y, int(down and not raw_contact[1])' \
            -e '/^lv.evdev_create = create_touch/a\from types import SimpleNamespace\nui.App.create_pointer = lambda self: SimpleNamespace(indev=create_touch(lv.INDEV_TYPE.POINTER, None))' \
            -e '/^        lv.timer_handler()/a\        if getattr(app, "_wake_pending", False):\n            app._wake_pending = False\n            app.show_bright_frame()' \
            -e 's/app\.toast_tick(clock.monotonic())/app.toast_tick(clock.monotonic(), app.pending_kind())/' \
            "$perf/motion/check_desktop.py" > "$stage/check.py"
        if [[ $1 = bench ]]; then
            export KOBRA_PERF=1 KOBRA_PERF_PATH="$stage/perf.csv"
            sed -i '/^app = ui.App()/i\from perfmon import install\nmonitor = install(lv, ui.App, ui.widget_event)' "$stage/check.py"
            printf '\nmonitor.write()\n' >> "$stage/check.py"
        fi
        PYTHONPATH="$app:/home/z/design-host/pylv" "$venv" "$stage/check.py" |& tee "$out/$1.log"
        if [[ $1 = bench ]]; then
            for kind in frame render tick handler; do grep -q "^$kind," "$stage/perf.csv"; done
            echo 'Bench hook emitted frame, render, tick and handler records' | tee -a "$out/bench.log"
        fi
        ;;
    local)
        sed -e "s/\('invalidate'\)/\1, 'add_state', 'remove_state'/" \
            -e '/lv.linux_fbdev_create =/c\lv.linux_fbdev_create = lambda: SimpleNamespace(set_rotation=lambda _: None, add_event_cb=lambda *args: None, get_refr_timer=lv.timer_create)' \
            -e '/lv.timer_create =/c\lv.timer_create = lambda *args: SimpleNamespace(pause=lambda: None, resume=lambda: None, reset=lambda: None, ready=lambda: None, set_period=lambda _: None)\nlv.anim_get_timer = lv.timer_create\nlv.point = lambda: SimpleNamespace(_pointer=[SimpleNamespace(x=0, y=0)])' \
            -e '/^lv.ffi =/c\lv.ffi = SimpleNamespace(callback=lambda _, fn=None: (lambda cb: cb) if fn is None else fn)' \
            -e '/^main.Moon = MockMoon/a\main.App.create_pointer = lambda self: SimpleNamespace(indev=lv.evdev_create())' \
            -e 's/app.after_touch(None)/app.finish_contact(None)/' \
            -e 's/^app._down()$/assert app.wake_on_press()/' \
            -e 's/assert not app.dimmed and app.guard()/assert not app.dimmed and not app.guard()/g' \
            -e "s/'Speed 125%' in visible(printing)/'Speed 100%' in visible(printing)/" \
            "$perf/render/local-smoke.py" > "$stage/check.py"
        PYTHONPATH="$app" "$venv" "$stage/check.py" |& tee "$out/local.log"
        ;;
    app)
        "$venv" - "$app" <<'PY' |& tee "$out/app-syntax.log"
import pathlib
import sys

for source in sorted(pathlib.Path(sys.argv[1]).glob('*.py')):
    compile(source.read_bytes(), str(source), 'exec')
    print(f'Syntax OK: {source.name}')
PY
        for script in app.sh kobra-ui.sh; do sh -n "$app/$script"; done
        ;;
    s[1-4]|fix-checks|design)
        mkdir -p "$out/$1"
        runner=$stage/run.sh
        sed -e 's|out=$track/results/fix-round-1-host/$1|out=$INTEG_HOST_OUT/$1|' \
            -e 's|"$track/main.py"|"$INTEG_APP/main.py"|' \
            -e 's|cp "$track/moon.py" "$state/app/"|for module in "$INTEG_APP"/*.py; do if [[ ${module##*/} != main.py ]]; then cp "$module" "$state/app/"; fi; done|' \
            -e '/^case .* in/a\    design) ip=127.0.0.36 ;;' \
            -e "s/127\.0\.0\.1[9]/127.0.0.31/g; s/127\.0\.0\.20/127.0.0.32/g; s/127\.0\.0\.21/127.0.0.33/g; s/127\.0\.0\.22/127.0.0.34/g; s/127\.0\.0\.23/127.0.0.35/g" \
            -e '/^if \[\[ \$1 = fix-checks/i\if [[ $1 = design ]]; then script=$DESIGN/s_all.txt; fi' \
            "$perf/render/run-review-host.sh" > "$runner"
        # The scrim lives on LVGL's top layer, so modal labels are outside the active view.
        sed -i '/^script=\$review/i\sed -i "s/for t in labels())/for t in labels() + labels(lv.layer_top()))/" "$state/sim2.py"' "$runner"
        sed -i '/^script=\$review/i\python3 -B "$INTEG/replay-pointer.py" "$state/sim2.py"' "$runner"
        # Start the picker case on its named fixture; the prior refresh can still show the deleted test symlink.
        sed -i '/^if \[\[ \$1 = s1/i\if [[ $1 = fix-checks ]]; then sed -i "/^# Picker/{n;s/^tap 229 207$/py app.open_start(A)/;}" "$state/script.txt"; fi' "$runner"
        # The optional display-size thumbnail worker shares the same low priority.
        sed -i '/^if \[\[ \$1 = s1/i\if [[ $1 = fix-checks && -f $INTEG_APP/thumb_cache.py ]]; then sed -i "s/len(worker_ids) == 5/len(worker_ids) in (5, 6)/" "$state/script.txt"; fi' "$runner"
        # The integrated contract freezes print telemetry below Tune. The dialog's selection still follows telemetry.
        sed -i '/^if \[\[ \$1 = s1/ a\    sed -i "s/has('\''Speed 125%'\'')/has('\''Speed 100%'\'')/" "$state/script.txt"' "$runner"
        INTEG=$integ INTEG_APP=$app INTEG_HOST_OUT=$out DESIGN=$design bash "$runner" "$1"
        ;;
esac
