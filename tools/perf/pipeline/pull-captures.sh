#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
[[ $# -eq 1 && $1 =~ ^[a-zA-Z0-9_-]+$ ]]
out="results/$1/captures"
mkdir -p "$out"
archive=$(mktemp "$out/captures.XXXXXX")
trap 'rm -f -- "$archive"' EXIT
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    case "$(cat /tmp/panel.lock/owner 2>/dev/null || true)" in
        pipeline\ *|BROKEN\ pipeline\ *) exit 75 ;;
    esac
    cd /useremain/tmp/pipeline/captures || exit 1
    set -- boot.fb wake.fb
    [ ! -f files.fb ] || set -- "$@" files.fb
    exec nice -n 19 tar -cf - "$@"
' > "$archive"
tar -xf "$archive" -C "$out"
python3 - "$out" <<'PY'
from pathlib import Path
import sys
from PIL import Image

for path in Path(sys.argv[1]).glob('*.fb'):
    pixels = path.read_bytes()
    assert len(pixels) == 800 * 480 * 4
    image = Image.frombytes('RGB', (800, 480), pixels, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)
    image.save(path.with_suffix('.png'))
    if path.name == 'files.fb':
        image.crop((130, 132, 328, 202)).save(path.with_name('file-thumbnail.png'))
PY
