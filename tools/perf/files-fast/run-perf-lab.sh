#!/usr/bin/env bash
set -euo pipefail
track=$(cd "$(dirname "$0")" && pwd)
lab=$track/../perf-lab
copy=$(mktemp -d)
trap 'rm -r -- "$copy"' EXIT
cp "$lab/"*.py "$lab/counter.c" "$copy/"
python3 - "$copy/worker.py" "$(realpath "$lab/..")" "$(realpath "$lab/../../design")" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
source = path.read_text()
source = source.replace('DESIGN = LAB.parents[1] / "design"', f'DESIGN = Path({sys.argv[3]!r})')
source = source.replace('str(LAB.parent / "bench")', f'str(Path({sys.argv[2]!r}) / "bench")')
source = source.replace('Event=threading.Event)', 'Event=threading.Event, Lock=threading.Lock)')
source = source.replace('        self.app = m.App()',
'''        if hasattr(m, 'ThumbnailCache'):
            m.ThumbnailCache._pump = lambda self, timer: timer.pause()
        if hasattr(m.App, 'request_files_window'):
            import thumb_cache
            def warm_pump(window):
                window._retry_at = float('inf')
            thumb_cache.FilesThumbnailWindow.pump = warm_pump
        self.app = m.App()''')
source = source.replace('            client._meta[path] = meta',
'''            if hasattr(moon, 'file_revision'):
                meta['_revision'] = moon.file_revision(file)
            client._meta[path] = meta''')
source = source.replace('        self.drive(650)',
'''        if hasattr(self.app, 'files_thumbs'):
            from files_thumb_pixels import convert
            decode = self.app.files_thumbs.cache.decoder.decode_path
            self.app.files_thumbs.ready = {moon.file_revision(file): convert(*decode(client._meta[file['path']]['thumb']))
                                           for file in client.files}
        if getattr(m, '_thumb_cache', None):
            # The measured interval is the warm UI path for both arms.
            legacy = m._thumb_cache
            slots = [(194, 66)]
            if not hasattr(self.app, 'files_thumbs'):
                slots.append(((m.W - m.RAIL_W - 52) // 3 - 16, (m.H - 148) // 2 - 96))
            for width, height in slots:
                for file in client.files:
                    path, stat = m.thumbnail_source(client._meta[file['path']], width, height)
                    key = (path, stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, width, height)
                    legacy.waiting[key] = set()
                    legacy._publish(key, legacy.decoder.decode(key))
        self.drive(650)''')
path.write_text(source)
PY
mkdir -p "$track/results"
"$HOME/venv-design/bin/python" -B "$copy/cli.py" compare "$track/base" "$track/app" files \
    --backend callgrind --repeat 3 --no-python --json "$track/results/perf-lab-partial-l3.json"
