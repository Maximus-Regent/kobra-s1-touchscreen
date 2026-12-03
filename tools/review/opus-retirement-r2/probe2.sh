W=/home/z/kobra/scratch/review/opus-retirement-r2/work
ls -d $W/venv 2>&1
python3 -m pyflakes --version 2>&1 | head -2
$W/venv/bin/python -m pyflakes --version 2>&1 | head -2
for f in rec/app/main.py cand/app/main.py; do echo "== $f"; ($W/venv/bin/python -m pyflakes $W/$f 2>/dev/null || python3 -m pyflakes $W/$f) 2>&1 | grep -v "imported but unused\|assigned to but never used\|redefinition of unused" | head -10; done
