#!/usr/bin/env bash
# Report-only rehearsal: everything happens under $W. Nothing writes into retirement/ or ~.
set -euo pipefail
R=/home/z/kobra/scratch/review/opus-retirement-r3
W=$R/work
EV=/home/z/kobra/scratch/perf/stockload/retirement/20261203T035751Z.PGes6m
BASE=/home/z/kobra/scratch/integ/stack/L17.2
[ -d "$W" ] && rm -rf -- "$W"
mkdir -p "$W"; cd "$W"
mkdir ev; cp -a "$EV"/. ev/
echo "--- hashes"
sha256sum ev/*.tar.gz ev/RETIREMENT-L17.2-r3.diff ev/verify.py ev/verify-terminal-rollback.py ev/make-recovery.py ev/promote-recovery.sh ev/deploy-kit/*
echo "--- base"
sha256sum "$BASE/SHA256SUMS" "$BASE/app/main.py"
( cd "$BASE/app" && sha256sum --quiet -c ../SHA256SUMS && echo "base manifest OK ($(wc -l < ../SHA256SUMS))" )
mkdir cand rec
tar -xzf ev/L17.2-r3-stock-retirement.tar.gz -C cand
tar -xzf ev/L17.2-r3-same-boot-recovery.tar.gz -C rec
( cd cand/app && sha256sum --quiet -c ../SHA256SUMS && echo "candidate manifest OK ($(wc -l < ../SHA256SUMS))" )
( cd rec/app && sha256sum --quiet -c ../SHA256SUMS && echo "recovery manifest OK ($(wc -l < ../SHA256SUMS))" )
echo "--- dotfiles"
ls -la cand/app | grep ' \.[a-z]' || true
ls -la rec/app | grep ' \.[a-z]' || true
echo "--- candidate vs base"
diff -rq "$BASE/app" cand/app || true
echo "--- recovery vs base"
diff -rq "$BASE/app" rec/app || true
echo "--- recovery vs candidate (shared files)"
for f in app.sh kobra-ui.sh stock_ui.py reboot_guard.py moon.py; do cmp cand/app/$f rec/app/$f && echo "same $f"; done
cmp cand/app/reboot_guard.py ev/deploy-kit/reboot_guard.py && echo "kit guard == candidate guard"
echo "--- apply diff (fuzz 0) to base copy"
mkdir base && cp -a "$BASE/app" base/app
patch --batch --fuzz=0 -p1 -d base < ev/RETIREMENT-L17.2-r3.diff
diff -rq base/app cand/app && echo "patched base == candidate"
sh -n cand/app/kobra-ui.sh && sh -n cand/app/app.sh && sh -n ev/promote-recovery.sh && echo "sh -n ok"
dash -n cand/app/kobra-ui.sh && dash -n cand/app/app.sh && echo "dash -n ok" || true
command -v busybox || echo "busybox not installed"
echo "--- verify.py (candidate copy, recovery copy)"
cd "$W/ev"
PYTHONDONTWRITEBYTECODE=1 python3 verify.py "$W/cand/app" "$W/ev/L17.2-r3-same-boot-recovery.tar.gz"
echo "--- terminal rollback (kit copy)"
PYTHONDONTWRITEBYTECODE=1 python3 verify-terminal-rollback.py "$W/ev/deploy-kit"
echo REHEARSAL-PASSED
