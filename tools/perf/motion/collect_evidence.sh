#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
trial=$1 variant=$2
[[ "$trial" =~ ^[a-zA-Z0-9_-]+$ && "$variant" =~ ^(baseline|candidate|paired)$ ]]
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
remote=/useremain/tmp/motion/trials/$trial/$variant
dest=evidence/$trial
mkdir -p "$dest"
"${ssh_cmd[@]}" "tar -cf - -C '$remote' ." | tar -xf - -C "$dest"
shopt -s nullglob
for file in "$dest"/*/*.bgra.gz; do
    python3 - "$file" <<'PY'
import gzip
import sys
from PIL import Image

path = sys.argv[1]
with gzip.open(path, 'rb') as stream:
    image = Image.frombytes('RGB', (800, 480), stream.read(), 'raw', 'BGRX')
image.transpose(Image.Transpose.ROTATE_180).save(path.removesuffix('.bgra.gz') + '.png')
PY
    rm "$file"
done
