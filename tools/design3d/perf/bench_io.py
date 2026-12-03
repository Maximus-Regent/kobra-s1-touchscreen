"""Read-only storage/inflate timing on the printer, with no display or input setup."""
import json
import os
import statistics
import time
import zlib
from pathlib import Path


def pair(samples):
    ordered = sorted(samples)
    return [round(statistics.median(ordered), 3), round(ordered[(len(ordered) * 9 - 1) // 10], 3)]


root = Path('/useremain/tmp/design3d/packs')
for fmt in ('xrgb8888', 'rgb888', 'rgb565', 'xrgb8888-zlib', 'rgb565-zlib', 'png'):
    pack = root / fmt
    manifest = json.loads((pack / 'manifest.json').read_text())
    paths = [pack / frame['light_on'] for frame in manifest['frames']]
    scratch = bytearray(320 * 428 * 4)
    warm, cold, decode = [], [], []
    for path in paths[:24]:
        with path.open('rb', buffering=0) as fp:
            os.posix_fadvise(fp.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            t = time.perf_counter_ns()
            count = fp.readinto(scratch)
            cold.append((time.perf_counter_ns() - t) / 1e6)
            fp.seek(0)
            t = time.perf_counter_ns()
            fp.readinto(scratch)
            warm.append((time.perf_counter_ns() - t) / 1e6)
        if fmt.endswith('-zlib'):
            payload = memoryview(scratch)[:count]
            t = time.perf_counter_ns()
            zlib.decompress(payload)
            decode.append((time.perf_counter_ns() - t) / 1e6)
    print(json.dumps(dict(fmt=fmt, cold_ms=pair(cold), warm_ms=pair(warm),
                          decode_ms=pair(decode) if decode else None,
                          on_bytes_72=round(sum(path.stat().st_size for path in paths) * 72 / len(paths)),
                          off_bytes_72=round(sum((pack / frame['light_off']).stat().st_size
                                                 for frame in manifest['frames']) * 72 / len(paths)))), flush=True)
