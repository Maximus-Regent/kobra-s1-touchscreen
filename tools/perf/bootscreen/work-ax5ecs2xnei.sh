set -e
cd scratch/perf/bootscreen
sleep 45
ssh -o ConnectTimeout=5 kobra '
  cat /tmp/panel.lock/owner 2>/dev/null
  head -1 /tmp/panel.next 2>/dev/null
  if grep -q "^bootscreen " /tmp/panel.next 2>/dev/null; then
    grep "^bootscreen " /tmp/panel.next
  else
    echo "bootscreen $(date +%s)" >> /tmp/panel.next
    printf "%s\n" "bootscreen entry was absent; appended once"
  fi
'
sleep 45
bash run-panel.sh wait

