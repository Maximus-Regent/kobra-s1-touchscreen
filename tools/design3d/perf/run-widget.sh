#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sample=0
tap_only=0
case ${1:-} in
    --sample) sample=1; shift ;;
    --tap-only) tap_only=1; shift ;;
esac
output=${1:-widget-printer}
[[ $output =~ ^widget-printer[-a-zA-Z0-9]*$ ]]
if [[ $sample == 1 ]]; then
    pack="$PWD/printer-sample/packed"
    python3 master-ready.py "$pack" --sample
else
    pack=../../../project/model3d/device/kobra_printer
    if ! python3 master-ready.py "$pack"; then
        echo "Waiting for the complete printer-only pack in $pack" >&2
        exit 1
    fi
fi
remote=/useremain/tmp/design3d/results/$output
python3 -m py_compile ../hero3d.py ../hero_tint.py exercise_widget.py widget_app.py fake_moon.py panel_input.py
KOBRA_RESULTS="$PWD" python3 -c 'import exercise_widget'
python3 check-panel-input.py
if [[ $tap_only == 1 ]]; then bash stage-app.sh --frozen; else bash stage-app.sh; fi
python3 -m py_compile staged/main.py staged/baseline_main.py staged/moon.py
mkdir -p "$output"
bundle=$(mktemp -d "$PWD/packs/printer-panel.XXXXXX")
trap 'rm -rf -- "$bundle"' EXIT
mkdir -p "$bundle/app" "$bundle/assets"
ln -s "$(realpath "$pack")" "$bundle/pack"
cp -a ../../design/app/assets/. "$bundle/assets/"
cp -a ../proto_fil/assets/ace "$bundle/assets/"
archive=$bundle/session.tar
build_archive() {
    cp staged/main.py staged/baseline_main.py staged/moon.py staged/baseline_moon.py staged/app.sh staged/kobra-ui.sh \
        ../hero3d.py ../hero_tint.py ../integrated/ace_widget.py ../../design/app/thumbs.py ../../design/app/thumbs_lv.py ../../ktouch.py \
        panel_input.py widget-session.sh tap-dispatch.sh fake_moon.py exercise_widget.py widget_app.py cold_profile.py "$bundle/app/"
    if [[ $tap_only == 1 ]]; then
        cp staged/hero3d_integ.py staged/hero_layout.py staged/ui_motion.py staged/widget_lifecycle.py dry-panel-tap.py "$bundle/app/"
    fi
    tar -chf "$archive" -C "$bundle" app assets pack
}
build_archive
cp "$pack/manifest.json" "$output/pack-manifest.json"
if [[ $tap_only == 1 ]]; then
    cp ../rebase-base/revision.json "$output/ui-revision.json"
    sha256sum "$archive" > "$output/archive.sha256"
    /home/z/venv-design/bin/python dry-panel-tap.py --archive "$archive" --evidence-dir "$output/host-dry" \
        | tee "$output/host-dry.log"
fi
if [[ -f last-panel-release ]] && (( $(date +%s) - $(cat last-panel-release) < 180 )); then
    echo 'Panel cooldown still active' >&2
    exit 75
fi
bootstrap=$(python3 -c 'from pathlib import Path; from shlex import quote; print(quote(Path("panel-session.sh").read_text()))')
command="KOBRA_RESULTS=$remote KOBRA_TEST_SAMPLE=$sample KOBRA_TEST_TAP_ONLY=$tap_only KOBRA_UPLOAD_STAGE=1 sh -c $bootstrap panel-session widget"
reserve=1
echo 'design3d FIFO waiter started with local archive ready' | tee -a "$output/session.log"
while :; do
    set +e
    queue=$(ssh kobra 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next')
    probe=$?
    set -e
    printf '%s\n' "$queue" | tee -a "$output/session.log"
    if [[ $reserve == 1 && ( $probe == 0 || $probe == 1 ) ]]; then
        bash enqueue-panel.sh | tee -a "$output/session.log"
        reserve=0
    elif [[ $probe == 0 && $queue != *$'\n'* && $queue == 'design3d '* ]]; then
        if [[ $tap_only == 1 ]]; then
            sha256sum -c "$output/archive.sha256"
        else
            bash stage-app.sh
            cp ../rebase-base/revision.json "$output/ui-revision.json"
            build_archive
        fi
        set +e
        ssh -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra "$command" < "$archive" \
            2>&1 | tee "$output/hold.log" | tee -a "$output/session.log"
        result=${PIPESTATUS[0]}
        set -e
        [[ $result == 75 ]] || break
    elif [[ $probe == 1 && -z $queue ]]; then
        bash enqueue-panel.sh | tee -a "$output/session.log"
    fi
    sleep 45
done
if ! grep -qx 'released design3d lock' "$output/hold.log"; then
    echo 'Panel release was not confirmed' >&2
    exit "$((result == 0 ? 1 : result))"
fi
date +%s > last-panel-release
if ! scp -q -o ConnectTimeout=5 "kobra:$remote/*" "$output/"; then
    scp -q -o ConnectTimeout=5 "kobra:$remote/*" "$output/"
fi
bash clean-printer.sh
for capture in "$output"/design3d-home-*.bgra.z; do
    [[ -f $capture ]] || break
    bash kdev.sh shot "$(basename "$capture" .bgra.z)" "$output"
done
exit "$result"
