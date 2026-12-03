cd /home/z/kobra/scratch/review/motion/tools
python3 -m py_compile probe.py fake_proxy.py swipe.py && echo compiled; rm -rf __pycache__
sh -n remote.sh && bash -n session.sh && echo shells-ok
for f in *.json; do python3 -c "import json,sys; json.load(open('$f'))" && echo "$f ok"; done
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'cat /tmp/panel.next 2>/dev/null; echo "--lock:"; cat /tmp/panel.lock/owner 2>/dev/null; date +%s; grep MemAvailable /proc/meminfo; ps | grep -c "[K]3SysUi"; ls /useremain/tmp/'
