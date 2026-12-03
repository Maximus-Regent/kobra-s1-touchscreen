#!/bin/bash
# Re-run every journey on the newest layer into work/l16 and compare what is on screen with the L12 run.
R=/home/z/kobra/scratch/review/fable-walk1
export WALK_APP=/home/z/kobra/scratch/integ/stack/L16-printmode/app WALK_OUT=$R/work/l16 TAIL=1
mkdir -p $WALK_OUT
for j in j1 j2 j3 j4 j5 j6; do bash $R/harness/run.sh $j | tail -1; done
norm() { grep -v 'PM$\|GB free\|done [0-9]*:[0-9]* PM\|Finished at' "$1" | sed 's/[0-9]*:[0-9][0-9] PM//'; }
for j in j1 j2 j3 j4 j5 j6; do echo "== $j: $(diff <(norm $R/log-$j.txt) <(norm $WALK_OUT/log-$j.txt) | grep -c '^[<>]') differing lines"; diff <(norm $R/log-$j.txt) <(norm $WALK_OUT/log-$j.txt) | head -12; done
ls -d /home/z/kobra/scratch/integ/stack/L1*/app/cache 2>/dev/null
