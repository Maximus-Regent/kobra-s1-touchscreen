restore(){
  log "restoring normal app"
  ssh kobra "for p in \$(ps | grep -E 'python main.py|python wrap|fakemoon|ktouch' | grep -v grep | awk '{print \$1}'); do kill -9 \$p; done; rm -f /tmp/fake.json; cd $DEPLOY && sh app.sh start"
  for i in $(seq 1 30); do
    sleep 5
    if ssh kobra "ps | grep -E 'python main.py' | grep -v grep" >/dev/null; then log "normal app running"; break; fi
  done
  ssh kobra 'cat /tmp/panel.lock/owner 2>/dev/null | grep -q "^design " && rm -rf /tmp/panel.lock && echo released'
  log "held $(( $(date +%s) - ${T0:-$(date +%s)} )) s"
}
