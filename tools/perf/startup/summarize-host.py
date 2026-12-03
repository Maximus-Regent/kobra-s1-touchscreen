#!/usr/bin/env python3
"""Extract the medians from the host startup phase logs."""
from pathlib import Path
import re
from statistics import median
import sys


folder = Path(sys.argv[1])
for arm in ('base', 'candidate'):
    metrics = {}

    def add(name, value):
        metrics.setdefault(name, []).append(float(value))

    for filename in sorted(folder.glob(f'{arm}-*.log')):
        data = filename.read_text()
        for label in ('LVGL import', 'App imports', 'App constructor', 'Initial view built to first flush'):
            match = re.search(re.escape(label) + r' ([\d.]+)ms', data)
            if match:
                add(label, match[1])
        add('App constructor to Home flush', re.search(r'app to Home flush ([\d.]+)ms', data)[1])
        if arm != 'candidate':
            continue
        before_flush = data.split('first LVGL frame rendered:', 1)[0]
        init = float(re.search(r'uptime=([\d.]+)\] LVGL and input initialized', data)[1])
        built = float(re.search(r'uptime=([\d.]+)\] first view built:', data)[1])
        constructor = metrics['App constructor'][-1]
        pipeline = re.search(r'uptime=([\d.]+)\] display pipeline initialized \(([^,]+), ([\d.]+)ms\)', data)
        if pipeline:
            flushed = float(re.search(r'uptime=([\d.]+)\] first LVGL frame rendered:', data)[1])
            add('Display pipeline setup [' + pipeline[2] + ']', pipeline[3])
            add('Pipeline ready to first flush', (flushed - float(pipeline[1])) * 1000)
            constructor -= (flushed - built) * 1000
        add('App to LVGL/input ready', constructor - (built - init) * 1000)
        add('LVGL/input ready to Home built', (built-init) * 1000)
        add('Font opens through first flush', sum(float(ms) for ms in re.findall(r'font \S+ ([\d.]+)ms', before_flush)))

    if not metrics:
        continue
    print(arm)
    for label, times in metrics.items():
        print(f'  {label} {median(times):.1f} ms ({min(times):.1f}–{max(times):.1f})')
