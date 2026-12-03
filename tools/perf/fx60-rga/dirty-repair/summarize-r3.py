"""Summarize host rail pacing and per-tab projection with L17.7 context."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def quantiles(values):
    values = sorted(values)
    return [round(median(values), 3), round(values[ceil(len(values) * .95) - 1], 3)] if values else None


def records(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.startswith('{')]


def host(path):
    rows = records(path)
    taps = [row for row in rows if row['event'] == 'live-tap']
    moved = [row for row in taps if row.get('press_result') in ('repaired', 'projected')]
    return {
        'summary': next(row for row in rows if row['event'] == 'live-summary'),
        'release_prep_ms': quantiles([row['prep_ms'] for row in taps]),
        'prepared_on_press': len(moved),
        'reused_at_release': sum(not row['phases_ms']['projection'] for row in moved),
        'press_work_ms': quantiles([row['press_prep_ms'] for row in moved]),
        'by_tab_projection_ms': {
            tab: quantiles([row['phases_ms']['projection'] for row in taps if row['tab'] == tab
                            and row['phases_ms']['projection']])
            for tab in ('filament', 'settings')
        },
        'oracle_matches': sum(row.get('rgb_match', False) is True for row in rows),
    }


here = Path(__file__).resolve().parent
panel = records(here.parents[2] / 'integ/evidence/panel-design-dirty-tabs-l177/production-samples.jsonl')
physical_slides = [row for row in panel if row['path'] == 'slide']
gaps = [round((b['ns'] - a['ns']) / 13_120_000) for row in physical_slides
        for a, b in zip(row['frames'], row['frames'][1:])]
print(json.dumps({
    'physical_L17_7': {'gaps_vblanks': Counter(gaps),
                       'cuts': [dict(tab=row['tab'], timings=row['prep']) for row in panel if row['path'] == 'cut']},
    'host': {str(path.parent.name): host(path) for path in map(Path, sys.argv[1:])},
}, indent=2))
