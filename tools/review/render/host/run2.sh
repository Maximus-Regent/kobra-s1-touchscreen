#!/bin/bash
# run2.sh SCRIPT OUTDIR APP(render|base) [ENV=VAL...]: isolated host run (port 7299, /tmp/review-render).
RR=/tmp/review-render
D=/home/z/kobra/scratch/review/render/host
mkdir -p $RR/run $RR/gcodes
ln -sfn /home/z/kobra/scratch/design/assets/src-fonts $RR/run/fonts
# a few real sliced projects (symlinks, so a test can "delete" one without touching the source)
if [ -z "$(ls $RR/gcodes)" ]; then
  (cd /home/z/design-host/gcodes && ls *.gcode.3mf | head -8 | while IFS= read -r f; do ln -sfn "/home/z/design-host/gcodes/$f" "$RR/gcodes/$f"; done)
fi
echo '{"status": {}}' > $RR/fake.json
rm -f $RR/posts.log $RR/app.log
pkill -f "$D/proxy.py" 2>/dev/null
python3 $D/proxy.py & FM=$!
sleep 0.5
S=$1; O=$2; A=$3; shift 3
env "$@" /home/z/venv-design/bin/python $D/sim2.py "$S" "$O" $D/app-$A 2>&1 | grep -v "^$"
kill $FM 2>/dev/null
[ -s $RR/posts.log ] && echo "POSTs swallowed:" && cat $RR/posts.log
echo "tracebacks: $(grep -c Traceback $RR/app.log 2>/dev/null)"
