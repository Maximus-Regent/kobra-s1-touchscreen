#!/bin/bash
# Copy the prototype to /useremain/tmp/design/app on the printer (no panel lock needed: nothing draws).
A=/home/z/kobra/scratch/design/app
ssh kobra 'mkdir -p /useremain/tmp/design/app/assets/icons && ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts /useremain/tmp/design/app/fonts'
# lead rule: a test copy never writes the deployed app's pid file or log
ssh kobra 'mkdir -p /tmp/design'
sed -e 's|/tmp/kobra-ui-app.pid|/tmp/design/app.pid|g' -e 's|/tmp/kobra-ui.log|/tmp/design/app.log|g' $A/main.py | ssh kobra 'cat > /useremain/tmp/design/app/main.py'
ssh kobra 'grep -c "kobra-ui-app.pid\|/tmp/kobra-ui.log" /useremain/tmp/design/app/main.py' | grep -qx 0 || { echo "STAGE: pid/log paths not rewritten"; exit 1; }
scp -q $A/moon.py $A/thumbs.py $A/thumbs_lv.py /home/z/kobra/scratch/design/tools/prewarm.py kobra:/useremain/tmp/design/app/
scp -q $A/assets/hero.bin $A/assets/lucide-sub.ttf $A/assets/lucide-sub.json kobra:/useremain/tmp/design/app/assets/
scp -q $A/assets/icons/icons.pack $A/assets/icons/icons.json kobra:/useremain/tmp/design/app/assets/icons/
ssh kobra 'du -sh /useremain/tmp/design/app; grep MemAvailable /proc/meminfo'
