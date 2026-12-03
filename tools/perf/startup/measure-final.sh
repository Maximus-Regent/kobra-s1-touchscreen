#!/usr/bin/env bash
# Lead-run final measurements, with optional use of the existing Filament tap fixture.
set -euo pipefail
cd -- "$(dirname -- "$0")"
mode=${1:-}
host=${KOBRA_HOST:-kobra}
owner=${KOBRA_MEASURE_OWNER:-lead}
[[ $owner =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
shift $(( $# > 0 ))
tap=''
for flag in "$@"; do
    case "$flag" in --synthetic-tap) tap=$flag ;; --kernel-only) ;; *) exit 2 ;; esac
done
case "$mode" in
    restart|boot) ;;
    *) echo 'Usage: measure-final.sh {restart|boot} [--synthetic-tap]' >&2; exit 2 ;;
esac
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 "$host")
mkdir -p results
result=$(mktemp -d "$PWD/results/final-$mode-$(date +%Y%m%d-%H%M%S).XXXXXX")
printf 'Logging to %s\n' "$result" >&2

payload() {
    if [[ -n $tap ]]; then
        python3 - ../../ktouch.py <<'PY'
from pathlib import Path
import sys
print('KTOUCH_SOURCE = ' + repr(Path(sys.argv[1]).read_text()))
PY
    fi
    cat measure-final.py
}

if [[ $mode == restart ]]; then
    printf 'Run this on an idle printer. Measuring five supervised restarts.\n' >&2
    payload | "${ssh_cmd[@]}" "python -B - restart '$owner' $tap" | tee "$result/timing.jsonl"
    python3 - "$result/timing.jsonl" <<'PY'
import json
from pathlib import Path
from statistics import median
import sys

runs = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
for key in ('launch_to_home_s', 'launch_to_tap_s', 'home_to_tap_s', 'injection_to_tap_s'):
    values = [row[key] for row in runs if key in row]
    if values:
        print(f'{key} median={median(values):.3f} range={min(values):.3f}–{max(values):.3f} n={len(values)}')
PY
    exit
fi

capture=$result/boot.log
printf 'Waiting for a lead-initiated reboot. Timing starts at kernel boot.\n' >&2
KOBRA_HOST="$host" bash measure-boot.sh watch 2>&1 | tee "$capture"
boot_id=$(awk '$1 == "BOOT" {id=$2} END {print id}' "$capture")
[[ $boot_id =~ ^[0-9a-f-]{36}$ ]]
payload | "${ssh_cmd[@]}" "python -B - boot '$owner' '$boot_id' $tap" | tee "$result/timing.jsonl"

python3 - "$result/timing.jsonl" <<'PY'
import json
from pathlib import Path
import sys

sample = json.loads(Path(sys.argv[1]).read_text().strip())
events = [('first_frame_uptime', sample['first_frame_source'] or 'boot frame'),
          ('home_uptime', 'first presented Home')]
if 'tap_uptime' in sample:
    events.append(('tap_uptime', 'accepted synthetic Filament tap'))
for key, name in events:
    value = sample[key]
    print(f'kernel boot → {name}: {value:.3f} s' if value is not None
          else f'kernel boot → {name}: no matching startup marker')
PY
