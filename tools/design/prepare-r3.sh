#!/usr/bin/env bash
set -euo pipefail
D=/home/z/kobra/scratch/design
H=/home/z/design-host
R=/useremain/tmp/design/r3
mkdir -p "$H/r3/gcodes" "$H/r3/cache/thumbs"
cp "$D"/assets/icons/icons{,_argb}.{json,pack} "$D/app/assets/icons/"
export KOBRA_CAPTURE_DIR="$H/r3"
export THUMBS_FFMPEG=$(find /home/z/venv-design -name ffmpeg-linux-x86_64-v9.0.2 -print -quit)
cd "$D/app"
PYTHONPATH="$D/app:$D/tools" python3 - <<'PY'
from pathlib import Path
from shutil import copyfile
import os
import thumbs

root = Path(os.environ['KOBRA_CAPTURE_DIR'])
records = Path('/home/z/design-host/cache')
for name, glob in (('plinth', '*Base_plinth*'), ('petg', '*fit_test_front*'), ('abs', '*ABS_flex_test*'), ('cover', '*LED_cover_V26*')):
    source = next(records.glob(glob + '_thumb.png'))
    fixture = root / 'gcodes' / (name + '.png')
    mtime = 1700000000
    copyfile(source, fixture)
    os.utime(fixture, (mtime, mtime))
    for w, h, r, outside, band in ((200, 100, 8, 0x1c1f24, 32), (128, 128, 8, 0x1c1f24, 0),
                                    (256, 160, 16, 0, 0), (256, 232, 16, 0, 0)):
        for base in (root, Path('/useremain/tmp/design/r3')):
            tag = base / 'gcodes' / fixture.name
            out = thumbs.cache_path(root / 'cache/thumbs', tag, fixture.stat().st_mtime_ns, w, h, r, 0x111316, outside, band)
            if not out.exists():
                thumbs.convert(str(fixture), str(out), w, h, r, 0x111316, outside, band)
PY
if [[ ${1:-} == panel ]]; then
    ssh kobra "test -c /dev/fb0 && test -c /dev/input/event0 && mkdir -p $R/app/assets/icons $R/gcodes $R/cache/thumbs /tmp/design && ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts $R/app/fonts"
    sed 's|/tmp/kobra-ui.log|/tmp/design/app.log|g; s|/tmp/kobra-ui-app.pid|/tmp/design/app.pid|g' "$D/app/main.py" |
        ssh kobra "cat > $R/app/main.py"
    scp -q "$D"/app/{moon,thumbs,thumbs_lv}.py "$D/tools/r3_fixture.py" kobra:"$R/app/"
    scp -q "$D/app/assets/hero.bin" "$D"/app/assets/lucide-sub.{json,ttf} kobra:"$R/app/assets/"
    scp -q "$D"/app/assets/icons/{icons.json,icons.pack,spools.pack} kobra:"$R/app/assets/icons/"
    scp -qp "$H"/r3/gcodes/*.png kobra:"$R/gcodes/"
    scp -q "$H"/r3/cache/thumbs/*.bin kobra:"$R/cache/thumbs/"
    scp -q "$D/../ktouch.py" kobra:/tmp/design/ktouch.py
fi
