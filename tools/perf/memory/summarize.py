"""Summarize paired runs and elapsed soak samples, omitting native log lines."""
import json
from pathlib import Path
from statistics import median
import sys


def load(path):
    with path.open(encoding='utf-8', errors='replace') as source:
        return [json.loads(line) for line in source if line.startswith('{') and line.rstrip().endswith('}')]


def show(path):
    samples = load(path)
    end = next((row for row in reversed(samples) if row.get('phase') == 'end'), None)
    if end:
        malloc = end.get('malloc_bytes', {})
        print(f'{path.stem:24} RSS {end["Rss"]:5} Anon {end["Anonymous"]:5} '
              f'LVGL {end["lvgl_widgets"]:3} Python {end["objects"]:5} '
              f'arenas {malloc.get("arena", 0):8} traced {end.get("python_traced_bytes", 0):8}')
    if 'soak' in path.stem or 'durable' in path.stem:
        minutes = [row for row in samples if row.get('phase') == 'minute']
        if minutes:
            keys = ('Rss', 'Anonymous', 'objects', 'cffi_objects', 'lvgl_widgets', 'retained_roots')
            print(f'{path.stem} {len(minutes)} samples through {minutes[-1]["seconds"]:.1f}s')
            for key in keys:
                measurements = [row[key] for row in minutes]
                print(f'  {key:16} min {min(measurements):5} median {median(measurements):5g} '
                      f'max {max(measurements):5} first {measurements[0]:5} last {measurements[-1]:5}')
                if len(measurements) >= 20:
                    print(f'                   first 10 median {median(measurements[:10]):5g} '
                          f'last 10 median {median(measurements[-10:]):5g}')
            print(' ', (end or minutes[-1])['coverage'])
            if len(minutes) > 1:
                gaps = [after['seconds'] - before['seconds'] for before, after in zip(minutes, minutes[1:])]
                print(f'  Sample gap {min(gaps):.2f} to {max(gaps):.2f}s')
    if path.parent.name == 'panel':
        sampled = [row for row in samples if 'Rss' in row and row.get('seconds', 0) > 5]
        if sampled:
            print(path.stem, 'n', len(sampled), 'RSS KiB', min(row['Rss'] for row in sampled),
                  median(row['Rss'] for row in sampled), max(row['Rss'] for row in sampled),
                  'MemAvailable min', min(row['system_kib']['MemAvailable'] for row in sampled),
                  'score', sampled[-1]['oom_score'], 'adj', sampled[-1]['oom_score_adj'],
                  'views', sorted({row['view'] for row in sampled if row['view']}))


for filename in sys.argv[1:]:
    show(Path(filename))
