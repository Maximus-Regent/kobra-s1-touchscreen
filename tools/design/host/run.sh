#!/bin/bash
# run.sh SCRIPT OUTDIR [APPDIR]: tunnel + local fake Moonraker + headless app; screenshots into OUTDIR.
H=/home/z/design-host
D=/home/z/kobra/scratch/design
mkdir -p $H/run $H/cache
ln -sfn $D/assets/src-fonts $H/run/fonts
ln -sfn ${3:-$D/app}/assets $H/run/assets
ln -sfn ${3:-$D/app}/thumbs.py $H/run/thumbs.py
pkill -f "17125:127.0.0.1:7125" 2>/dev/null; ssh -f -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=5 -o ServerAliveCountMax=2 -L 17125:127.0.0.1:7125 kobra || echo "tunnel failed: replaying recorded reads"
pkill -f fakemoon_host.py; rm -f $H/fake-posts.log
echo '{"status": {}}' > $H/fake.json
python3 $D/host/fakemoon_host.py & FM=$!
sleep 0.5
THUMBS_FFMPEG=/home/z/venv-design/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2 /home/z/venv-design/bin/python $D/host/sim.py "$1" "$2" ${3:-} 2>&1 | grep -v "^$"
kill $FM 2>/dev/null
[ -s $H/fake-posts.log ] && echo "POSTs swallowed:" && cat $H/fake-posts.log
grep -c Traceback /tmp/kobra-ui.log 2>/dev/null
