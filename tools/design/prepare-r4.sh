#!/usr/bin/env bash
set -euo pipefail
D=/home/z/kobra/scratch/design
H=/home/z/design-host
round=${KOBRA_CAPTURE_ROUND:-r4}
R=/useremain/tmp/design/$round
local_fixture=$H/$round
if [[ ${1:-} == panel ]]; then
    [[ ${KOBRA_R4_LOCK:-} =~ ^design\ [0-9]+$ ]]
    connection=(-o BatchMode=yes -o ConnectTimeout=6 -o "ControlPath=${KOBRA_R4_CONTROL:?use cap_r4.sh}")
    ssh "${connection[@]}" kobra "[ \"\$(cat /tmp/panel.lock/owner)\" = '$KOBRA_R4_LOCK' ] &&
        mkdir -p $R/app/assets/icons $R/gcodes $R/cache/thumbs /tmp/design &&
        ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts $R/app/fonts"
    sed 's|/tmp/kobra-ui.log|/tmp/design/app.log|g; s|/tmp/kobra-ui-app.pid|/tmp/design/app.pid|g' "$D/app/main.py" |
        ssh "${connection[@]}" kobra "cat > $R/app/main.next && mv $R/app/main.next $R/app/main.py"
    scp -q "${connection[@]}" "$D"/app/{moon,thumbs,thumbs_lv}.py "$D/tools/r4_fixture.py" kobra:"$R/app/"
    scp -q "${connection[@]}" "$D/app/assets/hero.bin" "$D"/app/assets/lucide-sub.{json,ttf} kobra:"$R/app/assets/"
    scp -q "${connection[@]}" "$D"/app/assets/icons/{icons.json,icons.pack,spools.pack} kobra:"$R/app/assets/icons/"
    scp -qp "${connection[@]}" "$local_fixture"/gcodes/*.png kobra:"$R/gcodes/"
    scp -q "${connection[@]}" "$local_fixture"/cache/thumbs/*.bin kobra:"$R/cache/thumbs/"
    scp -q "${connection[@]}" "$D/../ktouch.py" kobra:/tmp/design/ktouch.py
    exit
fi
mkdir -p "$local_fixture/gcodes" "$local_fixture/cache/thumbs"
cp "$D"/assets/icons/icons{,_argb}.{json,pack} "$D/app/assets/icons/"
export KOBRA_CAPTURE_DIR="$local_fixture" KOBRA_PANEL_CAPTURE_DIR="$R"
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
                                    (256, 152, 16, 0, 0), (256, 224, 16, 0, 0), (256, 232, 16, 0, 0)):
        for base in (root, Path(os.environ['KOBRA_PANEL_CAPTURE_DIR'])):
            tag = base / 'gcodes' / fixture.name
            out = thumbs.cache_path(root / 'cache/thumbs', tag, fixture.stat().st_mtime_ns, w, h, r, 0x111316, outside, band)
            if not out.exists():
                thumbs.convert(str(fixture), str(out), w, h, r, 0x111316, outside, band)
PY
