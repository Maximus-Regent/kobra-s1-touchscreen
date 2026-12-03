#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
working=$(mktemp -d "$PWD/l8-perf-lab.XXXXXX")
lab=$working/scratch/perf/perf-lab
mkdir -p "$lab"
cp ../perf-lab/{cli.py,worker.py,fixture.py,counter.c,compare.sh} "$lab/"
ln -s "$(realpath ../bench)" "$working/scratch/perf/bench"
ln -s "$(realpath ../../design)" "$working/scratch/design"
# Reuse Startup's Moonclient compatibility and deterministic thumbnail input.
sed -i \
    -e 's/Event=threading.Event)/Event=threading.Event, Lock=threading.Lock, Condition=threading.Condition)/' \
    -e 's/client\._poll_light()/(getattr(client, "_read_light", None) or client._poll_light)()/' \
    "$lab/worker.py"
python3 - "$lab/worker.py" <<'PY'
from pathlib import Path
import sys

worker = Path(sys.argv[1])
source = worker.read_text()
anchor = '        self.adapt_input()\n'
replacement = '''        from concurrent.futures import Future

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
bash "$lab/compare.sh" "$PWD/l8-base" "$PWD/l8-app" tabs.files --render-mode partial \
    --backend callgrind --repeat 1 --no-python --json "$PWD/perf-lab-l8.json"
