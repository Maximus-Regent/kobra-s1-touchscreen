"""Return success only when the complete printer-only packed turntable is present."""
from pathlib import Path
import json
import re
import sys


root = Path(sys.argv[1])
sample = '--sample' in sys.argv[2:]
try:
    data = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    count = data['frame_count']
    assert data['format'] == 'xrgb8888-zlib'
    if sample:
        assert 2 <= count < 72
        assert (root.parent / 'verification.ok').read_text().strip() == data['pack_id']
    else:
        assert count == 72
    assert re.fullmatch(r'[0-9a-f]{64}', data['pack_id'])
    frames = sorted(data['frames'], key=lambda frame: frame['index'])
    assert [frame['index'] for frame in frames] == list(range(count))
    for frame in frames:
        assert 'spool_masks' not in frame and 'empty_patches' not in frame
        for variant in ('light_on', 'light_off'):
            files = [(frame[variant], frame['bytes'][variant])]
            layers = frame.get('filament', {}).get(variant, {})
            files.extend((rect['file'], rect['bytes']) for rect in layers.values())
            for name, size in files:
                path = Path(name)
                assert not path.is_absolute() and '..' not in path.parts
                assert type(size) is int and size > 0 and (root / path).stat().st_size == size
except (OSError, AssertionError, ValueError, KeyError, TypeError):
    raise SystemExit(1)
