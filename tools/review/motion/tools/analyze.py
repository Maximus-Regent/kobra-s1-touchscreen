"""Summarize a review-motion trace: input, callbacks, renders, stalls, POSTs (relative ms)."""
import json, sys
from pathlib import Path

KEEP = {'inject', 'indev', 'call', 'action', 'render', 'handler', 'oversleep', 'gc', 'notice'}
for p in sys.argv[1:]:
    p = Path(p)
    d = json.loads(p.read_text())
    ev = d['events']
    print('=' * 8, p.parent.name, 'files', d['files'], 'cpu_ms', d['cpu_ms'], 'minMem', d['min_available_kib'],
          'rss', d['max_rss_kib'])
    s0 = d.get('start_monotonic')
    for e in ev:
        if e[1] in KEEP:
            print('  %8.0f %s' % (e[0], json.dumps(e[1:])[:150]))
        elif e[1] == 'animation':
            print('  %8.0f anim %s' % (e[0], e[3:]))
        elif e[1] == 'refresh' and e[3] > 60:
            print('  %8.0f refresh %.0fms %dpx' % (e[0], e[3], e[4]))
    posts = (d.get('post_log') or '').splitlines()
    for line in posts:
        parts = line.split()
        try:
            rel = (float(parts[1]) - s0) * 1000
            print('  %8.0f POST %s' % (rel, ' '.join(parts[2:])))
        except Exception:
            print('  POST', line)
    print('  total POSTs:', len(posts))
