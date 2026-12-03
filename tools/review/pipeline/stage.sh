set -e
B=/home/z/kobra/scratch/perf/baseline; P=/home/z/kobra/scratch/perf/pipeline; RV=/home/z/kobra/scratch/review/pipeline
S=$(mktemp -d); mkdir -p $S/base $S/cand $S/cand2
cp $B/main.py $B/moon.py $S/base/
for a in cand cand2; do cp $P/main.py $P/moon.py $P/fbdev_180.py $P/kms_display.py $P/thumb_cache.py $S/$a/; done
for a in base cand cand2; do sed -i "s#/tmp/kobra-ui-app.pid#/tmp/review-pipeline/$a/app.pid#; s#/tmp/kobra-ui.log#/tmp/review-pipeline/$a/app.log#" $S/$a/main.py; grep -c "review-pipeline/$a" $S/$a/main.py; done
cp $RV/rp.py $RV/session.sh $S/
python3 -m py_compile $S/rp.py
ssh kobra 'rm -rf /tmp/review-pipeline; mkdir -p /tmp/review-pipeline /useremain/tmp/review-pipeline'
tar -C $S -cf - . | ssh kobra 'tar -xf - -C /tmp/review-pipeline; for a in base cand cand2; do ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts /tmp/review-pipeline/$a/fonts; ln -sfn /useremain/tmp/review-pipeline/cache /tmp/review-pipeline/$a/cache; done; rm -rf /useremain/tmp/review-pipeline/cache; cp -r /useremain/home/rinkhals/apps/90-kobra-ui/cache /useremain/tmp/review-pipeline/cache; ls -la /tmp/review-pipeline /tmp/review-pipeline/cand; du -sh /tmp/review-pipeline; which usleep'
rm -rf $S
ssh kobra 'ls /tmp/ktouch.py /tmp/fakemoon.py' >/dev/null 2>&1 || { scp -q /home/z/kobra/scratch/ktouch.py /home/z/kobra/scratch/fakemoon.py kobra:/tmp/; echo "restored ktouch/fakemoon"; }
