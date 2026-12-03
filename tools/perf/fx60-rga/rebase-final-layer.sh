#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
prefix=${1:?Provide the verified integration prefix app}
work=${2:?Provide a fresh workspace in .build}
start=${3:-1}
reuse=${4:-}
[[ $work == .build/* ]]
[[ $start =~ ^[123]$ ]]
source=$work/old
if [[ -n $reuse ]]; then
    [[ $reuse == .build/* && -d $reuse/new3 ]]
    source=$reuse/new
fi

layers=(PATCH-INTEG.diff PATCH-INTEG-DELTA.diff PATCH-INTEG-FIXES-DELTA.diff)
resolve_known_conflict() {
    python3 -I - "$1" "$2" <<'PY'
from pathlib import Path
import sys

kind, filename = sys.argv[1:]
path = Path(filename)
source = path.read_text()
if kind == '1/instant_nav.py':
    opening = "<<<<<<< prefix\n    def activate(self, screen):\n=======\n"
    closing = "    def activate(self, screen, entry):\n>>>>>>> fx60\n"
    if source.count(opening) != 1 or source.count(closing) != 1:
        sys.exit(1)
    source = source.replace(opening, '').replace(closing, "    def activate(self, screen):\n")
elif kind == '2/main.py':
    conflict = ("<<<<<<< prefix\n            self.ui_priority.close()\n=======\n"
                "            self.kms_loop_running = False\n>>>>>>> fx60\n")
    if source.count(conflict) != 1:
        sys.exit(1)
    source = source.replace(conflict, "            self.kms_loop_running = False\n            self.ui_priority.close()\n")
else:
    sys.exit(1)
if any(line.startswith(('<<<<<<< ', '=======', '>>>>>>> ')) for line in source.splitlines()):
    sys.exit(1)
path.write_text(source)
PY
}

if [[ $start == 1 ]]; then
    if [[ -f $prefix/../SHA256SUMS ]]; then
        (cd "$prefix" && sha256sum --quiet -c ../SHA256SUMS)
    fi
    mkdir "$work"
    if [[ -z $reuse ]]; then bash copy-l8-kms.sh "$work/old0"; fi
    cp -a "$prefix" "$work/new0"
    chmod -R u+rwX "$work/new0"
fi
for ((i=start; i<=3; i++)); do
    prior=$((i - 1))
    layer=${layers[$prior]}
    if [[ -z $reuse ]]; then
        cp -a "$source$prior" "$source$i"
        patch --batch -s --fuzz=0 -p1 -d "$source$i" < "$layer"
    fi
    cp -a "$work/new$prior" "$work/new$i"
    mapfile -t names < <(sed -n 's/^+++ b\///p' "$layer")
    failure=0
    for name in "${names[@]}"; do
        before=$source$prior/$name
        after=$source$i/$name
        original=$work/new$prior/$name
        output=$work/new$i/$name
        if [[ ! -e $before ]]; then
            cp "$after" "$output"
        elif cmp -s "$before" "$original"; then
            cp "$after" "$output"
        elif ! git merge-file -p -L prefix -L prior-build -L fx60 "$original" "$before" "$after" >"$output" &&
                ! resolve_known_conflict "$i/$name" "$output"; then
            printf 'Conflict in %s on %s\n' "$name" "$layer" >&2
            failure=1
        fi
    done
    if [[ $failure == 1 ]]; then exit 1; fi
done
