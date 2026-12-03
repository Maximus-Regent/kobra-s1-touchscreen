#!/bin/bash
# WSL: wait for our queue turn, then run session.sh detached on the printer and collect its output.
D=/home/z/kobra/scratch/review/pipeline; OUT=$D/session.log; L=$D/waiter.log
end=$((SECONDS + 9000))
while ((SECONDS < end)); do
  ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'test -f /tmp/review-pipeline/session.sh && test -f /tmp/ktouch.py && test -f /tmp/fakemoon.py' >/dev/null 2>&1 || { bash $D/stage.sh >> $L 2>&1; bash $D/requeue.sh >> $L 2>&1; }
  st=$(ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'grep -q "^review-pipeline " /tmp/panel.next 2>/dev/null || echo "review-pipeline $(date +%s)" >> /tmp/panel.next; h=$(head -n1 /tmp/panel.next 2>/dev/null | cut -d" " -f1); [ -d /tmp/panel.lock ] && echo "busy $(cat /tmp/panel.lock/owner) head=$h" || echo "free head=$h"' 2>&1)
  echo "$(date +%T) $st" >> $L
  if [[ $st == "free head=review-pipeline" ]]; then
    ssh kobra 'cd /tmp/review-pipeline && rm -f session.out && (nohup sh session.sh > session.out 2>&1 </dev/null &) ; sleep 3; cat session.out' >> $L
    if ssh kobra 'grep -q -E "NOTMYTURN|^LOCKED" /tmp/review-pipeline/session.out'; then sleep 20; continue; fi
    while ((SECONDS < end)); do
      sleep 20
      ssh kobra 'test -f /tmp/review-pipeline/session.out' || { echo "session.out vanished" >> $L; break; }
      if ssh kobra 'grep -q -E "released|lock kept|RESTORE PROBLEM|MISSING|too low|still running|missing at start" /tmp/review-pipeline/session.out'; then break; fi
    done
    sleep 3
    ssh kobra 'cat /tmp/review-pipeline/session.out' > $OUT
    echo "SESSION FINISHED" >> $L
    exit 0
  fi
  sleep 20
done
echo "waiter timed out" >> $L
