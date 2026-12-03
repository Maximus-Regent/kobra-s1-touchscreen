#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=$(realpath ../../integ/stack/L17.1-UX1/app)
(cd "$base" && sha256sum --quiet -c ../SHA256SUMS)
tmp=$(mktemp -d /tmp/fx60-cache-key-rebase.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
cp "$base/moon.py" "$tmp/moon.py"
chmod u+w "$tmp/moon.py"

python3 -I - "$tmp/moon.py" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
anchor = "PAUSE_STATS = ['state', 'filename', 'message']\nVIEW_FIELDS = {\n"
rail = ("    'home': {'mmu': SLOTS},\n"
        "    'files': {'mmu': SLOTS + ['ttg_map']},\n"
        "    'start': {'mmu': SLOTS + ['ttg_map']},\n")
assert source.count(anchor) == 1 and source.count(rail) == 1
source = source.replace(anchor, "FILE_SLOTS = SLOTS + ['ttg_map']\n" + anchor)
source = source.replace(rail, "    # Files renders ttg_map. Keep it live on Home so both rail destinations\n"
                             "    # can reuse fresh snapshots without a subscription refresh on navigation.\n"
                             "    'home': {'mmu': FILE_SLOTS},\n"
                             "    'files': {'mmu': FILE_SLOTS},\n"
                             "    'start': {'mmu': FILE_SLOTS},\n")
path.write_text(source)
PY

out=.build/PATCH-FX-CACHE-KEY-UX1.diff
diff -u --label a/moon.py --label b/moon.py "$base/moon.py" "$tmp/moon.py" >"$out" || [[ $? == 1 ]]
patch --batch --fuzz=0 --dry-run -p1 -d "$base" <"$out"
python3 -I - "$base" "$tmp/moon.py" <<'PY'
import importlib.util
import sys

sys.path.insert(0, sys.argv[1])
import moon as original

spec = importlib.util.spec_from_file_location('patched_moon', sys.argv[2])
patched = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patched)
paused = {'print_stats': {'state': 'paused'}, 'mmu': {'reason_for_pause': 'runout'}}
assert patched._subscription('home', paused) == patched._subscription('files', paused)
for view in original.VIEW_FIELDS.keys() - {'home'}:
    assert patched._subscription(view, paused) == original._subscription(view, paused), view
filament = patched._subscription('filament', paused)
assert 'message' in filament['print_stats'] and 'reason_for_pause' in filament['mmu']
print('Shared Home/Files subscription and UX1 paused/runout fields verified.')
PY
sha256sum "$out"
