#!/bin/bash
# Run the deployed app against the fake Moonraker (tools/fakemoon/fakemoon.py on :7199) with an
# overlay JSON that forces a printer state, so every screen can be exercised without touching the
# real printer. Reads are forwarded to the real Moonraker; POSTs are swallowed and logged.
#
#   KOBRA_HOST=root@<printer-ip> ./kfake.sh start '<overlay-json>' [dim-after-s] [settle-s]
#   ./kfake.sh set '<overlay-json>'     # change the overlay live
#   ./kfake.sh stop                     # kill the fake + app, restart the normal app
#
# Copy fakemoon.py to /tmp/ on the printer first (scp tools/fakemoon/fakemoon.py ...:/tmp/).
host=${KOBRA_HOST:?set KOBRA_HOST=root@<printer-ip>}
app=/useremain/home/rinkhals/apps/90-kobra-ui
case "$1" in
start)
  ssh "$host" "echo '$2' > /tmp/fake.json; rm -f /tmp/fake-posts.log; for p in \$(ps | grep -E 'kobra-ui.sh|python main.py|fakemoon' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done; nohup python /tmp/fakemoon.py >/tmp/fakemoon.out 2>&1 </dev/null & cd $app; KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_DIM_AFTER=${3:-180} KOBRA_DEBUG=1 nohup nice -n 10 python main.py >>/tmp/kobra-ui.out 2>&1 </dev/null & sleep ${4:-8}" ;;
set) ssh "$host" "echo '$2' > /tmp/fake.json" ;;
stop) ssh "$host" "for p in \$(ps | grep -E 'python main.py|fakemoon' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done; rm -f /tmp/fake.json; cd $app && sh app.sh start" ;;
*) echo "usage: $0 start JSON [dim] [settle] | set JSON | stop" >&2; exit 2 ;;
esac
