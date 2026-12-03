#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=$PWD
source_fonts=$root/../../design/assets/src-fonts
temp=$(mktemp -d)
trap 'rm -r -- "$temp"' EXIT
for arm in base candidate; do
    dir=${1:-proto-base}
    if [[ $arm == candidate ]]; then dir=${2:-app}; fi
    mkdir "$temp/$arm"
    cp -a "$dir"/*.py "$temp/$arm/"
    ln -s "$source_fonts" "$temp/$arm/fonts"
    if [[ -d $dir/assets ]]; then ln -s "$(realpath "$dir/assets")" "$temp/$arm/assets"; fi
done
lab=$(realpath ../perf-lab)
if [[ ${STARTUP_LAB_COMPAT:-0} != 0 ]]; then
    original=$lab
    lab=$temp/scratch/perf/perf-lab
    mkdir -p "$lab"
    cp "$original/"{cli.py,worker.py,fixture.py,counter.c,compare.sh} "$lab/"
    ln -s "$root/../bench" "$temp/scratch/perf/bench"
    ln -s "$root/../../design" "$temp/scratch/design"
    sed -i \
        -e 's/Event=threading.Event)/Event=threading.Event, Lock=threading.Lock, Condition=threading.Condition)/' \
        -e 's/client\._poll_light()/(getattr(client, "_read_light", None) or client._poll_light)()/' \
        "$lab/worker.py"
    if [[ $STARTUP_LAB_COMPAT == 2 ]]; then
        python3 - "$lab/worker.py" <<'PY'
from pathlib import Path
import sys

worker = Path(sys.argv[1])
source = worker.read_text()
anchor = '        self.adapt_input()\n'
replacement = '''        # Cold-only replay: do not let real decoder threads change virtual frame counts.
        from concurrent.futures import Future

        class PendingThumbnails:
            def __init__(self, *args, **kwargs):
                pass

            def submit(self, *args):
                return Future()

        sys.modules['thumb_cache'].ThreadPoolExecutor = PendingThumbnails
'''
assert source.count(anchor) == 1
worker.write_text(source.replace(anchor, replacement + anchor))
PY
    fi
fi
bash "$lab/compare.sh" "$temp/base" "$temp/candidate" cold --backend callgrind --repeat "${STARTUP_LAB_REPEATS:-3}" \
    --no-python --json "$root/results/${3:-perf-lab-cold}.json"
