#!/bin/bash
set -e
A=/home/z/kobra/scratch/design/assets
python3 - <<'PY'
import json, subprocess
A='/home/z/kobra/scratch/design/assets/'
info=json.load(open(A+'src-lucide/info.json'))
names=['house','folder','folder-open','sliders-horizontal','settings','pause','play','square','rotate-ccw','refresh-cw','power','trash-2','arrow-down-to-line','arrow-up-from-line','thermometer','move','menu','sun','chevron-left','chevron-right','chevron-down','arrow-down-wide-narrow','info','triangle-alert','x','check','wifi','wifi-off','layers','clock','gauge','flame','disc-3','zap-off','monitor','unplug','circle-check','file']
names.extend(['image-off', 'hard-drive', 'circle-alert'])
cps=[]
m={}
for n in names:
    c=int(info[n]['encodedCode'].strip(chr(92)),16); cps.append(c); m[n]=c
json.dump(m, open(A+'lucide-sub.json','w'), indent=0)
subprocess.check_call(['python3','-m','fontTools.subset',A+'src-lucide/lucide.ttf','--unicodes='+','.join('U+%04X'%c for c in cps),'--output-file='+A+'lucide-sub.ttf','--no-hinting'])
print(len(cps))
PY
ls -la $A/lucide-sub.ttf; cat $A/lucide-sub.json | tr '\n' ' '
