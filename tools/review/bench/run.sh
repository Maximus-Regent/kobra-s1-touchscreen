#!/bin/bash
# Reviewer reproduction: queue as review-bench, run the bench toolkit on the baseline app
# (copy with pid/log paths renamed per the lead's rule; behaviour otherwise identical).
set -u
ssh -o BatchMode=yes kobra 'grep -q "^review-bench " /tmp/panel.next 2>/dev/null || echo "review-bench $(date +%s)" >> /tmp/panel.next; cat /tmp/panel.next'
date
bash /home/z/kobra/scratch/perf/bench/run-track.sh review-bench rev1 --wait
echo "exit=$?"
date
