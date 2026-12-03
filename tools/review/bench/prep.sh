#!/bin/bash
# Leftover check + build a review-bench app copy = baseline with pid/log paths moved off the deployed names.
pgrep -af "run-track.sh review-bench|panel-run.sh rev1" || echo "no leftover local runner"
d=/home/z/kobra/scratch/perf/review-bench
mkdir -p $d
sed -e "s#'/tmp/kobra-ui-app.pid'#'/tmp/review-bench/app.pid'#" \
    -e "s#RotatingFileHandler('/tmp/kobra-ui.log'#RotatingFileHandler('/tmp/review-bench/app.log'#" \
    /home/z/kobra/scratch/perf/baseline/main.py > $d/main.py
cp /home/z/kobra/scratch/perf/baseline/moon.py $d/moon.py
diff /home/z/kobra/scratch/perf/baseline/main.py $d/main.py
ssh -o BatchMode=yes kobra 'cat /tmp/panel.next; cat /tmp/panel.lock/owner 2>/dev/null'
