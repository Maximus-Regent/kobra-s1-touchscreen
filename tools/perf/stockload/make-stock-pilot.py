"""Generate an exact visual anchor from the inspected stock source screenshot."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys

name, source_result, source_screen, target_x, target_y = sys.argv[1:]
x, y = int(target_x), int(target_y)
data = next(row['frame'] for line in Path('results', source_result + '.jsonl').read_text().splitlines()
            if (row := json.loads(line)).get('screen') == source_screen)
pixels = gzip.decompress(base64.b64decode(data))
area = (15, y - 34, 80, 68)
offsets = [((479 - row) * 800 + 800 - area[0] - area[2]) * 4
           for row in range(area[1], area[1] + area[3])]
signature = hashlib.blake2s(b''.join(pixels[offset:offset + area[2] * 4] for offset in offsets)).hexdigest()
move = {'name': name, 'target': [x, y], 'anchor': area, 'content': [125, 83, 650, 357],
        'signatures': [signature]}
Path(name + '.json').write_text(json.dumps({'event': '/dev/input/event0', 'screen': name, 'moves': [move]}) + '\n')
