#!/bin/bash
ssh -o BatchMode=yes kobra 'ps | grep -E "review-bench" | grep -v grep; rm -rf /tmp/review-bench /useremain/tmp/review-bench; ls -d /tmp/review-bench /useremain/tmp/review-bench 2>&1; grep -c "^review-bench" /tmp/panel.next'
rm -f /tmp/kobra-bench-review-bench.run
mkdir -p /home/z/kobra/scratch/review/bench/results
cp -r /home/z/kobra/scratch/perf/review-bench/results/rev1 /home/z/kobra/scratch/review/bench/results/ && cp /home/z/kobra/scratch/perf/review-bench/main.py /home/z/kobra/scratch/review/bench/results/rev1/app-main.py && rm -rf /home/z/kobra/scratch/perf/review-bench
ls /home/z/kobra/scratch/review/bench/results/rev1; ls -d /home/z/kobra/scratch/perf/review-bench 2>&1
