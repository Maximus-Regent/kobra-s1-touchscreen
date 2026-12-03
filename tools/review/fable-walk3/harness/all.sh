#!/bin/bash
# all.sh JOURNEY...  run journeys in parallel (each is its own app process and its own fake printer)
cd /home/z/kobra/scratch/review/fable-walk3
pids=()
for j in "$@"; do
  TAIL=3 bash harness/go.sh "$j" > "work/run-$j.out" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
for j in "$@"; do echo "== $j: $(grep -c '^== step' log-$j.txt) steps; $(tail -n 1 work/run-$j.out)"; done
grep -n '!!' $(printf 'log-%s.txt ' "$@") | cut -c1-300
