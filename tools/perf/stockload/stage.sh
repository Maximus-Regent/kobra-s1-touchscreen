#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
mkdir -p results
tar -czf - runner.py sample.py proxy.py touch.py main.py moon.py -C .. --transform='s,^baseline/moon.py$,baseline-moon.py,' baseline/moon.py |
  ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'umask 077; grep -q "^stockload " /tmp/panel.lock/owner && test ! -e /tmp/stockload/active && mkdir -p /tmp/stockload && tar -xzf - -C /tmp/stockload'
