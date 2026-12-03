"""Benchmark the existing numpy-free tint operations as an ACE alternative."""
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median, quantiles
import sys
from time import perf_counter_ns

from check_widget import STATES

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hero_tint import channel_table, composite, composite_patch, inflate


def bench(pack, output):
    info = json.loads((pack / 'manifest.json').read_text())
    width, height = info['width'], info['height']

    def render(colours, selected, led):
        dst = bytearray(inflate(pack / info['base'], width * height * 4, info['base_bytes']))
        occupancy = ''.join('0' if color is None else '1' for color in colours)
        for match in re.finditer('0+', occupancy):
            key = '1234'[match.start():match.end()]
            patch = info['empty_patches'][key]
            pixels = inflate(pack / patch['file'], patch['w'] * patch['h'] * 4, patch['bytes'])
            composite_patch(dst, width, patch, pixels)
        masks = [(info['spool_masks'][str(slot)], color) for slot, color in enumerate(colours, 1) if color is not None]
        if selected is not None:
            masks.append((info['leds'][str(selected)], led))
        for mask, color in masks:
            tables = tuple(channel_table((color >> n) & 255) for n in (0, 8, 16))
            alpha = inflate(pack / mask['file'], mask['w'] * mask['h'], mask['bytes'])
            composite(dst, width, mask, alpha, tables)
        return dst

    hashes = {key: sha256(render(*state)).hexdigest() for key, state in STATES.items()}
    assert hashes == json.loads((output / 'host-widget.json').read_text())['hashes']
    times = []
    for _ in range(10):
        for state in STATES.values():
            started = perf_counter_ns()
            render(*state)
            times.append((perf_counter_ns() - started) / 1e6)
    result = dict(median_ms=median(times), p90_ms=quantiles(times, n=10)[8], samples_ms=times)
    (output / 'host-python.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'Python composite: {result["median_ms"]:.2f} ms median, {result["p90_ms"]:.2f} ms p90, {len(times)} samples')


if __name__ == '__main__':
    bench(Path(sys.argv[1]), Path(sys.argv[2]))
