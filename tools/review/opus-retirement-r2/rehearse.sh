#!/usr/bin/env bash
# Report-only rehearsal: everything happens under $W. Nothing writes into retirement/.
set -euo pipefail
R=/home/z/kobra/scratch/review/opus-retirement-r2
W=$R/work
EV=/home/z/kobra/scratch/perf/stockload/retirement/20261203T032724Z.PkWnwb
BASE=/home/z/kobra/scratch/integ/stack/L17.1-touch-grab
UX=/home/z/kobra/scratch/ux-fix1/work
[ -d "$W" ] && rm -rf -- "$W"
mkdir -p "$W"
cd "$W"
mkdir ev
cp -a "$EV"/. ev/
sha256sum ev/*.tar.gz ev/RETIREMENT-L17-r2.diff ev/verify.py ev/promote-recovery.sh ev/make-recovery.py
mkdir cand rec
tar -xzf ev/L17-r2-stock-retirement.tar.gz -C cand
tar -xzf ev/L17-same-boot-recovery.tar.gz -C rec
( cd cand/app && sha256sum --quiet -c ../SHA256SUMS && echo "candidate manifest OK ($(wc -l < ../SHA256SUMS) entries)" )
( cd rec/app && sha256sum --quiet -c ../SHA256SUMS && echo "recovery manifest OK ($(wc -l < ../SHA256SUMS) entries)" )
ls -la rec/app/.keep-stock-ui rec/app/.no-auto-reboot
echo "--- candidate vs base (files that differ/new)"
( cd "$BASE/app" && sha256sum --quiet -c "$BASE/SHA256SUMS" && echo base manifest OK )
diff -rq "$BASE/app" cand/app || true
echo "--- recovery vs base"
diff -rq "$BASE/app" rec/app || true
echo "--- candidate vs retirement/app-l17 overlay"
for f in /home/z/kobra/scratch/perf/stockload/retirement/app-l17/*; do cmp "$f" cand/app/${f##*/} && echo "same ${f##*/}"; done
echo "--- apply diff to base copy and compare with candidate"
mkdir base && cp -a "$BASE/app" base/app
patch --batch --fuzz=0 -p1 -d base < ev/RETIREMENT-L17-r2.diff >/dev/null
diff -rq base/app cand/app && echo "patched base == candidate"
echo "--- apply diff to UX1 work copy (copy)"
mkdir ux && cp -a "$UX/app" ux/app
sha256sum ux/app/main.py
patch --batch --fuzz=0 -p1 -d ux < ev/RETIREMENT-L17-r2.diff | grep -v '^patching' || true
python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" ux/app/main.py && echo "ux main.py parses"
sh -n cand/app/kobra-ui.sh && sh -n cand/app/app.sh && echo "sh -n ok"
command -v busybox && busybox sh -n cand/app/kobra-ui.sh || echo "busybox not installed"
echo "--- verify.py rehearsal on extracted candidate (copy)"
cd "$W/ev"
PYTHONDONTWRITEBYTECODE=1 python3 verify.py "$W/cand/app" "$W/ev/L17-same-boot-recovery.tar.gz"
echo REHEARSAL-PASSED
