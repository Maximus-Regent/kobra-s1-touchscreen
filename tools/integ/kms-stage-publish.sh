#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
candidate=kms-stage/app
baseline=../../project/app
panel=evidence/panel-kms
host=evidence/kms-host
backup=kms-stage/previous-app
test -d "$candidate"
test ! -e "$backup"
for suite in design s1 s2 s3 s4 fix-checks; do
    grep -F 'DONE fails=[]' "$host/$suite/harness.log" >/dev/null
done
grep -F 'Native LVGL checks passed' "$host/motion.log" >/dev/null
grep -F 'Bench hook emitted' "$host/bench.log" >/dev/null
grep -F 'Main loop selects both descriptors' "$host/pipeline.log" >/dev/null
grep -F 'Local retained-root and state checks passed' "$host/local.log" >/dev/null
grep -F 'Two additional backlogged contacts' "$host/pointer-queued.log" >/dev/null
grep -F 'Normal panel app restored' "$panel/runner.log" >/dev/null
python3 -B - "$panel" <<'PY'
import csv
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
observations = [json.loads(line) for line in (root / 'verified.jsonl').read_text().splitlines()]
assert len(observations) == 65
assert all(row.get('kms_framebuffer', 0) > 0 for row in observations)
with (root / 'health.tsv').open() as f:
    assert min(int(row['mem_available_kib']) for row in csv.DictReader(f, delimiter='\t')) > 61440
for name in ('app.log', 'app.out'):
    log = (root / name).read_text()
    assert 'Traceback' not in log and 'Exception ignored from cffi callback' not in log
PY

stage=$(mktemp -d /tmp/kobra-integ-publish.XXXXXX)
trap 'rm -r -- "$stage"' EXIT
cp -a "$baseline/." "$stage/"
: > PATCH.diff.next
for file in "$candidate/"*.py "$candidate/"*.sh; do
    name=${file##*/}
    old=$baseline/$name
    old_label=a/$name
    if [[ ! -f $old ]]; then old=/dev/null; old_label=/dev/null; fi
    diff -u --label "$old_label" --label "b/$name" "$old" "$file" >> PATCH.diff.next || [[ $? = 1 ]]
done
patch --fuzz=0 -p1 -d "$stage" -i "$PWD/PATCH.diff.next"
diff -qr "$stage" "$candidate"
(cd "$candidate" && sha256sum -- *.py *.sh) > SHA256SUMS.next
printf '%s Render + Motion + Pipeline KMS, opt-in tuned LVGL and Bench; host and panel verified.\n' \
    "$(date --iso-8601=seconds)" > READY.next
cp READY kms-stage/previous-READY
cp SHA256SUMS kms-stage/previous-SHA256SUMS
mkdir "$backup"
cp -a app/. "$backup/"
# The shared Windows directory can have active directory handles. Preserve
# app's directory entry and replace its individual source files.
published=()
rollback() {
    for name in "${published[@]}"; do
        if [[ -f $backup/$name ]]; then
            cp "$backup/$name" "app/$name"
        else
            rm -f -- "app/$name"
        fi
    done
}
for file in "$candidate/"*.py "$candidate/"*.sh; do
    name=${file##*/}
    cp "$file" "app/$name.next"
    if ! mv -f "app/$name.next" "app/$name"; then
        rm -f "app/$name.next"
        rollback
        exit 1
    fi
    published+=("$name")
done
if ! diff -qr app "$candidate"; then
    rollback
    exit 1
fi
mv PATCH.diff.next PATCH.diff
mv SHA256SUMS.next SHA256SUMS
mv READY.next READY
cat READY SHA256SUMS
