#!/usr/bin/env bash
set -euo pipefail
render=/home/z/kobra/scratch/perf/render
bench=$render/../bench
snapshot=$(mktemp -d "$render/.bench-snapshot.XXXXXX")
trap 'rm -r -- "$snapshot"' EXIT
# The shared tools may be edited by the Bench track while we wait.
cp "$bench"/*.py "$bench/panel-run.sh" "$snapshot/"
sed 's|^perf=$(dirname "$bench")$|perf=/home/z/kobra/scratch/perf|' "$bench/run-track.sh" > "$snapshot/run-track.sh"
# Keep the app PID and log in Render's agreed track-level paths. The benchmark's
# tool, capture and touch-source validation paths still use the job directory.
sed -i 's|runtime + "/app\.|"/tmp/render/app.|g' "$snapshot/stage.py"
sed -i 's|runtime / "app.pid"|runtime.parent / "app.pid"|g' "$snapshot/panel_state.py"
sed -i \
    -e 's|KOBRA_APP_PID_PATH="$runtime/app.pid"|KOBRA_APP_PID_PATH="$track_dir/app.pid"|' \
    -e '/for file in app.pid app.log app.log.1 perf.csv; do/,/^        done$/c\
        for file in app.pid app.log app.log.1; do\
            if [ -f "$track_dir/$file" ]; then mv "$track_dir/$file" "$run/$file"; fi\
        done\
        if [ -f "$runtime/perf.csv" ]; then mv "$runtime/perf.csv" "$run/perf.csv"; fi' \
    "$snapshot/panel-run.sh"
sh -n "$snapshot/panel-run.sh"
bash "$snapshot/run-track.sh" render "$@"
