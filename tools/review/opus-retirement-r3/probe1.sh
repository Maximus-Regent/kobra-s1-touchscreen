#!/bin/bash
cd /home/z/kobra/scratch/perf/stockload/retirement/20261203T035751Z.PGes6m
for f in promote-recovery.sh make-recovery.py verify-terminal-rollback.py deploy-kit/deploy.sh deploy-kit/rollback.sh; do echo "=== $f"; cat "$f"; done
echo ====
for f in deploy-kit/*; do b=$(basename "$f"); cmp -s "$f" "/home/z/kobra/scratch/deploy/$b" && echo "same $b" || echo "DIFF $b"; done
cmp -s deploy-kit/reboot_guard.py /home/z/kobra/scratch/perf/stockload/retirement/app-l172/reboot_guard.py && echo "kit guard == app-l172 guard"
echo === r2 rehearse
cat /home/z/kobra/scratch/review/opus-retirement-r2/rehearse.sh
