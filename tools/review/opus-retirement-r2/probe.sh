set -u
W=/home/z/kobra/scratch/review/opus-retirement-r2/work
cd "$W"
python3 -m pyflakes --version >/dev/null 2>&1 || { python3 -m venv "$W/venv" >/dev/null && "$W/venv/bin/pip" -q install pyflakes >/dev/null 2>&1; }
PF="python3 -m pyflakes"; [ -x "$W/venv/bin/python" ] && PF="$W/venv/bin/python -m pyflakes"
BASE=/home/z/kobra/scratch/integ/stack/L17.1-touch-grab/app
echo "== pyflakes base main.py (undefined names)"; $PF "$BASE/main.py" 2>&1 | grep -i "undefined" | sed "s#$BASE/##" | sort > base.pf; cat base.pf
echo "== pyflakes recovery main.py (undefined names)"; $PF rec/app/main.py 2>&1 | grep -i "undefined" | sed "s#rec/app/##" | sort > rec.pf; cat rec.pf
echo "== pyflakes candidate"; $PF cand/app/main.py cand/app/stock_ui.py cand/app/reboot_guard.py 2>&1 | grep -i "undefined"
echo "== diff recovery vs base main.py (stat)"; diff "$BASE/main.py" rec/app/main.py | grep -c '^[<>]'
echo "== overlay used by reboot-preflight.sh vs candidate"
cmp /home/z/kobra/scratch/perf/stockload/retirement/app/reboot_guard.py cand/app/reboot_guard.py && echo same-guard
for f in /home/z/kobra/scratch/perf/stockload/retirement/app/*; do cmp -s "$f" cand/app/${f##*/} && echo "same ${f##*/}" || echo "DIFFERS ${f##*/}"; done
echo "== rec app supervisor files == candidate?"
for f in app.sh kobra-ui.sh stock_ui.py reboot_guard.py moon.py; do cmp -s rec/app/$f cand/app/$f && echo "same $f" || echo "DIFF $f"; done
echo "== recovery methods present"
grep -n "def system_reboot\|def schedule_stock_screen\|reboot_pending = False\|Stock screen (Wi-Fi setup)\|Stock screen at next power-on\|KOBRA_UI_READY\|mark_home_ready" rec/app/main.py
