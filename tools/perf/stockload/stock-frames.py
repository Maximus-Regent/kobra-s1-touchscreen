"""Extract display evidence on the host; screenshots never land in printer tmpfs."""
import base64
import gzip
import json
from pathlib import Path
import sys

from PIL import Image, ImageOps

path = Path(sys.argv[1])
for line in path.read_text().splitlines():
    row = json.loads(line)
    if 'frame' not in row:
        print(json.dumps(row))
        continue
    pixels = gzip.decompress(base64.b64decode(row['frame']))
    frame = Image.frombytes('RGB', (800, 480), pixels, 'raw', 'BGRX')
    ImageOps.flip(ImageOps.mirror(frame)).save(path.with_name(row['screen'] + '.png'))
    print(row['screen'], row['sha256'])
