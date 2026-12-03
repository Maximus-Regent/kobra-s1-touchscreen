ssh -o ConnectTimeout=8 kobra '
echo "queue:"; cat /tmp/panel.next 2>/dev/null; echo "lock:"; cat /tmp/panel.lock/owner 2>/dev/null
uname -r; grep -E "MemAvailable|Cma" /proc/meminfo
md5sum /useremain/home/rinkhals/apps/90-kobra-ui/main.py
ls /useremain/home/rinkhals/apps/90-kobra-ui/
echo "card0 users:"; for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q "dri/card0" && echo "${p##*/} $(cat $p/comm)"; done
echo "fb0 users:"; for p in /proc/[0-9]*; do ls -l $p/fd 2>/dev/null | grep -q "/dev/fb0" && echo "${p##*/} $(cat $p/comm)"; done
ls -l /dev/dri/; ls /sys/kernel/debug/dri/0 2>/dev/null | head
ps | grep -E "main.py|K3SysUi|kobra-ui" | grep -v grep
cat /sys/class/backlight/backlight/brightness
ls /tmp/ktouch.py /tmp/fakemoon.py 2>&1
ls /tmp | head -50; df -h /useremain | tail -1
'
