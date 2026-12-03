#!/usr/bin/env bash
# Exercise the repeatable rebase against a host-only successor fixture.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
base=/home/z/kobra/scratch/integ/stack/L17.10-REL
fixture=$(mktemp -d /tmp/stockload-release-fixture.XXXXXX)
trap 'rm -rf -- "$fixture"' EXIT
target=$fixture/L17.10-REL-fixture-r5
mkdir "$target"
cp -a "$base/app" "$target/"
python3 -B - "$target/app/main.py" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
marker = '    def startup_frame(self, _event):\n'
assert source.count(marker) == 1
path.write_text(source.replace(marker, '    # Host-only release-successor sentinel.\n' + marker))
PY
(
    cd "$target/app"
    find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > ../SHA256SUMS
)
bash "$root/rebase-retirement.sh" "$target" | tee "$fixture/result"
destination=$(sed -n 's/^Release evidence //p' "$fixture/result")
[[ $destination == "$root"/L17.10-REL-fixture-r5-* ]]
tar -xzf "$destination/L17.10-REL-fixture-r5-stock-retirement.tar.gz" -O app/main.py > "$fixture/rebased.py"
grep -Fq 'Host-only release-successor sentinel.' "$fixture/rebased.py"
grep -Fq 'mark_home_ready(self.supervisor_ready)' "$fixture/rebased.py"
printf 'Successor fixture preserved its edit and the retirement readiness hook. Fixture artifacts only.\n'
